"""Módulo de conexão, inicialização e consultas auxiliares do banco de dados SQLite (com WAL)."""

from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import re
import sqlite3
from typing import Any, Iterator

DEFAULT_DB_PATH = Path("data/vigia_publico.db")
SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"
SQLITE_BUSY_TIMEOUT_MS = 5000

SQL_MIGRACAO_SANCOES_CGU = """
CREATE TABLE IF NOT EXISTS metadata_coleta (
    dataset TEXT PRIMARY KEY,
    origem TEXT NOT NULL,
    recurso_nome TEXT,
    competencia TEXT,
    fonte_url TEXT,
    total_registros INTEGER DEFAULT 0,
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sancoes_cgu (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cnpj TEXT NOT NULL,
    cadastro TEXT NOT NULL,
    nome_sancionado TEXT,
    tipo_sancao TEXT,
    orgao_sancionador TEXT,
    data_inicio_sancao TEXT,
    data_fim_sancao TEXT,
    vigente INTEGER NOT NULL DEFAULT 1,
    fonte_url TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sancoes_cgu_cnpj ON sancoes_cgu (cnpj);
CREATE INDEX IF NOT EXISTS idx_sancoes_cgu_cadastro ON sancoes_cgu (cadastro);
"""

SQL_MIGRACAO_CONTRATOS_PNCP = """
CREATE TABLE IF NOT EXISTS metadata_coleta (
    dataset TEXT PRIMARY KEY,
    origem TEXT NOT NULL,
    recurso_nome TEXT,
    competencia TEXT,
    fonte_url TEXT,
    total_registros INTEGER DEFAULT 0,
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS contratos_pncp (
    numero_controle_pncp TEXT PRIMARY KEY,
    numero_contrato TEXT NOT NULL,
    ano INTEGER NOT NULL,
    orgao_contratante TEXT NOT NULL,
    cnpj_orgao TEXT,
    esfera TEXT,
    uf TEXT,
    municipio TEXT,
    codigo_ibge TEXT,
    fornecedor_nome TEXT NOT NULL,
    fornecedor_cnpj TEXT NOT NULL,
    objeto_contrato TEXT NOT NULL,
    valor_contrato REAL NOT NULL,
    data_assinatura TEXT,
    data_vigencia_inicio TEXT,
    data_vigencia_fim TEXT,
    fonte_url TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_contratos_pncp_cnpj ON contratos_pncp (fornecedor_cnpj);
CREATE INDEX IF NOT EXISTS idx_contratos_pncp_ibge ON contratos_pncp (codigo_ibge);
CREATE INDEX IF NOT EXISTS idx_contratos_pncp_ano ON contratos_pncp (ano);
"""


def _eh_sqlite_memoria(db_path: Path | str | None) -> bool:
    """Identifica se o destino SQLite representa um banco efêmero em memória (':memory:')."""
    if not isinstance(db_path, str):
        return False
    valor = db_path.strip().lower()
    return valor == ":memory:" or valor.startswith("file::memory:")


def resolver_caminho_sqlite(db_path: Path | str | None = None) -> Path:
    """Resolve o caminho do banco SQLite local a partir do parâmetro ou das variáveis de ambiente."""
    if db_path is not None:
        caminho = Path(db_path)
    else:
        env_path = os.getenv("VIGIA_DB_PATH", "").strip()
        if env_path:
            caminho = Path(env_path)
        else:
            db_url = os.getenv("DATABASE_URL", "").strip()
            if db_url.startswith("sqlite:///"):
                caminho = Path(db_url.replace("sqlite:///", "", 1))
            else:
                caminho = DEFAULT_DB_PATH

    caminho.parent.mkdir(parents=True, exist_ok=True)
    return caminho


def conectar_banco(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Abre conexão SQLite com Row factory, busy_timeout e modo WAL seguro para bancos em arquivo."""
    if _eh_sqlite_memoria(db_path):
        conn = sqlite3.connect(str(db_path).strip(), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute(f"PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS};")
        return conn

    caminho = resolver_caminho_sqlite(db_path)
    conn = sqlite3.connect(caminho, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute(f"PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS};")
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
    except sqlite3.OperationalError:
        # Ambientes somente leitura ou sistemas de arquivos sem suporte a WAL seguem sem falha
        pass
    return conn


@contextmanager
def _usar_conexao(
    conn_ou_path: sqlite3.Connection | Path | str | None = None,
) -> Iterator[sqlite3.Connection]:
    """Permite reutilizar uma conexão SQLite já aberta ou abrir e fechar automaticamente a partir do caminho."""
    if isinstance(conn_ou_path, sqlite3.Connection):
        conn_ou_path.row_factory = sqlite3.Row
        yield conn_ou_path
        return

    with conectar_banco(conn_ou_path) as conn:
        yield conn


def garantir_tabela_sancoes_cgu(
    conn_ou_path: sqlite3.Connection | Path | str | None = None,
) -> None:
    """Garante de forma retrocompatível a existência das tabelas sancoes_cgu e metadata_coleta com índices."""
    with _usar_conexao(conn_ou_path) as conn:
        conn.executescript(SQL_MIGRACAO_SANCOES_CGU)
        conn.commit()


def garantir_tabela_contratos_pncp(
    conn_ou_path: sqlite3.Connection | Path | str | None = None,
) -> None:
    """Garante de forma retrocompatível a existência da tabela contratos_pncp e seus índices no SQLite."""
    with _usar_conexao(conn_ou_path) as conn:
        conn.executescript(SQL_MIGRACAO_CONTRATOS_PNCP)
        conn.commit()


def inicializar_schema(db_path: Path | str | None = None, schema_path: Path | str = SCHEMA_FILE) -> Path:
    """Executa o script schema.sql garantindo a criação de todas as tabelas, índices e migrações CGU/PNCP."""
    caminho_db = resolver_caminho_sqlite(db_path)
    sql_script = Path(schema_path).read_text(encoding="utf-8")
    with conectar_banco(caminho_db) as conn:
        conn.executescript(sql_script)
        conn.executescript(SQL_MIGRACAO_SANCOES_CGU)
        conn.executescript(SQL_MIGRACAO_CONTRATOS_PNCP)
        conn.commit()
    return caminho_db


def inicializar_banco(db_path: Path | str | None = None, schema_path: Path | str = SCHEMA_FILE) -> Path:
    """Alias retrocompatível para inicializar_schema garantindo tabelas, índices e modo WAL."""
    return inicializar_schema(db_path=db_path, schema_path=schema_path)


def _normalizar_cnpj_filtro_pj(cnpj: str | None) -> str:
    """Extrai estritamente 14 dígitos de um CNPJ de Pessoa Jurídica (rejeita CPFs de 11 dígitos)."""
    bruto = str(cnpj or "").strip()
    if not bruto or "*" in bruto:
        return ""
    digitos = re.sub(r"\D", "", bruto)
    if len(digitos) != 14 or len(set(digitos)) == 1:
        return ""
    return digitos


def carregar_sancoes_cgu(
    conn_ou_path: sqlite3.Connection | Path | str | None = None,
    *,
    cnpj: str | None = None,
    cadastro: str | None = None,
    apenas_vigentes: bool = False,
) -> list[dict[str, Any]]:
    """Consulta registros higienizados da tabela sancoes_cgu (somente PJ) com filtros opcionais."""
    clausulas: list[str] = ["1=1"]
    parametros: list[Any] = []

    if cnpj is not None and str(cnpj).strip():
        cnpj_valido = _normalizar_cnpj_filtro_pj(cnpj)
        if not cnpj_valido:
            return []
        clausulas.append("cnpj = ?")
        parametros.append(cnpj_valido)

    if cadastro is not None and str(cadastro).strip():
        clausulas.append("UPPER(cadastro) = ?")
        parametros.append(str(cadastro).strip().upper())

    if apenas_vigentes:
        clausulas.append("vigente = 1")

    sql = f"""
        SELECT
            id, cnpj, cadastro, nome_sancionado, tipo_sancao, orgao_sancionador,
            data_inicio_sancao, data_fim_sancao, vigente, fonte_url, atualizado_em
        FROM sancoes_cgu
        WHERE {' AND '.join(clausulas)}
        ORDER BY vigente DESC, cadastro ASC, data_inicio_sancao DESC, id ASC
    """

    with _usar_conexao(conn_ou_path) as conn:
        conn.executescript(SQL_MIGRACAO_SANCOES_CGU)
        linhas = conn.execute(sql, parametros).fetchall()

    registros: list[dict[str, Any]] = []
    for row in linhas:
        cnpj_limpo = _normalizar_cnpj_filtro_pj(row["cnpj"])
        if not cnpj_limpo:
            continue
        registros.append(
            {
                "id": int(row["id"]),
                "cnpj": cnpj_limpo,
                "cadastro": str(row["cadastro"] or "").strip().upper(),
                "nome_sancionado": str(row["nome_sancionado"] or "").strip(),
                "tipo_sancao": str(row["tipo_sancao"] or "").strip(),
                "orgao_sancionador": str(row["orgao_sancionador"] or "").strip(),
                "data_inicio_sancao": str(row["data_inicio_sancao"] or "").strip(),
                "data_fim_sancao": str(row["data_fim_sancao"] or "").strip(),
                "vigente": bool(row["vigente"]),
                "fonte_url": str(row["fonte_url"] or "").strip(),
                "atualizado_em": str(row["atualizado_em"] or "").strip(),
            }
        )
    return registros


def obter_mapa_sancoes_cgu(
    conn_ou_path: sqlite3.Connection | Path | str | None = None,
    *,
    apenas_vigentes: bool = True,
) -> dict[str, dict[str, Any]]:
    """Agrupa registros de sancoes_cgu por CNPJ (14 dígitos) com resumo pronto para UI e API."""
    registros = carregar_sancoes_cgu(conn_ou_path, apenas_vigentes=apenas_vigentes)
    mapa: dict[str, dict[str, Any]] = {}

    for reg in registros:
        cnpj = reg["cnpj"]
        entrada = mapa.setdefault(
            cnpj,
            {
                "cnpj": cnpj,
                "possui_sancao": True,
                "total_registros": 0,
                "cadastros": [],
                "rotulo_badge": "",
                "tipos_sancao": [],
                "orgaos_sancionadores": [],
                "fonte_url": reg["fonte_url"],
                "atualizado_em": reg["atualizado_em"],
                "registros": [],
            },
        )
        entrada["total_registros"] += 1
        entrada["registros"].append(reg)
        if reg["cadastro"] and reg["cadastro"] not in entrada["cadastros"]:
            entrada["cadastros"].append(reg["cadastro"])
        if reg["tipo_sancao"] and reg["tipo_sancao"] not in entrada["tipos_sancao"]:
            entrada["tipos_sancao"].append(reg["tipo_sancao"])
        if reg["orgao_sancionador"] and reg["orgao_sancionador"] not in entrada["orgaos_sancionadores"]:
            entrada["orgaos_sancionadores"].append(reg["orgao_sancionador"])
        if not entrada["fonte_url"] and reg["fonte_url"]:
            entrada["fonte_url"] = reg["fonte_url"]
        if reg["atualizado_em"] > entrada["atualizado_em"]:
            entrada["atualizado_em"] = reg["atualizado_em"]

    for entrada in mapa.values():
        entrada["cadastros"].sort()
        entrada["rotulo_badge"] = ", ".join(entrada["cadastros"])

    return mapa


def obter_metadata_coleta(
    conn_ou_path: sqlite3.Connection | Path | str | None = None,
    dataset: str = "sancoes_cgu",
) -> dict[str, Any] | None:
    """Retorna os metadados de procedência e última atualização de um dataset em metadata_coleta."""
    with _usar_conexao(conn_ou_path) as conn:
        conn.executescript(SQL_MIGRACAO_SANCOES_CGU)
        row = conn.execute(
            """
            SELECT dataset, origem, recurso_nome, competencia, fonte_url, total_registros, atualizado_em
            FROM metadata_coleta
            WHERE dataset = ?
            """,
            (str(dataset).strip(),),
        ).fetchone()

    if not row:
        return None
    return {
        "dataset": str(row["dataset"]),
        "origem": str(row["origem"]),
        "recurso_nome": str(row["recurso_nome"] or ""),
        "competencia": str(row["competencia"] or ""),
        "fonte_url": str(row["fonte_url"] or ""),
        "total_registros": int(row["total_registros"] or 0),
        "atualizado_em": str(row["atualizado_em"] or ""),
    }


def carregar_contratos_pncp(
    conn_ou_path: sqlite3.Connection | Path | str | None = None,
    *,
    cnpj: str | None = None,
    codigo_ibge: str | None = None,
    ano: int | None = None,
) -> list[dict[str, Any]]:
    """Consulta contratos públicos do PNCP higienizados (somente PJ) com filtros opcionais por CNPJ, IBGE e ano."""
    clausulas: list[str] = ["1=1"]
    parametros: list[Any] = []

    if cnpj is not None and str(cnpj).strip():
        cnpj_valido = _normalizar_cnpj_filtro_pj(cnpj)
        if not cnpj_valido:
            return []
        clausulas.append("fornecedor_cnpj = ?")
        parametros.append(cnpj_valido)

    if codigo_ibge is not None and str(codigo_ibge).strip():
        clausulas.append("codigo_ibge = ?")
        parametros.append(str(codigo_ibge).strip())

    if ano is not None:
        clausulas.append("ano = ?")
        parametros.append(int(ano))

    sql = f"""
        SELECT
            numero_controle_pncp, numero_contrato, ano, orgao_contratante, cnpj_orgao,
            esfera, uf, municipio, codigo_ibge, fornecedor_nome, fornecedor_cnpj,
            objeto_contrato, valor_contrato, data_assinatura, data_vigencia_inicio,
            data_vigencia_fim, fonte_url, atualizado_em
        FROM contratos_pncp
        WHERE {' AND '.join(clausulas)}
        ORDER BY valor_contrato DESC, ano DESC, numero_controle_pncp ASC
    """

    with _usar_conexao(conn_ou_path) as conn:
        conn.executescript(SQL_MIGRACAO_CONTRATOS_PNCP)
        linhas = conn.execute(sql, parametros).fetchall()

    registros: list[dict[str, Any]] = []
    for row in linhas:
        cnpj_limpo = _normalizar_cnpj_filtro_pj(row["fornecedor_cnpj"])
        if not cnpj_limpo:
            continue
        registros.append(
            {
                "numero_controle_pncp": str(row["numero_controle_pncp"]),
                "numero_contrato": str(row["numero_contrato"] or ""),
                "ano": int(row["ano"] or 0),
                "orgao_contratante": str(row["orgao_contratante"] or ""),
                "cnpj_orgao": str(row["cnpj_orgao"] or ""),
                "esfera": str(row["esfera"] or ""),
                "uf": str(row["uf"] or ""),
                "municipio": str(row["municipio"] or ""),
                "codigo_ibge": str(row["codigo_ibge"] or ""),
                "fornecedor_nome": str(row["fornecedor_nome"] or ""),
                "fornecedor_cnpj": cnpj_limpo,
                "objeto_contrato": str(row["objeto_contrato"] or ""),
                "valor_contrato": round(float(row["valor_contrato"] or 0.0), 2),
                "data_assinatura": str(row["data_assinatura"] or ""),
                "data_vigencia_inicio": str(row["data_vigencia_inicio"] or ""),
                "data_vigencia_fim": str(row["data_vigencia_fim"] or ""),
                "fonte_url": str(row["fonte_url"] or ""),
                "atualizado_em": str(row["atualizado_em"] or ""),
            }
        )
    return registros
