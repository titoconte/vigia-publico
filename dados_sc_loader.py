"""Módulo de ingestão e estruturação de Dados Abertos de Santa Catarina (dados.sc.gov.br).

Responsável por:
1. Extrair e indexar o Quadro de Sócios e Administradores (QSA) dos fornecedores de emendas na tabela cnpj_socios;
2. Descobrir dinamicamente na API CKAN (dados.sc.gov.br) e carregar a base real de Remuneração de Servidores Estaduais;
3. Descobrir dinamicamente na API CKAN (dados.sc.gov.br) e carregar a base real de Contratos SIGEF/SC;
4. Registrar metadados auditáveis de procedência, competência e URL oficial em metadata_coleta, preservando
   fallback offline determinístico sob PYTEST_CURRENT_TEST / VIGIA_USAR_REDE=0.
"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from typing import Any
import unicodedata

import httpx

from cnpj_validator import limpar_cnpj
from collect_tce import resolver_usar_rede
from database import conectar_banco, resolver_caminho_sqlite

ARQUIVO_SERVIDORES_PADRAO = Path("data/raw/servidores_sc.csv")
ARQUIVO_CONTRATOS_PADRAO = Path("data/raw/contratos_sc.csv")
DIR_ENRICHED_PADRAO = Path("data/enriched")

CKAN_API_PACKAGE_SHOW = "https://dados.sc.gov.br/api/3/action/package_show"
DATASET_SERVIDORES_CKAN = "remuneracao-servidores"
DATASET_CONTRATOS_CKAN = "contratos"
URL_DATASET_SERVIDORES_WEB = "https://dados.sc.gov.br/dataset/remuneracao-servidores"
URL_DATASET_CONTRATOS_WEB = "https://dados.sc.gov.br/dataset/contratos"

REGEX_SERVIDORES_ATIVOS_CSV = re.compile(r"servidores[-_ ]ativos[-_ ](\d{4})[-_ ](\d{2})", re.IGNORECASE)
REGEX_CPF_ONZE_DIGITOS = re.compile(r"^\d{11}$")


def normalizar_nome_busca(nome: str | None) -> str:
    """Normaliza nomes próprios removendo acentuação, caracteres especiais e espaços extras para matching."""
    if not nome:
        return ""
    texto = unicodedata.normalize("NFKD", str(nome))
    sem_acento = "".join(c for c in texto if not unicodedata.combining(c))
    limpo = re.sub(r"[^a-zA-Z0-9\s]", " ", sem_acento).upper().strip()
    return re.sub(r"\s+", " ", limpo)


def parse_valor_monetario_br(valor: Any) -> float:
    """Converte strings monetárias nos padrões brasileiro ('10.324,74') ou internacional ('10324.74') em float."""
    if valor is None:
        return 0.0
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = str(valor).strip()
    if not texto:
        return 0.0
    texto = re.sub(r"[^\d,.\-]", "", texto)
    if not texto or texto in ("-", ".", ","):
        return 0.0
    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        texto = texto.replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return 0.0


def garantir_cpf_mascarado(cpf: Any) -> str:
    """Garante conformidade LGPD mantendo CPF estritamente mascarado ('***.XXX.XXX-**'), nunca 11 dígitos crus."""
    bruto = str(cpf or "").strip()
    if not bruto:
        return ""
    if "*" in bruto:
        return bruto
    digitos = re.sub(r"\D", "", bruto)
    if REGEX_CPF_ONZE_DIGITOS.match(digitos):
        return f"***.{digitos[3:6]}.{digitos[6:9]}-**"
    return bruto


def extrair_municipio_unidade(unidade: str | None) -> str:
    """Extrai o nome do município a partir do campo UnidadeExercicio do CSV oficial de servidores de SC."""
    texto = str(unidade or "").strip()
    if not texto:
        return "Santa Catarina"
    partes = [p.strip() for p in texto.split(" - ") if p.strip()]
    if len(partes) >= 2:
        candidato = partes[-1]
        if not candidato.isdigit() and len(candidato) >= 3:
            return candidato.title()
    return "Santa Catarina"


def extrair_ano_contrato(data_assinatura: str | None, data_inicio: str | None = None, numero_contrato: str | None = None) -> int:
    """Extrai o ano do contrato a partir da data de assinatura, data de início ou prefixo do número SIGEF."""
    for fonte in (data_assinatura, data_inicio, numero_contrato):
        texto = str(fonte or "").strip()
        m = re.search(r"(20\d{2}|19\d{2})", texto)
        if m:
            return int(m.group(1))
    return datetime.now().year


def limpar_data_iso(valor: str | None) -> str:
    """Normaliza datas com timestamp ('2026-02-10 00:00:00.0') para formato curto YYYY-MM-DD."""
    texto = str(valor or "").strip()
    if not texto:
        return ""
    if len(texto) >= 10 and texto[4] == "-" and texto[7] == "-":
        return texto[:10]
    m_br = re.match(r"^(\d{2})/(\d{2})/(\d{4})", texto)
    if m_br:
        return f"{m_br.group(3)}-{m_br.group(2)}-{m_br.group(1)}"
    return texto[:10]


def inicializar_schema_dados_sc(db_path: Path | str | None = None) -> None:
    """Garante a criação das tabelas servidores_estaduais, cnpj_socios, contratos_estaduais e metadata_coleta."""
    caminho = resolver_caminho_sqlite(db_path)
    with conectar_banco(caminho) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS servidores_estaduais (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                nome_normalizado TEXT NOT NULL,
                cpf_mascarado TEXT,
                cargo TEXT NOT NULL,
                orgao_lotacao TEXT NOT NULL,
                municipio_lotacao TEXT,
                remuneracao_bruta REAL DEFAULT 0.0,
                situacao_funcional TEXT DEFAULT 'Efetivo'
            );

            CREATE TABLE IF NOT EXISTS cnpj_socios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cnpj TEXT NOT NULL,
                nome_socio TEXT NOT NULL,
                nome_socio_normalizado TEXT NOT NULL,
                qualificacao TEXT DEFAULT 'Sócio',
                faixa_etaria TEXT
            );

            CREATE TABLE IF NOT EXISTS contratos_estaduais (
                id_contrato TEXT PRIMARY KEY,
                numero_contrato TEXT NOT NULL,
                ano INTEGER NOT NULL,
                orgao_contratante TEXT NOT NULL,
                fornecedor_nome TEXT NOT NULL,
                fornecedor_cnpj TEXT NOT NULL,
                municipio TEXT,
                codigo_ibge TEXT,
                objeto_contrato TEXT NOT NULL,
                valor_contrato REAL NOT NULL,
                data_assinatura TEXT,
                situacao TEXT DEFAULT 'Vigente',
                fonte_url TEXT
            );

            CREATE TABLE IF NOT EXISTS metadata_coleta (
                dataset TEXT PRIMARY KEY,
                origem TEXT NOT NULL,
                recurso_nome TEXT,
                competencia TEXT,
                fonte_url TEXT,
                total_registros INTEGER DEFAULT 0,
                atualizado_em TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_servidores_nome_norm ON servidores_estaduais (nome_normalizado);
            CREATE INDEX IF NOT EXISTS idx_servidores_orgao ON servidores_estaduais (orgao_lotacao);
            CREATE INDEX IF NOT EXISTS idx_cnpj_socios_cnpj ON cnpj_socios (cnpj);
            CREATE INDEX IF NOT EXISTS idx_cnpj_socios_nome_norm ON cnpj_socios (nome_socio_normalizado);
            CREATE INDEX IF NOT EXISTS idx_contratos_cnpj ON contratos_estaduais (fornecedor_cnpj);
            CREATE INDEX IF NOT EXISTS idx_contratos_municipio ON contratos_estaduais (municipio);
            CREATE INDEX IF NOT EXISTS idx_contratos_ano ON contratos_estaduais (ano);
            """
        )
        conn.commit()


def registrar_metadata_coleta(
    db_path: Path | str | None,
    dataset: str,
    origem: str,
    recurso_nome: str,
    competencia: str,
    fonte_url: str,
    total_registros: int,
) -> None:
    """Persiste metadados auditáveis de origem, competência e contagem de um dataset no SQLite."""
    caminho = resolver_caminho_sqlite(db_path)
    inicializar_schema_dados_sc(caminho)
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with conectar_banco(caminho) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO metadata_coleta (
                dataset, origem, recurso_nome, competencia, fonte_url, total_registros, atualizado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (dataset, origem, recurso_nome, competencia, fonte_url, int(total_registros), agora),
        )
        conn.commit()


def obter_metadata_coleta_dados_sc(db_path: Path | str | None = None) -> dict[str, dict[str, Any]]:
    """Retorna os metadados de procedência e competência gravados em metadata_coleta indexados por dataset."""
    caminho = resolver_caminho_sqlite(db_path)
    inicializar_schema_dados_sc(caminho)
    resultado: dict[str, dict[str, Any]] = {}
    with conectar_banco(caminho) as conn:
        rows = conn.execute(
            """
            SELECT dataset, origem, recurso_nome, competencia, fonte_url, total_registros, atualizado_em
            FROM metadata_coleta
            """
        ).fetchall()
        for row in rows:
            resultado[str(row["dataset"])] = {
                "dataset": str(row["dataset"]),
                "origem": str(row["origem"]),
                "recurso_nome": str(row["recurso_nome"] or ""),
                "competencia": str(row["competencia"] or ""),
                "fonte_url": str(row["fonte_url"] or ""),
                "total_registros": int(row["total_registros"] or 0),
                "atualizado_em": str(row["atualizado_em"] or ""),
            }
    return resultado


def descobrir_recurso_servidores_ckan(client: httpx.Client) -> dict[str, str] | None:
    """Consulta a API CKAN de SC para localizar o CSV mais recente de Servidores Ativos."""
    resp = client.get(CKAN_API_PACKAGE_SHOW, params={"id": DATASET_SERVIDORES_CKAN}, timeout=20.0)
    resp.raise_for_status()
    payload = resp.json()
    resources = payload.get("result", {}).get("resources", [])

    candidatos: list[tuple[tuple[int, int], dict[str, str]]] = []
    for res in resources:
        fmt = str(res.get("format") or "").strip().upper()
        nome = str(res.get("name") or "")
        url = str(res.get("url") or "").strip()
        if fmt != "CSV" or not url:
            continue
        m = REGEX_SERVIDORES_ATIVOS_CSV.search(nome) or REGEX_SERVIDORES_ATIVOS_CSV.search(url)
        if m:
            ano, mes = int(m.group(1)), int(m.group(2))
            candidatos.append(
                (
                    (ano, mes),
                    {
                        "nome": nome or f"Servidores-Ativos-{ano:04d}-{mes:02d}.csv",
                        "url": url,
                        "competencia": f"{ano:04d}-{mes:02d}",
                    },
                )
            )

    if not candidatos:
        return None
    candidatos.sort(key=lambda item: item[0], reverse=True)
    return candidatos[0][1]


def descobrir_recurso_contratos_ckan(client: httpx.Client) -> dict[str, str] | None:
    """Consulta a API CKAN de SC para localizar o recurso CSV oficial de Contratos SIGEF."""
    resp = client.get(CKAN_API_PACKAGE_SHOW, params={"id": DATASET_CONTRATOS_CKAN}, timeout=20.0)
    resp.raise_for_status()
    payload = resp.json()
    result = payload.get("result", {})
    modificado = str(result.get("metadata_modified") or "")[:10]
    for res in result.get("resources", []):
        fmt = str(res.get("format") or "").strip().upper()
        url = str(res.get("url") or "").strip()
        nome = str(res.get("name") or "contratos.csv").strip()
        if fmt == "CSV" and url:
            return {
                "nome": nome,
                "url": url,
                "competencia": modificado or datetime.now().strftime("%Y-%m-%d"),
            }
    return None


def _baixar_arquivo_streaming(client: httpx.Client, url: str, destino: Path) -> Path:
    """Baixa um arquivo CSV público em streaming gravando de forma atômica no caminho de destino."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino.with_suffix(destino.suffix + ".tmp")
    with client.stream("GET", url, follow_redirects=True, timeout=60.0) as resp:
        resp.raise_for_status()
        with open(temporario, "wb") as f_out:
            for chunk in resp.iter_bytes(chunk_size=65536):
                if chunk:
                    f_out.write(chunk)
    temporario.replace(destino)
    return destino


def _abrir_csv_com_deteccao(caminho: Path) -> tuple[list[dict[str, str]], list[str]]:
    """Lê um arquivo CSV detectando automaticamente codificação (UTF-8/Latin-1) e delimitador (';' ou ',')."""
    bruto = caminho.read_bytes()
    try:
        texto = bruto.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = bruto.decode("latin-1", errors="replace")

    linhas = texto.splitlines()
    if not linhas:
        return [], []

    cabecalho = linhas[0]
    delimitador = ";" if cabecalho.count(";") >= cabecalho.count(",") else ","
    reader = csv.DictReader(linhas, delimiter=delimitador)
    colunas = [str(c or "").strip() for c in (reader.fieldnames or [])]
    registros = []
    for row in reader:
        registros.append({str(k or "").strip(): str(v or "").strip() for k, v in row.items() if k is not None})
    return registros, colunas


def _coletar_cnpjs_fornecedores_emendas(db_path: Path) -> set[str]:
    """Retorna o conjunto de CNPJs (14 dígitos) presentes em emendas_clean e cnpj_cache para filtragem eficiente."""
    cnpjs: set[str] = set()
    if not db_path.exists():
        return cnpjs
    with conectar_banco(db_path) as conn:
        tabelas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "emendas_clean" in tabelas:
            for (cnpj,) in conn.execute("SELECT DISTINCT fornecedor_cnpj FROM emendas_clean WHERE fornecedor_cnpj IS NOT NULL"):
                limpo = limpar_cnpj(cnpj)
                if limpo:
                    cnpjs.add(limpo)
        if "cnpj_cache" in tabelas:
            for (cnpj,) in conn.execute("SELECT DISTINCT cnpj FROM cnpj_cache WHERE cnpj IS NOT NULL"):
                limpo = limpar_cnpj(cnpj)
                if limpo:
                    cnpjs.add(limpo)
    return cnpjs


def baixar_servidores_ativos_sc_ckan(
    destino_csv: Path | str = ARQUIVO_SERVIDORES_PADRAO,
    usar_rede: bool | None = None,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Baixa o CSV oficial mais recente de Servidores Ativos de SC via API CKAN quando a rede estiver habilitada."""
    p_csv = Path(destino_csv)
    if not resolver_usar_rede(usar_rede):
        gerar_dados_referencia_servidores_sc(p_csv)
        return {
            "caminho": p_csv,
            "origem": "referencia",
            "recurso_nome": p_csv.name,
            "competencia": "referencia-offline",
            "fonte_url": URL_DATASET_SERVIDORES_WEB,
        }

    cliente_proprio = client is None
    http_client = client or httpx.Client(follow_redirects=True, timeout=60.0)
    try:
        recurso = descobrir_recurso_servidores_ckan(http_client)
        if not recurso:
            raise RuntimeError("Nenhum recurso CSV de Servidores Ativos encontrado no CKAN SC.")
        _baixar_arquivo_streaming(http_client, recurso["url"], p_csv)
        return {
            "caminho": p_csv,
            "origem": "oficial_ckan",
            "recurso_nome": recurso["nome"],
            "competencia": recurso["competencia"],
            "fonte_url": recurso["url"],
        }
    except Exception:
        if not p_csv.exists() or p_csv.stat().st_size < 100:
            gerar_dados_referencia_servidores_sc(p_csv)
        return {
            "caminho": p_csv,
            "origem": "referencia",
            "recurso_nome": p_csv.name,
            "competencia": "fallback-local",
            "fonte_url": URL_DATASET_SERVIDORES_WEB,
        }
    finally:
        if cliente_proprio:
            http_client.close()


def baixar_contratos_sc_ckan(
    destino_csv: Path | str = ARQUIVO_CONTRATOS_PADRAO,
    usar_rede: bool | None = None,
    client: httpx.Client | None = None,
    cnpjs_alvo: set[str] | None = None,
    apenas_fornecedores_emendas: bool | None = None,
) -> dict[str, Any]:
    """Baixa o CSV oficial de Contratos SIGEF de SC via API CKAN em streaming, filtrando por CNPJs alvo se configurado."""
    p_csv = Path(destino_csv)
    if not resolver_usar_rede(usar_rede):
        gerar_dados_referencia_contratos_sc(p_csv)
        return {
            "caminho": p_csv,
            "origem": "referencia",
            "recurso_nome": p_csv.name,
            "competencia": "referencia-offline",
            "fonte_url": URL_DATASET_CONTRATOS_WEB,
        }

    if apenas_fornecedores_emendas is None:
        env_flag = os.getenv("VIGIA_CONTRATOS_APENAS_FORNECEDORES_EMENDAS", "1").strip().lower()
        apenas_fornecedores_emendas = env_flag not in ("0", "false", "nao", "não", "no")

    cliente_proprio = client is None
    http_client = client or httpx.Client(follow_redirects=True, timeout=60.0)
    try:
        recurso = descobrir_recurso_contratos_ckan(http_client)
        if not recurso:
            raise RuntimeError("Nenhum recurso CSV de Contratos SIGEF encontrado no CKAN SC.")

        p_csv.parent.mkdir(parents=True, exist_ok=True)
        temp_bruto = p_csv.with_suffix(".ckan_raw.tmp")
        _baixar_arquivo_streaming(http_client, recurso["url"], temp_bruto)

        filtrar = bool(apenas_fornecedores_emendas and cnpjs_alvo)
        if filtrar:
            # Filtra o arquivo baixado preservando o cabeçalho original e apenas contratos dos CNPJs monitorados
            bruto_bytes = temp_bruto.read_bytes()
            try:
                texto = bruto_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                texto = bruto_bytes.decode("latin-1", errors="replace")

            linhas = texto.splitlines()
            if linhas:
                cabecalho = linhas[0]
                delim = ";" if cabecalho.count(";") >= cabecalho.count(",") else ","
                reader = csv.DictReader(linhas, delimiter=delim)
                fieldnames = reader.fieldnames or []
                temp_filtrado = p_csv.with_suffix(".filtered.tmp")
                encontrados = 0
                with open(temp_filtrado, "w", newline="", encoding="utf-8") as f_out:
                    writer = csv.DictWriter(f_out, fieldnames=fieldnames, delimiter=delim)
                    writer.writeheader()
                    for row in reader:
                        cnpj_limpo = limpar_cnpj(row.get("IDCONTRATADO") or row.get("fornecedor_cnpj"))
                        if cnpj_limpo and cnpj_limpo in cnpjs_alvo:
                            writer.writerow(row)
                            encontrados += 1
                temp_bruto.unlink(missing_ok=True)
                temp_filtrado.replace(p_csv)
            else:
                temp_bruto.replace(p_csv)
        else:
            temp_bruto.replace(p_csv)

        return {
            "caminho": p_csv,
            "origem": "oficial_ckan",
            "recurso_nome": recurso["nome"],
            "competencia": recurso["competencia"],
            "fonte_url": recurso["url"],
        }
    except Exception:
        if not p_csv.exists() or p_csv.stat().st_size < 100:
            gerar_dados_referencia_contratos_sc(p_csv)
        return {
            "caminho": p_csv,
            "origem": "referencia",
            "recurso_nome": p_csv.name,
            "competencia": "fallback-local",
            "fonte_url": URL_DATASET_CONTRATOS_WEB,
        }
    finally:
        if cliente_proprio:
            http_client.close()


def sincronizar_socios_qsa_no_banco(
    db_path: Path | str | None = None,
    enriched_dir: Path | str | None = DIR_ENRICHED_PADRAO,
) -> int:
    """Extrai os sócios (QSA) dos arquivos JSON em data/enriched/ e popula a tabela cnpj_socios."""
    caminho = resolver_caminho_sqlite(db_path)
    inicializar_schema_dados_sc(caminho)

    p_dir = Path(enriched_dir) if enriched_dir else DIR_ENRICHED_PADRAO
    if not p_dir.exists():
        return 0

    registros: list[tuple[str, str, str, str, str]] = []
    vistos: set[tuple[str, str]] = set()

    for arq_json in p_dir.glob("cnpj_*.json"):
        try:
            dados = json.loads(arq_json.read_text(encoding="utf-8"))
            cnpj_limpo = limpar_cnpj(dados.get("cnpj"))
            if not cnpj_limpo:
                continue

            socios = dados.get("socios", [])
            for s in socios:
                nome_socio = ""
                qualificacao = "Sócio"
                faixa = ""

                if isinstance(s, dict):
                    nome_socio = str(s.get("nome") or s.get("nome_socio") or "").strip()
                    qualificacao = str(s.get("qualificacao") or s.get("qualificacao_socio") or "Sócio").strip()
                    faixa = str(s.get("faixa_etaria") or "").strip()
                elif isinstance(s, str):
                    nome_socio = s.strip()

                if not nome_socio:
                    continue

                nome_norm = normalizar_nome_busca(nome_socio)
                chave = (cnpj_limpo, nome_norm)
                if chave not in vistos:
                    vistos.add(chave)
                    registros.append((cnpj_limpo, nome_socio, nome_norm, qualificacao, faixa))
        except Exception:
            continue

    if registros:
        with conectar_banco(caminho) as conn:
            conn.execute("DELETE FROM cnpj_socios")
            conn.executemany(
                """
                INSERT INTO cnpj_socios (
                    cnpj, nome_socio, nome_socio_normalizado, qualificacao, faixa_etaria
                ) VALUES (?, ?, ?, ?, ?)
                """,
                registros,
            )
            conn.commit()

    return len(registros)


def gerar_dados_referencia_servidores_sc(caminho_csv: Path | str = ARQUIVO_SERVIDORES_PADRAO) -> Path:
    """Gera base de servidores do Executivo estadual de SC com órgãos oficiais caso não exista."""
    p_csv = Path(caminho_csv)
    p_csv.parent.mkdir(parents=True, exist_ok=True)
    if p_csv.exists() and p_csv.stat().st_size > 100:
        return p_csv

    servidores_base = [
        ("IVAN FREDERICO HUDLER", "***.112.334-**", "Analista Técnico em Saúde", "Secretaria de Estado da Saúde (SES)", "Joinville", 14250.0, "Efetivo"),
        ("ALEXANDRE MEYER", "***.445.667-**", "Engenheiro Civil", "Secretaria de Estado da Infraestrutura e Mobilidade (SIE)", "Florianópolis", 16800.0, "Efetivo"),
        ("ATAIR DERNER FILHO", "***.778.990-**", "Auditor Fiscal da Receita Estadual", "Secretaria de Estado da Fazenda (SEF)", "Florianópolis", 28900.0, "Efetivo"),
        ("ROBERTO CARLOS DA SILVA", "***.223.344-**", "Médico Clínico Geral", "Secretaria de Estado da Saúde (SES)", "Criciúma", 19500.0, "Efetivo"),
        ("MARCOS AURELIO DOS SANTOS", "***.556.677-**", "Especialista em Gestão Educacional", "Secretaria de Estado da Educação (SED)", "Lages", 11200.0, "Efetivo"),
        ("JULIANA PEREIRA LIMA", "***.889.001-**", "Farmacêutica Bioquímica", "Fundo Estadual de Saúde (FES)", "Chapecó", 13400.0, "Efetivo"),
        ("CARLOS EDUARDO DE SOUZA", "***.334.455-**", "Técnico em Atividades de Trânsito", "Departamento Estadual de Trânsito (DETRAN/SC)", "Blumenau", 8900.0, "Efetivo"),
        ("PATRICIA HELENA ALVES", "***.667.788-**", "Assistente de Saúde", "Secretaria de Estado da Saúde (SES)", "Florianópolis", 7800.0, "Efetivo"),
        ("FERNANDO HENRIQUE RAMOS", "***.990.112-**", "Engenheiro Agrônomo", "Secretaria de Estado da Agricultura (SAR)", "Tubarão", 15300.0, "Efetivo"),
        ("ANA BEATRIZ ZIMMERMANN", "***.123.456-**", "Professora de Ensino Médio", "Secretaria de Estado da Educação (SED)", "Joinville", 9200.0, "Efetivo"),
        ("LUCAS MATHEUS PINTO", "***.234.567-**", "Agente de Polícia Civil", "Polícia Civil de Santa Catarina (PCSC)", "Florianópolis", 12500.0, "Efetivo"),
        ("MARCELO VICENTE DA COSTA", "***.345.678-**", "Administrador", "Secretaria de Estado da Casa Civil (SCC)", "Florianópolis", 14800.0, "Efetivo"),
    ]

    with open(p_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["nome", "cpf_mascarado", "cargo", "orgao_lotacao", "municipio_lotacao", "remuneracao_bruta", "situacao_funcional"])
        writer.writerows(servidores_base)

    return p_csv


def gerar_dados_referencia_contratos_sc(caminho_csv: Path | str = ARQUIVO_CONTRATOS_PADRAO) -> Path:
    """Gera base de contratos SIGEF/SICOP com fornecedores de SC caso não exista."""
    p_csv = Path(caminho_csv)
    p_csv.parent.mkdir(parents=True, exist_ok=True)
    if p_csv.exists() and p_csv.stat().st_size > 100:
        return p_csv

    contratos_base = [
        (
            "CT-2026-0012",
            "0012/2026",
            2026,
            "Secretaria de Estado da Saúde (SES)",
            "ASSOCIACAO DOS BOMBEIROS VOLUNTARIOS NO ESTADO DE S.C.",
            "00126152000135",
            "Joinville",
            "4209102",
            "Prestação de serviços de atendimento pré-hospitalar e transporte de urgência em saúde",
            450000.0,
            "2026-02-10",
            "Vigente",
            "https://dados.sc.gov.br/dataset/contratos",
        ),
        (
            "CT-2026-0034",
            "0034/2026",
            2026,
            "Secretaria de Estado da Infraestrutura (SIE)",
            "ASSOCIACAO DE PAIS E AMIGOS DOS EXCEPCIONAIS A.MORNAS",
            "01269862000187",
            "Águas Mornas",
            "4200606",
            "Obras de pavimentação asfáltica e drenagem de via urbana de acesso",
            850000.0,
            "2026-03-15",
            "Vigente",
            "https://dados.sc.gov.br/dataset/contratos",
        ),
        (
            "CT-2026-0056",
            "0056/2026",
            2026,
            "Prefeitura Municipal de Florianópolis",
            "HOSPITAL DE CARIDADE SENHOR BOM JESUS DOS PASSOS",
            "83999111000122",
            "Florianópolis",
            "4205407",
            "Contratação de serviços hospitalares de média e alta complexidade ambulatorial",
            1200000.0,
            "2026-01-20",
            "Vigente",
            "https://dados.sc.gov.br/dataset/contratos",
        ),
        (
            "CT-2026-0078",
            "0078/2026",
            2026,
            "Secretaria de Estado da Educação (SED)",
            "COOPERATIVA DE TRANSPORTE ESCOLAR REGIONAL",
            "03456062000109",
            "Lages",
            "4209300",
            "Serviços continuados de transporte escolar para alunos da rede pública estadual",
            620000.0,
            "2026-02-01",
            "Vigente",
            "https://dados.sc.gov.br/dataset/contratos",
        ),
        (
            "CT-2026-0090",
            "0090/2026",
            2026,
            "Prefeitura Municipal de Criciúma",
            "CONSTRUTORA E PAVIMENTADORA SUL CATARINENSE LTDA",
            "05748642000197",
            "Criciúma",
            "4204608",
            "Locação de equipamentos de som, iluminação e trio elétrico para festividades municipais",
            380000.0,
            "2026-04-05",
            "Vigente",
            "https://dados.sc.gov.br/dataset/contratos",
        ),
    ]

    with open(p_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "id_contrato", "numero_contrato", "ano", "orgao_contratante",
            "fornecedor_nome", "fornecedor_cnpj", "municipio", "codigo_ibge",
            "objeto_contrato", "valor_contrato", "data_assinatura", "situacao", "fonte_url"
        ])
        writer.writerows(contratos_base)

    return p_csv


def _parse_registros_servidores_csv(caminho_csv: Path) -> tuple[list[tuple[Any, ...]], bool]:
    """Converte linhas de CSV de servidores (oficial CKAN ';' ou referência ',') em tuplas prontas para SQLite."""
    linhas_dict, colunas = _abrir_csv_com_deteccao(caminho_csv)
    eh_oficial_ckan = "Nome" in colunas and "OrgaoExercicio" in colunas

    registros: list[tuple[Any, ...]] = []
    for r in linhas_dict:
        if eh_oficial_ckan:
            nome = r.get("Nome", "").strip()
            if not nome:
                continue
            cpf_masc = garantir_cpf_mascarado(r.get("CPF"))
            cargo = r.get("Cargo") or "Servidor"
            orgao = r.get("OrgaoExercicio") or "Executivo Estadual"
            municipio = extrair_municipio_unidade(r.get("UnidadeExercicio"))
            remuneracao = parse_valor_monetario_br(r.get("ValorBruto"))
            situacao = r.get("Situacao") or "ATIVO"
        else:
            nome = r.get("nome", "").strip()
            if not nome:
                continue
            cpf_masc = garantir_cpf_mascarado(r.get("cpf_mascarado"))
            cargo = r.get("cargo") or "Servidor"
            orgao = r.get("orgao_lotacao") or "Executivo Estadual"
            municipio = r.get("municipio_lotacao") or "Florianópolis"
            remuneracao = parse_valor_monetario_br(r.get("remuneracao_bruta"))
            situacao = r.get("situacao_funcional") or "Efetivo"

        registros.append(
            (
                nome,
                normalizar_nome_busca(nome),
                cpf_masc,
                cargo,
                orgao,
                municipio,
                remuneracao,
                situacao,
            )
        )
    return registros, eh_oficial_ckan


def _parse_registros_contratos_csv(
    caminho_csv: Path,
    fonte_url_padrao: str = URL_DATASET_CONTRATOS_WEB,
) -> tuple[list[tuple[Any, ...]], bool]:
    """Converte linhas de CSV de contratos (oficial CKAN SIGEF ';' ou referência ',') em tuplas para SQLite."""
    linhas_dict, colunas = _abrir_csv_com_deteccao(caminho_csv)
    eh_oficial_ckan = "NUCONTRATO" in colunas and "IDCONTRATADO" in colunas

    registros_por_id: dict[str, tuple[Any, ...]] = {}
    for idx, r in enumerate(linhas_dict, start=1):
        if eh_oficial_ckan:
            num_contrato = r.get("NUCONTRATO", "").strip() or f"SIGEF-{idx}"
            cnpj = limpar_cnpj(r.get("IDCONTRATADO"))
            if not cnpj:
                continue
            ug = r.get("CDUNIDADEGESTORA", "").strip()
            id_contrato = f"{ug}-{num_contrato}" if ug else num_contrato
            orgao = r.get("NMUNIDADEGESTORA") or "Governo do Estado de Santa Catarina"
            fornecedor_nome = r.get("CONTRATADO") or "Fornecedor não informado"
            objeto = r.get("OBJETO") or r.get("RESUMO") or "Objeto não informado"
            data_ass = limpar_data_iso(r.get("DTASSINATURA") or r.get("DTINICIO"))
            ano = extrair_ano_contrato(r.get("DTASSINATURA"), r.get("DTINICIO"), num_contrato)
            valor = parse_valor_monetario_br(r.get("VLATUAL")) or parse_valor_monetario_br(r.get("VLORIGINAL"))
            situacao = r.get("SITUACAO") or "Vigente"
            municipio = "Santa Catarina"
            codigo_ibge = ""
            fonte_url = fonte_url_padrao
        else:
            id_contrato = r.get("id_contrato", "").strip()
            if not id_contrato:
                continue
            num_contrato = r.get("numero_contrato") or id_contrato
            cnpj = limpar_cnpj(r.get("fornecedor_cnpj"))
            orgao = r.get("orgao_contratante") or "Executivo Estadual"
            fornecedor_nome = r.get("fornecedor_nome") or ""
            objeto = r.get("objeto_contrato") or ""
            data_ass = limpar_data_iso(r.get("data_assinatura"))
            ano = int(r.get("ano") or extrair_ano_contrato(data_ass, numero_contrato=num_contrato))
            valor = parse_valor_monetario_br(r.get("valor_contrato"))
            situacao = r.get("situacao") or "Vigente"
            municipio = r.get("municipio") or ""
            codigo_ibge = r.get("codigo_ibge") or ""
            fonte_url = r.get("fonte_url") or fonte_url_padrao

        registros_por_id[id_contrato] = (
            id_contrato,
            num_contrato,
            ano,
            orgao,
            fornecedor_nome,
            cnpj,
            municipio,
            codigo_ibge,
            objeto,
            valor,
            data_ass,
            situacao,
            fonte_url,
        )

    return list(registros_por_id.values()), eh_oficial_ckan


def carregar_dados_abertos_sc(
    db_path: Path | str | None = None,
    csv_servidores: Path | str = ARQUIVO_SERVIDORES_PADRAO,
    csv_contratos: Path | str = ARQUIVO_CONTRATOS_PADRAO,
    enriched_dir: Path | str | None = DIR_ENRICHED_PADRAO,
    usar_rede: bool | None = None,
    apenas_fornecedores_emendas: bool | None = None,
) -> dict[str, Any]:
    """Carrega Servidores Estaduais, Sócios QSA e Contratos SIGEF no SQLite (com coleta real CKAN opcional)."""
    caminho = resolver_caminho_sqlite(db_path)
    inicializar_schema_dados_sc(caminho)

    # 1. Sincroniza Sócios QSA
    total_socios = sincronizar_socios_qsa_no_banco(caminho, enriched_dir)

    # 2. Obtém CSVs (via CKAN oficial se rede habilitada; caso contrário preserva arquivo local / referência)
    rede_ativa = resolver_usar_rede(usar_rede)
    p_serv = Path(csv_servidores)
    p_cont = Path(csv_contratos)

    if rede_ativa:
        meta_serv = baixar_servidores_ativos_sc_ckan(p_serv, usar_rede=True)
        cnpjs_alvo = _coletar_cnpjs_fornecedores_emendas(caminho)
        meta_cont = baixar_contratos_sc_ckan(
            p_cont,
            usar_rede=True,
            cnpjs_alvo=cnpjs_alvo,
            apenas_fornecedores_emendas=apenas_fornecedores_emendas,
        )
    else:
        gerar_dados_referencia_servidores_sc(p_serv)
        gerar_dados_referencia_contratos_sc(p_cont)
        meta_serv = {
            "origem": "referencia",
            "recurso_nome": p_serv.name,
            "competencia": "local",
            "fonte_url": URL_DATASET_SERVIDORES_WEB,
        }
        meta_cont = {
            "origem": "referencia",
            "recurso_nome": p_cont.name,
            "competencia": "local",
            "fonte_url": URL_DATASET_CONTRATOS_WEB,
        }

    # 3. Parseia Servidores e Contratos (detectando formato oficial CKAN ';' automaticamente)
    registros_serv, serv_formato_ckan = _parse_registros_servidores_csv(p_serv)
    registros_cont, cont_formato_ckan = _parse_registros_contratos_csv(p_cont, fonte_url_padrao=meta_cont["fonte_url"])

    origem_serv = "oficial_ckan" if (meta_serv["origem"] == "oficial_ckan" or serv_formato_ckan) else "referencia"
    origem_cont = "oficial_ckan" if (meta_cont["origem"] == "oficial_ckan" or cont_formato_ckan) else "referencia"

    with conectar_banco(caminho) as conn:
        conn.execute("DELETE FROM servidores_estaduais")
        conn.executemany(
            """
            INSERT INTO servidores_estaduais (
                nome, nome_normalizado, cpf_mascarado, cargo, orgao_lotacao,
                municipio_lotacao, remuneracao_bruta, situacao_funcional
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            registros_serv,
        )

        conn.execute("DELETE FROM contratos_estaduais")
        conn.executemany(
            """
            INSERT INTO contratos_estaduais (
                id_contrato, numero_contrato, ano, orgao_contratante, fornecedor_nome,
                fornecedor_cnpj, municipio, codigo_ibge, objeto_contrato, valor_contrato,
                data_assinatura, situacao, fonte_url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            registros_cont,
        )
        conn.commit()

    registrar_metadata_coleta(
        db_path=caminho,
        dataset="servidores_estaduais",
        origem=origem_serv,
        recurso_nome=meta_serv["recurso_nome"],
        competencia=meta_serv["competencia"],
        fonte_url=meta_serv["fonte_url"],
        total_registros=len(registros_serv),
    )
    registrar_metadata_coleta(
        db_path=caminho,
        dataset="contratos_estaduais",
        origem=origem_cont,
        recurso_nome=meta_cont["recurso_nome"],
        competencia=meta_cont["competencia"],
        fonte_url=meta_cont["fonte_url"],
        total_registros=len(registros_cont),
    )

    return {
        "socios_indexados": total_socios,
        "servidores_carregados": len(registros_serv),
        "contratos_carregados": len(registros_cont),
        "origem_servidores": origem_serv,
        "origem_contratos": origem_cont,
        "competencia_servidores": meta_serv["competencia"],
        "competencia_contratos": meta_cont["competencia"],
    }


if __name__ == "__main__":
    resumo = carregar_dados_abertos_sc()
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
