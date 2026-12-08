"""Módulo de coleta oficial de contratos municipais e estaduais via API pública do PNCP.

Consome o endpoint aberto `GET https://pncp.gov.br/api/consulta/v1/contratos` (sem exigência de
token/credencial), filtrando estritamente fornecedores Pessoa Jurídica (CNPJs de 14 dígitos)
em conformidade com a LGPD, com tratamento de HTTP 204/429 e fallback offline determinístico sob
PYTEST_CURRENT_TEST / VIGIA_USAR_REDE=0.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import time
from typing import Any

import httpx

from collect_tce import resolver_usar_rede
from database import (
    DEFAULT_DB_PATH,
    conectar_banco,
    garantir_tabela_contratos_pncp,
    resolver_caminho_sqlite,
)

PNCP_API_BASE_URL = "https://pncp.gov.br/api/consulta"
PNCP_CONTRATOS_ENDPOINT = f"{PNCP_API_BASE_URL}/v1/contratos"
PNCP_SWAGGER_URL = "https://pncp.gov.br/api/consulta/swagger-ui/index.html"
PNCP_APP_CONTRATOS_URL = "https://pncp.gov.br/app/contratos"

DATASET_CONTRATOS_PNCP = "contratos_pncp"
DEFAULT_TIMEOUT_SEGUNDOS = 20.0
DEFAULT_INTERVALO_REQUISICAO_SEG = 0.25
DEFAULT_MAX_TENTATIVAS = 3
DEFAULT_DIAS_JANELA = 365
DEFAULT_BLOCO_DIAS = 90
DEFAULT_MAX_PAGINAS = 3

_MAPA_ESFERA = {
    "M": "Municipal",
    "E": "Estadual",
    "F": "Federal",
    "D": "Distrital",
}


def extrair_cnpj_pncp_valido(documento: Any) -> str:
    """Extrai estritamente 14 dígitos de um CNPJ de Pessoa Jurídica, rejeitando CPFs (11 dígitos) e máscaras."""
    bruto = str(documento or "").strip()
    if not bruto or "*" in bruto:
        return ""
    digitos = re.sub(r"\D", "", bruto)
    if len(digitos) != 14 or len(set(digitos)) == 1:
        return ""
    return digitos


def gerar_janelas_datas_pncp(
    data_inicio: date,
    data_fim: date,
    *,
    bloco_dias: int = DEFAULT_BLOCO_DIAS,
) -> list[tuple[str, str]]:
    """Divide o período em janelas contínuas formatadas estritamente como 'yyyyMMdd' (padrão da API PNCP)."""
    if data_fim < data_inicio:
        return []
    passo = max(1, int(bloco_dias))
    janelas: list[tuple[str, str]] = []
    cursor = data_inicio
    while cursor <= data_fim:
        fim_bloco = min(cursor + timedelta(days=passo - 1), data_fim)
        janelas.append((cursor.strftime("%Y%m%d"), fim_bloco.strftime("%Y%m%d")))
        cursor = fim_bloco + timedelta(days=1)
    return janelas


def normalizar_data_iso_pncp(valor: Any) -> str:
    """Normaliza datas ISO/BR retornadas pelo PNCP para o formato 'YYYY-MM-DD'."""
    texto = str(valor or "").strip()
    if not texto:
        return ""
    m_iso = re.match(r"^(\d{4})-(\d{2})-(\d{2})", texto)
    if m_iso:
        return f"{m_iso.group(1)}-{m_iso.group(2)}-{m_iso.group(3)}"
    m_br = re.match(r"^(\d{2})/(\d{2})/(\d{4})", texto)
    if m_br:
        return f"{m_br.group(3)}-{m_br.group(2)}-{m_br.group(1)}"
    return ""


def montar_url_contrato_pncp(
    cnpj_orgao: str,
    ano: int | str,
    sequencial: int | str | None,
) -> str:
    """Constrói a URL pública rastreável de um contrato no portal oficial do PNCP."""
    cnpj_limpo = re.sub(r"\D", "", str(cnpj_orgao or ""))
    ano_str = re.sub(r"\D", "", str(ano or ""))
    seq_str = re.sub(r"\D", "", str(sequencial or ""))
    if len(cnpj_limpo) == 14 and len(ano_str) == 4 and seq_str:
        return f"{PNCP_APP_CONTRATOS_URL}/{cnpj_limpo}/{ano_str}/{seq_str}"
    return PNCP_SWAGGER_URL


def normalizar_contrato_pncp(
    item: dict[str, Any],
    *,
    cnpj_fallback: str | None = None,
    atualizado_em: str | None = None,
) -> dict[str, Any] | None:
    """Normaliza um registro JSON da API do PNCP para o schema contratos_pncp, descartando Pessoas Físicas (CPF)."""
    if not isinstance(item, dict):
        return None

    tipo_pessoa = str(item.get("tipoPessoa") or "").strip().upper()
    if tipo_pessoa in ("PF", "PESSOA FISICA", "PESSOA FÍSICA"):
        return None

    doc_raw = item.get("niFornecedor") or item.get("fornecedor_cnpj") or cnpj_fallback
    digitos_raw = re.sub(r"\D", "", str(doc_raw or ""))
    if len(digitos_raw) == 11:
        return None

    fornecedor_cnpj = extrair_cnpj_pncp_valido(doc_raw)
    if not fornecedor_cnpj:
        return None

    orgao = item.get("orgaoEntidade") if isinstance(item.get("orgaoEntidade"), dict) else {}
    unidade = item.get("unidadeOrgao") if isinstance(item.get("unidadeOrgao"), dict) else {}

    cnpj_orgao = extrair_cnpj_pncp_valido(orgao.get("cnpj") or item.get("cnpjOrgao"))
    orgao_nome = (
        str(orgao.get("razaoSocial") or "").strip()
        or str(unidade.get("nomeUnidade") or "").strip()
        or str(item.get("orgao_contratante") or "").strip()
        or "Órgão público (PNCP)"
    )

    esfera_raw = str(orgao.get("esferaId") or item.get("esfera") or "").strip()
    esfera = _MAPA_ESFERA.get(esfera_raw.upper(), esfera_raw or "Não informada")

    uf = str(unidade.get("ufSigla") or item.get("uf") or "").strip().upper()
    municipio = str(unidade.get("municipioNome") or item.get("municipio") or "").strip()
    codigo_ibge = re.sub(r"\D", "", str(unidade.get("codigoIbge") or item.get("codigo_ibge") or ""))

    ano_raw = item.get("anoContrato") or item.get("ano") or 0
    try:
        ano = int(ano_raw)
    except (TypeError, ValueError):
        ano = 0
    data_assinatura = normalizar_data_iso_pncp(item.get("dataAssinatura") or item.get("data_assinatura"))
    if ano <= 0 and len(data_assinatura) >= 4:
        try:
            ano = int(data_assinatura[:4])
        except ValueError:
            ano = datetime.now(timezone.utc).year
    if ano <= 0:
        ano = datetime.now(timezone.utc).year

    numero_contrato = (
        str(item.get("numeroContratoEmpenho") or item.get("numero_contrato") or "").strip()
        or str(item.get("sequencialContrato") or "S/N").strip()
    )
    sequencial = item.get("sequencialContrato")
    numero_controle = str(item.get("numeroControlePNCP") or item.get("numero_controle_pncp") or "").strip()
    if not numero_controle:
        numero_controle = f"PNCP-{cnpj_orgao or fornecedor_cnpj}-{ano}-{numero_contrato}"

    fornecedor_nome = (
        str(item.get("nomeRazaoSocialFornecedor") or item.get("fornecedor_nome") or "").strip()
        or "Fornecedor PJ (PNCP)"
    )
    objeto_contrato = (
        str(item.get("objetoContrato") or item.get("objeto_contrato") or "").strip()
        or "Objeto contratual não especificado no extrato PNCP."
    )

    valor_bruto = item.get("valorGlobal")
    if valor_bruto is None:
        valor_bruto = item.get("valorInicial")
    if valor_bruto is None:
        valor_bruto = item.get("valor_contrato", 0.0)
    try:
        valor_contrato = round(float(valor_bruto or 0.0), 2)
    except (TypeError, ValueError):
        valor_contrato = 0.0

    data_vig_ini = normalizar_data_iso_pncp(item.get("dataVigenciaInicio") or item.get("data_vigencia_inicio"))
    data_vig_fim = normalizar_data_iso_pncp(item.get("dataVigenciaFim") or item.get("data_vigencia_fim"))

    fonte_custom = str(item.get("fonte_url") or "").strip()
    fonte_url = (
        fonte_custom
        if fonte_custom.startswith(("https://", "http://"))
        else montar_url_contrato_pncp(cnpj_orgao, ano, sequencial)
    )
    momento = atualizado_em or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    return {
        "numero_controle_pncp": numero_controle,
        "numero_contrato": numero_contrato,
        "ano": ano,
        "orgao_contratante": orgao_nome,
        "cnpj_orgao": cnpj_orgao,
        "esfera": esfera,
        "uf": uf,
        "municipio": municipio,
        "codigo_ibge": codigo_ibge,
        "fornecedor_nome": fornecedor_nome,
        "fornecedor_cnpj": fornecedor_cnpj,
        "objeto_contrato": objeto_contrato,
        "valor_contrato": valor_contrato,
        "data_assinatura": data_assinatura,
        "data_vigencia_inicio": data_vig_ini,
        "data_vigencia_fim": data_vig_fim,
        "fonte_url": fonte_url,
        "atualizado_em": momento,
    }


def coletar_cnpjs_fornecedores_emendas(db_path: Path | str | None = None) -> list[str]:
    """Extrai os CNPJs distintos válidos (14 dígitos, apenas PJ) da tabela emendas_clean."""
    caminho = resolver_caminho_sqlite(db_path)
    if not caminho.exists():
        return []

    cnpjs: set[str] = set()
    with conectar_banco(caminho) as conn:
        tabelas = {
            str(r[0]) for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "emendas_clean" in tabelas:
            for (doc,) in conn.execute(
                "SELECT DISTINCT fornecedor_cnpj FROM emendas_clean WHERE fornecedor_cnpj IS NOT NULL"
            ).fetchall():
                valido = extrair_cnpj_pncp_valido(doc)
                if valido:
                    cnpjs.add(valido)
    return sorted(cnpjs)


def _requisitar_pagina_pncp_com_retry(
    client: httpx.Client,
    params: dict[str, Any],
    *,
    timeout: float,
    max_tentativas: int,
    intervalo_seg: float,
) -> tuple[list[dict[str, Any]], int]:
    """Executa GET na API pública do PNCP tratando 204 No Content, 400/422 e backoff em 429/5xx."""
    tentativas = max(1, int(max_tentativas))
    headers = {"Accept": "application/json"}
    for tentativa in range(1, tentativas + 1):
        try:
            resp = client.get(PNCP_CONTRATOS_ENDPOINT, params=params, headers=headers, timeout=timeout)
            if resp.status_code == 204:
                return [], 0
            if resp.status_code == 429 and tentativa < tentativas:
                if intervalo_seg > 0:
                    time.sleep(intervalo_seg * (tentativa + 1))
                continue
            if resp.status_code >= 500 and tentativa < tentativas:
                if intervalo_seg > 0:
                    time.sleep(intervalo_seg * tentativa)
                continue
            if resp.status_code in (400, 404, 422):
                return [], 0
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, dict):
                itens = payload.get("data") or []
                total_paginas = int(payload.get("totalPaginas") or 1)
                return [x for x in itens if isinstance(x, dict)], total_paginas
            if isinstance(payload, list):
                return [x for x in payload if isinstance(x, dict)], 1
            return [], 0
        except httpx.HTTPError:
            if tentativa < tentativas and intervalo_seg > 0:
                time.sleep(intervalo_seg * tentativa)
            elif tentativa >= tentativas:
                raise
    return [], 0


def consultar_contratos_pncp_por_cnpj(
    cnpj: str,
    data_inicial: str,
    data_final: str,
    *,
    client: httpx.Client | None = None,
    codigo_municipio_ibge: str | None = None,
    max_paginas: int = DEFAULT_MAX_PAGINAS,
    timeout: float = DEFAULT_TIMEOUT_SEGUNDOS,
    max_tentativas: int = DEFAULT_MAX_TENTATIVAS,
    intervalo_seg: float = DEFAULT_INTERVALO_REQUISICAO_SEG,
) -> list[dict[str, Any]]:
    """Consulta contratos no PNCP para um CNPJ (14 dígitos) em uma janela 'yyyyMMdd' com paginação segura."""
    cnpj_valido = extrair_cnpj_pncp_valido(cnpj)
    if not cnpj_valido:
        return []

    cliente_proprio = client is None
    http_client = client or httpx.Client(follow_redirects=True, timeout=timeout)
    resultados: list[dict[str, Any]] = []
    vistos: set[str] = set()

    try:
        pagina = 1
        limite_paginas = max(1, int(max_paginas))
        while pagina <= limite_paginas:
            params: dict[str, Any] = {
                "dataInicial": data_inicial,
                "dataFinal": data_final,
                "pagina": pagina,
                "niFornecedor": cnpj_valido,
            }
            if codigo_municipio_ibge and str(codigo_municipio_ibge).strip():
                params["codigoMunicipioIbge"] = str(codigo_municipio_ibge).strip()

            itens, total_paginas = _requisitar_pagina_pncp_com_retry(
                http_client,
                params,
                timeout=timeout,
                max_tentativas=max_tentativas,
                intervalo_seg=intervalo_seg,
            )
            if not itens:
                break

            for item in itens:
                norm = normalizar_contrato_pncp(item, cnpj_fallback=cnpj_valido)
                if not norm:
                    continue
                chave = norm["numero_controle_pncp"]
                if chave not in vistos:
                    vistos.add(chave)
                    resultados.append(norm)

            if total_paginas <= pagina:
                break
            pagina += 1
            if intervalo_seg > 0:
                time.sleep(intervalo_seg)
    finally:
        if cliente_proprio:
            http_client.close()

    return resultados


def registrar_metadata_contratos_pncp(
    db_path: Path | str | None,
    *,
    origem: str,
    recurso_nome: str,
    competencia: str,
    fonte_url: str = PNCP_SWAGGER_URL,
    total_registros: int = 0,
) -> None:
    """Registra status e procedência da sincronização PNCP na tabela metadata_coleta."""
    caminho = resolver_caminho_sqlite(db_path)
    garantir_tabela_contratos_pncp(caminho)
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with conectar_banco(caminho) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO metadata_coleta (
                dataset, origem, recurso_nome, competencia, fonte_url, total_registros, atualizado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                DATASET_CONTRATOS_PNCP,
                origem,
                recurso_nome,
                competencia,
                fonte_url,
                int(total_registros),
                agora,
            ),
        )
        conn.commit()


def _contar_contratos_pncp_existentes(caminho: Path) -> int:
    """Retorna a quantidade de contratos atualmente armazenados em contratos_pncp."""
    with conectar_banco(caminho) as conn:
        row = conn.execute("SELECT COUNT(*) AS total FROM contratos_pncp").fetchone()
    return int(row["total"] or 0) if row else 0


def carregar_contratos_pncp_no_banco(
    db_path: Path | str | None = DEFAULT_DB_PATH,
    *,
    cnpjs_alvo: list[str] | set[str] | None = None,
    usar_rede: bool | None = None,
    client: httpx.Client | None = None,
    dias_janela: int | None = None,
    max_cnpjs: int | None = None,
    max_paginas: int = DEFAULT_MAX_PAGINAS,
    intervalo_seg: float | None = None,
    data_referencia: date | None = None,
    apenas_uf_sc: bool = False,
) -> dict[str, Any]:
    """Sincroniza contratos oficiais do PNCP no SQLite com rejeição de CPFs e fallback offline determinístico."""
    caminho = resolver_caminho_sqlite(db_path)
    garantir_tabela_contratos_pncp(caminho)

    if cnpjs_alvo is not None:
        cnpjs_validos = sorted({c for doc in cnpjs_alvo if (c := extrair_cnpj_pncp_valido(doc))})
        atualizacao_parcial = True
    else:
        cnpjs_validos = coletar_cnpjs_fornecedores_emendas(caminho)
        atualizacao_parcial = False

    if max_cnpjs is None:
        env_max = os.getenv("VIGIA_PNCP_MAX_CNPJS", "50").strip()
        try:
            max_cnpjs = int(env_max) if env_max else 50
        except ValueError:
            max_cnpjs = 50
    if max_cnpjs and max_cnpjs > 0:
        cnpjs_validos = cnpjs_validos[:max_cnpjs]

    if dias_janela is None:
        env_dias = os.getenv("VIGIA_PNCP_DIAS_JANELA", str(DEFAULT_DIAS_JANELA)).strip()
        try:
            dias_janela = int(env_dias) if env_dias else DEFAULT_DIAS_JANELA
        except ValueError:
            dias_janela = DEFAULT_DIAS_JANELA
    dias_janela = max(1, int(dias_janela))

    rede_ativa = resolver_usar_rede(usar_rede)
    if not rede_ativa:
        total_existente = _contar_contratos_pncp_existentes(caminho)
        origem_offline = "offline_teste" if "PYTEST_CURRENT_TEST" in os.environ else "offline_configurado"
        registrar_metadata_contratos_pncp(
            caminho,
            origem=origem_offline,
            recurso_nome="PNCP API Consulta Contratos (modo offline)",
            competencia="offline",
            fonte_url=PNCP_SWAGGER_URL,
            total_registros=total_existente,
        )
        return {
            "status": "offline",
            "origem": origem_offline,
            "total_cnpjs_consultados": 0,
            "total_contratos": total_existente,
            "fonte_url": PNCP_SWAGGER_URL,
        }

    ref_fim = data_referencia or datetime.now(timezone.utc).date()
    ref_inicio = ref_fim - timedelta(days=dias_janela)
    janelas = gerar_janelas_datas_pncp(ref_inicio, ref_fim)

    pausa = (
        DEFAULT_INTERVALO_REQUISICAO_SEG
        if intervalo_seg is None and client is None
        else float(intervalo_seg or 0.0)
    )
    cliente_proprio = client is None
    http_client = client or httpx.Client(follow_redirects=True, timeout=DEFAULT_TIMEOUT_SEGUNDOS)
    registros_por_id: dict[str, dict[str, Any]] = {}
    erros_consulta = 0
    total_consultas = 0

    try:
        for cnpj in cnpjs_validos:
            for dt_ini, dt_fim in janelas:
                total_consultas += 1
                try:
                    encontrados = consultar_contratos_pncp_por_cnpj(
                        cnpj,
                        dt_ini,
                        dt_fim,
                        client=http_client,
                        max_paginas=max_paginas,
                        intervalo_seg=pausa,
                    )
                    for reg in encontrados:
                        if apenas_uf_sc and reg["uf"] and reg["uf"] != "SC":
                            continue
                        registros_por_id[reg["numero_controle_pncp"]] = reg
                except Exception:
                    erros_consulta += 1
                if pausa > 0:
                    time.sleep(pausa)
    finally:
        if cliente_proprio:
            http_client.close()

    if total_consultas > 0 and erros_consulta == total_consultas:
        total_existente = _contar_contratos_pncp_existentes(caminho)
        registrar_metadata_contratos_pncp(
            caminho,
            origem="fallback_erro_rede",
            recurso_nome="PNCP API Consulta Contratos (indisponibilidade temporária)",
            competencia="fallback-rede",
            fonte_url=PNCP_SWAGGER_URL,
            total_registros=total_existente,
        )
        return {
            "status": "erro_rede",
            "origem": "fallback_erro_rede",
            "total_cnpjs_consultados": len(cnpjs_validos),
            "total_contratos": total_existente,
            "fonte_url": PNCP_SWAGGER_URL,
        }

    registros_coletados = list(registros_por_id.values())
    with conectar_banco(caminho) as conn:
        if atualizacao_parcial:
            for cnpj in cnpjs_validos:
                conn.execute("DELETE FROM contratos_pncp WHERE fornecedor_cnpj = ?", (cnpj,))
        else:
            conn.execute("DELETE FROM contratos_pncp")

        if registros_coletados:
            conn.executemany(
                """
                INSERT OR REPLACE INTO contratos_pncp (
                    numero_controle_pncp, numero_contrato, ano, orgao_contratante, cnpj_orgao,
                    esfera, uf, municipio, codigo_ibge, fornecedor_nome, fornecedor_cnpj,
                    objeto_contrato, valor_contrato, data_assinatura, data_vigencia_inicio,
                    data_vigencia_fim, fonte_url, atualizado_em
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        r["numero_controle_pncp"],
                        r["numero_contrato"],
                        int(r["ano"]),
                        r["orgao_contratante"],
                        r["cnpj_orgao"],
                        r["esfera"],
                        r["uf"],
                        r["municipio"],
                        r["codigo_ibge"],
                        r["fornecedor_nome"],
                        r["fornecedor_cnpj"],
                        r["objeto_contrato"],
                        float(r["valor_contrato"]),
                        r["data_assinatura"],
                        r["data_vigencia_inicio"],
                        r["data_vigencia_fim"],
                        r["fonte_url"],
                        r["atualizado_em"],
                    )
                    for r in registros_coletados
                ],
            )
        conn.commit()

    total_final = _contar_contratos_pncp_existentes(caminho)
    competencia_str = f"{ref_inicio.isoformat()}..{ref_fim.isoformat()}"
    registrar_metadata_contratos_pncp(
        caminho,
        origem="oficial_pncp",
        recurso_nome="PNCP API Pública de Consulta (/v1/contratos)",
        competencia=competencia_str,
        fonte_url=PNCP_SWAGGER_URL,
        total_registros=total_final,
    )

    return {
        "status": "ok",
        "origem": "oficial_pncp",
        "total_cnpjs_consultados": len(cnpjs_validos),
        "total_contratos": total_final,
        "fonte_url": PNCP_SWAGGER_URL,
    }


if __name__ == "__main__":
    resumo = carregar_contratos_pncp_no_banco()
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
