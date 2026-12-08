"""Módulo de coleta e normalização de sanções oficiais federais da CGU (CEIS, CNEP e CEPIM).

Consulta a API oficial do Portal da Transparência do Governo Federal
(https://api.portaldatransparencia.gov.br/api-de-dados) estritamente para Pessoas Jurídicas
(CNPJs de 14 dígitos), rejeitando qualquer CPF (11 dígitos) em conformidade com a LGPD,
com fallback offline determinístico sob PYTEST_CURRENT_TEST / VIGIA_USAR_REDE=0 ou ausência
da variável de ambiente CGU_API_KEY.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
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
    garantir_tabela_sancoes_cgu,
    resolver_caminho_sqlite,
)

CGU_API_BASE_URL = "https://api.portaldatransparencia.gov.br/api-de-dados"
CGU_SWAGGER_URL = "https://api.portaldatransparencia.gov.br/swagger-ui/index.html"
CGU_PORTAL_CONSULTA_URL = "https://portaldatransparencia.gov.br/sancoes/consulta"

CGU_CADASTROS_ENDPOINTS: dict[str, str] = {
    "CEIS": "/ceis",
    "CNEP": "/cnep",
    "CEPIM": "/cepim",
}

DATASET_SANCOES_CGU = "sancoes_cgu"
DEFAULT_TIMEOUT_SEGUNDOS = 15.0
DEFAULT_INTERVALO_REQUISICAO_SEG = 0.25
DEFAULT_MAX_TENTATIVAS = 2

_CAMPOS_DATA_VAZIOS = {
    "",
    "sem informacao",
    "sem informação",
    "nao informada",
    "não informada",
    "indeterminada",
    "indeterminado",
    "null",
    "none",
    "-",
}


def extrair_cnpj_pj_valido(documento: Any) -> str:
    """Valida e retorna estritamente um CNPJ de 14 dígitos (PJ), rejeitando CPFs de 11 dígitos e máscaras."""
    bruto = str(documento or "").strip()
    if not bruto or "*" in bruto:
        return ""
    digitos = re.sub(r"\D", "", bruto)
    # Rejeita explicitamente CPFs (11 dígitos) e sequências repetidas/inválidas
    if len(digitos) != 14 or len(set(digitos)) == 1:
        return ""
    return digitos


def _contem_identificador_pf(registro_bruto: dict[str, Any]) -> bool:
    """Detecta se o payload bruto da CGU refere-se a Pessoa Física (CPF) para descarte imediato (LGPD)."""
    pessoa = registro_bruto.get("pessoa")
    if isinstance(pessoa, dict):
        tipo_pessoa = str(pessoa.get("tipo") or "").strip().lower()
        if any(marcador in tipo_pessoa for marcador in ("física", "fisica", "pessoa fisica", "pf")):
            return True
        if str(pessoa.get("cpfFormatado") or "").strip():
            return True

    for chave_cpf in ("cpf", "cpfFormatado", "cpfSancionado"):
        if str(registro_bruto.get(chave_cpf) or "").strip():
            return True

    candidatos_doc = [
        registro_bruto.get("codigoSancionado"),
        registro_bruto.get("cpfCnpj"),
        registro_bruto.get("cnpj"),
    ]
    sancionado = registro_bruto.get("sancionado")
    if isinstance(sancionado, dict):
        candidatos_doc.append(sancionado.get("codigoFormatado"))
    if isinstance(pessoa, dict):
        candidatos_doc.append(pessoa.get("cnpjFormatado"))
    pj = registro_bruto.get("pessoaJuridica")
    if isinstance(pj, dict):
        candidatos_doc.append(pj.get("cnpjFormatado"))

    for cand in candidatos_doc:
        texto = str(cand or "").strip()
        if not texto:
            continue
        if "*" in texto:
            return True
        digitos = re.sub(r"\D", "", texto)
        if len(digitos) == 11:
            return True
    return False


def normalizar_data_cgu(valor: Any) -> str:
    """Converte datas retornadas pela API da CGU ('DD/MM/YYYY' ou ISO) para o padrão 'YYYY-MM-DD'."""
    texto = str(valor or "").strip()
    if not texto or texto.lower() in _CAMPOS_DATA_VAZIOS:
        return ""

    m_iso = re.match(r"^(\d{4})-(\d{2})-(\d{2})", texto)
    if m_iso:
        return f"{m_iso.group(1)}-{m_iso.group(2)}-{m_iso.group(3)}"

    m_br = re.match(r"^(\d{2})/(\d{2})/(\d{4})", texto)
    if m_br:
        return f"{m_br.group(3)}-{m_br.group(2)}-{m_br.group(1)}"

    return ""


def verificar_sancao_vigente(
    data_fim_sancao: Any,
    data_referencia: date | None = None,
) -> bool:
    """Determina se a sanção está vigente na data de referência (datas vazias/indeterminadas contam como vigentes)."""
    data_norm = normalizar_data_cgu(data_fim_sancao)
    if not data_norm:
        return True
    try:
        dt_fim = date.fromisoformat(data_norm)
    except ValueError:
        return True
    ref = data_referencia or datetime.now(timezone.utc).date()
    return dt_fim >= ref


def gerar_fonte_url_sancao_cgu(cadastro: str, cnpj: str) -> str:
    """Monta a URL oficial rastreável no Portal da Transparência do Governo Federal para o CNPJ consultado."""
    cnpj_limpo = extrair_cnpj_pj_valido(cnpj)
    if not cnpj_limpo:
        return CGU_SWAGGER_URL
    cadastro_norm = str(cadastro or "").strip().upper()
    if cadastro_norm in CGU_CADASTROS_ENDPOINTS:
        return f"{CGU_PORTAL_CONSULTA_URL}?cpfCnpj={cnpj_limpo}&cadastro={cadastro_norm}"
    return f"{CGU_PORTAL_CONSULTA_URL}?cpfCnpj={cnpj_limpo}"


def _extrair_texto_campo(valor: Any, subchaves: tuple[str, ...]) -> str:
    """Extrai texto limpo de um campo que pode vir como string simples ou objeto JSON aninhado."""
    if isinstance(valor, dict):
        for chave in subchaves:
            cand = str(valor.get(chave) or "").strip()
            if cand:
                return cand
        return ""
    return str(valor or "").strip()


def normalizar_registro_sancao_cgu(
    registro_bruto: dict[str, Any],
    cadastro: str,
    *,
    cnpj_consulta: str | None = None,
    data_referencia: date | None = None,
    atualizado_em: str | None = None,
) -> dict[str, Any] | None:
    """Normaliza um item bruto da API da CGU (CEIS/CNEP/CEPIM) para o contrato da tabela sancoes_cgu (somente PJ)."""
    if not isinstance(registro_bruto, dict):
        return None
    if _contem_identificador_pf(registro_bruto):
        return None

    cadastro_norm = str(cadastro or "").strip().upper()
    if cadastro_norm not in CGU_CADASTROS_ENDPOINTS:
        return None

    pessoa = registro_bruto.get("pessoa") if isinstance(registro_bruto.get("pessoa"), dict) else {}
    pj = registro_bruto.get("pessoaJuridica") if isinstance(registro_bruto.get("pessoaJuridica"), dict) else {}
    sancionado = registro_bruto.get("sancionado") if isinstance(registro_bruto.get("sancionado"), dict) else {}

    candidatos_cnpj = [
        pessoa.get("cnpjFormatado"),
        pj.get("cnpjFormatado"),
        sancionado.get("codigoFormatado"),
        registro_bruto.get("cnpj"),
        registro_bruto.get("cpfCnpj"),
        registro_bruto.get("codigoSancionado"),
        cnpj_consulta,
    ]
    cnpj_valido = ""
    for cand in candidatos_cnpj:
        cnpj_valido = extrair_cnpj_pj_valido(cand)
        if cnpj_valido:
            break

    if not cnpj_valido:
        return None

    nome_sancionado = (
        _extrair_texto_campo(sancionado, ("nome", "nomeFormatado"))
        or _extrair_texto_campo(pessoa, ("razaoSocialReceita", "nome", "nomeFantasiaReceita"))
        or _extrair_texto_campo(pj, ("razaoSocialReceita", "nome", "nomeFantasiaReceita"))
        or str(registro_bruto.get("nome_sancionado") or registro_bruto.get("razaoSocial") or "").strip()
        or "Entidade sancionada não informada"
    )

    tipo_sancao = (
        _extrair_texto_campo(
            registro_bruto.get("tipoSancao"),
            ("descricaoResumida", "descricaoPortal", "descricao"),
        )
        or str(registro_bruto.get("motivo") or "").strip()
        or str(registro_bruto.get("tipo_sancao") or "").strip()
        or f"Registro oficial em {cadastro_norm}"
    )

    orgao_sancionador = (
        _extrair_texto_campo(registro_bruto.get("orgaoSancionador"), ("nome", "poder"))
        or _extrair_texto_campo(registro_bruto.get("orgaoSuperior"), ("nome",))
        or _extrair_texto_campo(registro_bruto.get("orgaoMaximo"), ("nome",))
        or str(registro_bruto.get("orgao_sancionador") or "").strip()
        or "Órgão sancionador não informado"
    )

    data_inicio = normalizar_data_cgu(
        registro_bruto.get("dataInicioSancao")
        or registro_bruto.get("dataReferencia")
        or registro_bruto.get("data_inicio_sancao")
    )
    data_fim = normalizar_data_cgu(
        registro_bruto.get("dataFimSancao")
        or registro_bruto.get("data_fim_sancao")
    )

    if data_fim:
        vigente_bool = verificar_sancao_vigente(data_fim, data_referencia=data_referencia)
    elif "vigente" in registro_bruto and registro_bruto["vigente"] is not None:
        vigente_bool = bool(registro_bruto["vigente"])
    else:
        vigente_bool = True

    fonte_custom = str(registro_bruto.get("fonte_url") or "").strip()
    fonte_url = (
        fonte_custom
        if fonte_custom.startswith(("https://", "http://"))
        else gerar_fonte_url_sancao_cgu(cadastro_norm, cnpj_valido)
    )
    momento = atualizado_em or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    return {
        "cnpj": cnpj_valido,
        "cadastro": cadastro_norm,
        "nome_sancionado": nome_sancionado,
        "tipo_sancao": tipo_sancao,
        "orgao_sancionador": orgao_sancionador,
        "data_inicio_sancao": data_inicio,
        "data_fim_sancao": data_fim,
        "vigente": 1 if vigente_bool else 0,
        "fonte_url": fonte_url,
        "atualizado_em": momento,
    }


def coletar_cnpjs_alvo_banco(db_path: Path | str | None = None) -> list[str]:
    """Extrai todos os CNPJs distintos válidos (14 dígitos, apenas PJ) de emendas_clean e contratos_estaduais."""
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
                valido = extrair_cnpj_pj_valido(doc)
                if valido:
                    cnpjs.add(valido)
        if "contratos_estaduais" in tabelas:
            for (doc,) in conn.execute(
                "SELECT DISTINCT fornecedor_cnpj FROM contratos_estaduais WHERE fornecedor_cnpj IS NOT NULL"
            ).fetchall():
                valido = extrair_cnpj_pj_valido(doc)
                if valido:
                    cnpjs.add(valido)

    return sorted(cnpjs)


def _requisitar_endpoint_cgu_com_retry(
    client: httpx.Client,
    url: str,
    *,
    params: dict[str, Any],
    headers: dict[str, str],
    timeout: float,
    max_tentativas: int,
    intervalo_seg: float,
) -> list[dict[str, Any]]:
    """Executa requisição GET autenticada à API da CGU com tratamento gentil de rate-limit (429) e retentativas."""
    tentativas = max(1, int(max_tentativas))
    for tentativa in range(1, tentativas + 1):
        try:
            resp = client.get(url, params=params, headers=headers, timeout=timeout)
            if resp.status_code == 429 and tentativa < tentativas:
                if intervalo_seg > 0:
                    time.sleep(intervalo_seg * (tentativa + 1))
                continue
            if resp.status_code >= 500 and tentativa < tentativas:
                if intervalo_seg > 0:
                    time.sleep(intervalo_seg * tentativa)
                continue
            if resp.status_code in (401, 403, 404):
                return []
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, list):
                return [item for item in payload if isinstance(item, dict)]
            if isinstance(payload, dict):
                return [payload]
            return []
        except httpx.HTTPError:
            if tentativa < tentativas and intervalo_seg > 0:
                time.sleep(intervalo_seg * tentativa)
            elif tentativa >= tentativas:
                raise
    return []


def consultar_sancoes_cgu_por_cnpj(
    cnpj: str,
    api_key: str,
    *,
    client: httpx.Client | None = None,
    cadastros: tuple[str, ...] = ("CEIS", "CNEP", "CEPIM"),
    timeout: float = DEFAULT_TIMEOUT_SEGUNDOS,
    max_tentativas: int = DEFAULT_MAX_TENTATIVAS,
    intervalo_seg: float = DEFAULT_INTERVALO_REQUISICAO_SEG,
    data_referencia: date | None = None,
) -> list[dict[str, Any]]:
    """Consulta os cadastros oficiais CEIS, CNEP e CEPIM da CGU para um único CNPJ (rejeita CPFs)."""
    cnpj_valido = extrair_cnpj_pj_valido(cnpj)
    chave = str(api_key or "").strip()
    if not cnpj_valido or not chave:
        return []

    headers = {
        "chave-api-dados": chave,
        "Accept": "application/json",
    }
    cliente_proprio = client is None
    http_client = client or httpx.Client(follow_redirects=True, timeout=timeout)
    resultados: list[dict[str, Any]] = []
    vistos: set[tuple[str, str, str, str, str, str]] = set()

    try:
        for idx, cad in enumerate(cadastros):
            cadastro_norm = str(cad).strip().upper()
            endpoint = CGU_CADASTROS_ENDPOINTS.get(cadastro_norm)
            if not endpoint:
                continue
            url = f"{CGU_API_BASE_URL}{endpoint}"
            itens = _requisitar_endpoint_cgu_com_retry(
                http_client,
                url,
                params={"codigoSancionado": cnpj_valido, "pagina": 1},
                headers=headers,
                timeout=timeout,
                max_tentativas=max_tentativas,
                intervalo_seg=intervalo_seg,
            )
            for item in itens:
                norm = normalizar_registro_sancao_cgu(
                    item,
                    cadastro_norm,
                    cnpj_consulta=cnpj_valido,
                    data_referencia=data_referencia,
                )
                if not norm:
                    continue
                chave_dedup = (
                    norm["cnpj"],
                    norm["cadastro"],
                    norm["tipo_sancao"],
                    norm["orgao_sancionador"],
                    norm["data_inicio_sancao"],
                    norm["data_fim_sancao"],
                )
                if chave_dedup not in vistos:
                    vistos.add(chave_dedup)
                    resultados.append(norm)
            if intervalo_seg > 0 and idx < len(cadastros) - 1:
                time.sleep(intervalo_seg)
    finally:
        if cliente_proprio:
            http_client.close()

    return resultados


def registrar_metadata_sancoes_cgu(
    db_path: Path | str | None,
    *,
    origem: str,
    recurso_nome: str,
    competencia: str,
    fonte_url: str = CGU_SWAGGER_URL,
    total_registros: int = 0,
) -> None:
    """Registra status auditável da coleta de sanções CGU na tabela metadata_coleta."""
    caminho = resolver_caminho_sqlite(db_path)
    garantir_tabela_sancoes_cgu(caminho)
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with conectar_banco(caminho) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO metadata_coleta (
                dataset, origem, recurso_nome, competencia, fonte_url, total_registros, atualizado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                DATASET_SANCOES_CGU,
                origem,
                recurso_nome,
                competencia,
                fonte_url,
                int(total_registros),
                agora,
            ),
        )
        conn.commit()


def _contar_sancoes_existentes(caminho: Path) -> tuple[int, int]:
    """Retorna (total_registros, total_vigentes) atualmente persistidos em sancoes_cgu."""
    with conectar_banco(caminho) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN vigente = 1 THEN 1 ELSE 0 END), 0) AS vigentes FROM sancoes_cgu"
        ).fetchone()
    if not row:
        return 0, 0
    return int(row["total"] or 0), int(row["vigentes"] or 0)


def carregar_sancoes_cgu_no_banco(
    db_path: Path | str | None = DEFAULT_DB_PATH,
    *,
    cnpjs_alvo: list[str] | set[str] | None = None,
    usar_rede: bool | None = None,
    api_key: str | None = None,
    client: httpx.Client | None = None,
    max_cnpjs: int | None = None,
    intervalo_seg: float | None = None,
    data_referencia: date | None = None,
) -> dict[str, Any]:
    """Sincroniza sanções oficiais da CGU (CEIS/CNEP/CEPIM) no SQLite com fallback offline determinístico."""
    caminho = resolver_caminho_sqlite(db_path)
    garantir_tabela_sancoes_cgu(caminho)

    if cnpjs_alvo is not None:
        cnpjs_validos = sorted({c for doc in cnpjs_alvo if (c := extrair_cnpj_pj_valido(doc))})
        atualizacao_parcial = True
    else:
        cnpjs_validos = coletar_cnpjs_alvo_banco(caminho)
        atualizacao_parcial = False

    if max_cnpjs is None:
        env_max = os.getenv("VIGIA_CGU_MAX_CNPJS", "0").strip()
        try:
            max_cnpjs = int(env_max) if env_max else 0
        except ValueError:
            max_cnpjs = 0
    if max_cnpjs and max_cnpjs > 0:
        cnpjs_validos = cnpjs_validos[:max_cnpjs]

    rede_ativa = resolver_usar_rede(usar_rede)
    chave = (api_key if api_key is not None else os.getenv("CGU_API_KEY", "")).strip()

    # Fallback determinístico 1: modo offline (PYTEST_CURRENT_TEST ou VIGIA_USAR_REDE=0)
    if not rede_ativa:
        total_existente, vigentes_existentes = _contar_sancoes_existentes(caminho)
        origem_offline = "offline_teste" if "PYTEST_CURRENT_TEST" in os.environ else "offline_configurado"
        registrar_metadata_sancoes_cgu(
            caminho,
            origem=origem_offline,
            recurso_nome="CGU CEIS/CNEP/CEPIM (modo offline)",
            competencia="offline",
            fonte_url=CGU_SWAGGER_URL,
            total_registros=total_existente,
        )
        return {
            "status": "offline",
            "origem": origem_offline,
            "total_cnpjs_consultados": 0,
            "total_sancoes": total_existente,
            "total_vigentes": vigentes_existentes,
            "fonte_url": CGU_SWAGGER_URL,
        }

    # Fallback determinístico 2: chave CGU_API_KEY ausente ou vazia
    if not chave:
        total_existente, vigentes_existentes = _contar_sancoes_existentes(caminho)
        registrar_metadata_sancoes_cgu(
            caminho,
            origem="offline_sem_chave",
            recurso_nome="CGU CEIS/CNEP/CEPIM (CGU_API_KEY não configurada)",
            competencia="sem-chave",
            fonte_url=CGU_SWAGGER_URL,
            total_registros=total_existente,
        )
        return {
            "status": "sem_chave",
            "origem": "offline_sem_chave",
            "total_cnpjs_consultados": 0,
            "total_sancoes": total_existente,
            "total_vigentes": vigentes_existentes,
            "fonte_url": CGU_SWAGGER_URL,
        }

    pausa = (
        DEFAULT_INTERVALO_REQUISICAO_SEG
        if intervalo_seg is None and client is None
        else float(intervalo_seg or 0.0)
    )
    cliente_proprio = client is None
    http_client = client or httpx.Client(follow_redirects=True, timeout=DEFAULT_TIMEOUT_SEGUNDOS)
    registros_coletados: list[dict[str, Any]] = []
    erros_consulta = 0

    try:
        for idx, cnpj in enumerate(cnpjs_validos):
            try:
                encontrados = consultar_sancoes_cgu_por_cnpj(
                    cnpj,
                    chave,
                    client=http_client,
                    intervalo_seg=pausa,
                    data_referencia=data_referencia,
                )
                registros_coletados.extend(encontrados)
            except Exception:
                erros_consulta += 1
            if pausa > 0 and idx < len(cnpjs_validos) - 1:
                time.sleep(pausa)
    finally:
        if cliente_proprio:
            http_client.close()

    # Se todas as consultas falharam por erro de rede, preserva registros anteriores sem quebrar o pipeline
    if cnpjs_validos and erros_consulta == len(cnpjs_validos):
        total_existente, vigentes_existentes = _contar_sancoes_existentes(caminho)
        registrar_metadata_sancoes_cgu(
            caminho,
            origem="fallback_erro_rede",
            recurso_nome="CGU CEIS/CNEP/CEPIM (indisponibilidade temporária)",
            competencia="fallback-rede",
            fonte_url=CGU_SWAGGER_URL,
            total_registros=total_existente,
        )
        return {
            "status": "erro_rede",
            "origem": "fallback_erro_rede",
            "total_cnpjs_consultados": len(cnpjs_validos),
            "total_sancoes": total_existente,
            "total_vigentes": vigentes_existentes,
            "fonte_url": CGU_SWAGGER_URL,
        }

    with conectar_banco(caminho) as conn:
        if atualizacao_parcial:
            for cnpj in cnpjs_validos:
                conn.execute("DELETE FROM sancoes_cgu WHERE cnpj = ?", (cnpj,))
        else:
            conn.execute("DELETE FROM sancoes_cgu")

        if registros_coletados:
            conn.executemany(
                """
                INSERT INTO sancoes_cgu (
                    cnpj, cadastro, nome_sancionado, tipo_sancao, orgao_sancionador,
                    data_inicio_sancao, data_fim_sancao, vigente, fonte_url, atualizado_em
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        r["cnpj"],
                        r["cadastro"],
                        r["nome_sancionado"],
                        r["tipo_sancao"],
                        r["orgao_sancionador"],
                        r["data_inicio_sancao"],
                        r["data_fim_sancao"],
                        int(r["vigente"]),
                        r["fonte_url"],
                        r["atualizado_em"],
                    )
                    for r in registros_coletados
                ],
            )
        conn.commit()

    total_final, vigentes_final = _contar_sancoes_existentes(caminho)
    competencia_hoje = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    registrar_metadata_sancoes_cgu(
        caminho,
        origem="oficial_cgu",
        recurso_nome="Portal da Transparência CGU (CEIS/CNEP/CEPIM)",
        competencia=competencia_hoje,
        fonte_url=CGU_SWAGGER_URL,
        total_registros=total_final,
    )

    return {
        "status": "ok",
        "origem": "oficial_cgu",
        "total_cnpjs_consultados": len(cnpjs_validos),
        "total_sancoes": total_final,
        "total_vigentes": vigentes_final,
        "fonte_url": CGU_SWAGGER_URL,
    }


if __name__ == "__main__":
    resumo = carregar_sancoes_cgu_no_banco()
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
