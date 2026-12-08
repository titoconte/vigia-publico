"""Testes unitários e de integração 100% offline para US-024 — Sanções CGU (CEIS/CNEP/CEPIM) e SQLite WAL."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import sqlite3
from typing import Any

from fastapi.testclient import TestClient
import httpx
import pandas as pd
import pytest

from anomalies import executar_motor_anomalias, regra_sancao_cgu_ativa
from cgu_sancoes_loader import (
    CGU_SWAGGER_URL,
    DATASET_SANCOES_CGU,
    carregar_sancoes_cgu_no_banco,
    consultar_sancoes_cgu_por_cnpj,
    extrair_cnpj_pj_valido,
    normalizar_data_cgu,
    normalizar_registro_sancao_cgu,
    verificar_sancao_vigente,
)
from collect_tce import executar_coleta_completa
from database import (
    carregar_sancoes_cgu,
    conectar_banco,
    garantir_tabela_sancoes_cgu,
    inicializar_schema,
    obter_mapa_sancoes_cgu,
    obter_metadata_coleta,
)
from enrich_cnpj import CADASTRO_REFERENCIA_CNPJ, enriquecer_lote_cnpjs
from etl import executar_etl
from main import criar_app

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_sqlite_wal_mode_e_conexao_memoria(tmp_path: Path) -> None:
    """Verifica ativação de PRAGMA journal_mode=WAL e busy_timeout em banco em arquivo e segurança em :memory:."""
    db_path = tmp_path / "wal_check.db"
    inicializar_schema(db_path=db_path)

    with conectar_banco(db_path) as conn:
        modo = str(conn.execute("PRAGMA journal_mode;").fetchone()[0]).lower()
        busy = int(conn.execute("PRAGMA busy_timeout;").fetchone()[0])
        assert modo == "wal"
        assert busy >= 5000

    # Conexão em memória não deve falhar mesmo sem suporte a WAL em disco
    with conectar_banco(":memory:") as conn_mem:
        garantir_tabela_sancoes_cgu(conn_mem)
        tabelas = {r[0] for r in conn_mem.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert "sancoes_cgu" in tabelas
        assert "metadata_coleta" in tabelas


def test_migracao_retrocompativel_tabela_sancoes_cgu_e_indices(tmp_path: Path) -> None:
    """Garante que bancos legados sem sancoes_cgu recebem a tabela e índices automaticamente sem perder dados."""
    db_legado = tmp_path / "legado.db"
    with sqlite3.connect(db_legado) as raw_conn:
        raw_conn.execute("CREATE TABLE tabela_antiga (id INTEGER PRIMARY KEY, nome TEXT)")
        raw_conn.execute("INSERT INTO tabela_antiga (nome) VALUES ('preservado')")
        raw_conn.commit()

    garantir_tabela_sancoes_cgu(db_legado)

    with conectar_banco(db_legado) as conn:
        tabelas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        indices = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()}
        valor_legado = conn.execute("SELECT nome FROM tabela_antiga").fetchone()[0]

    assert "sancoes_cgu" in tabelas
    assert "metadata_coleta" in tabelas
    assert "idx_sancoes_cgu_cnpj" in indices
    assert "idx_sancoes_cgu_cadastro" in indices
    assert valor_legado == "preservado"


def test_rejeicao_estrita_de_cpf_e_validacao_pj() -> None:
    """Garante conformidade LGPD: somente CNPJs de 14 dígitos (PJ) são aceitos; CPFs de 11 dígitos são rejeitados."""
    assert extrair_cnpj_pj_valido("83.456.123/0001-10") == "83456123000110"
    assert extrair_cnpj_pj_valido("00126152000135") == "00126152000135"

    # CPFs (11 dígitos crus, formatados ou mascarados) e sequências inválidas devem ser descartados
    assert extrair_cnpj_pj_valido("12345678901") == ""
    assert extrair_cnpj_pj_valido("123.456.789-01") == ""
    assert extrair_cnpj_pj_valido("***.456.789-**") == ""
    assert extrair_cnpj_pj_valido("00000000000000") == ""
    assert extrair_cnpj_pj_valido("") == ""
    assert extrair_cnpj_pj_valido(None) == ""


def test_normalizacao_payloads_ceis_cnep_cepim_e_vigencia() -> None:
    """Valida normalização dos formatos oficiais CEIS, CNEP e CEPIM, cálculo de vigência e descarte de PF."""
    ref = date(2026, 12, 8)
    assert normalizar_data_cgu("15/03/2025") == "2025-03-15"
    assert normalizar_data_cgu("2027-06-30T00:00:00") == "2027-06-30"
    assert normalizar_data_cgu("Sem informação") == ""

    assert verificar_sancao_vigente("31/12/2027", data_referencia=ref) is True
    assert verificar_sancao_vigente("01/01/2024", data_referencia=ref) is False
    assert verificar_sancao_vigente("", data_referencia=ref) is True

    # Payload oficial CEIS (vigente)
    ceis_raw = {
        "dataInicioSancao": "01/01/2025",
        "dataFimSancao": "31/12/2027",
        "orgaoSancionador": {"nome": "Ministério da Saúde"},
        "sancionado": {"nome": "EMPRESA EXEMPLO LTDA", "codigoFormatado": "83.456.123/0001-10"},
        "pessoa": {"cnpjFormatado": "83.456.123/0001-10", "tipo": "Pessoa Jurídica"},
        "tipoSancao": {"descricaoResumida": "Impedimento de Licitar e Contratar"},
    }
    norm_ceis = normalizar_registro_sancao_cgu(ceis_raw, "CEIS", data_referencia=ref)
    assert norm_ceis is not None
    assert norm_ceis["cnpj"] == "83456123000110"
    assert norm_ceis["cadastro"] == "CEIS"
    assert norm_ceis["vigente"] == 1
    assert norm_ceis["data_inicio_sancao"] == "2025-01-01"
    assert norm_ceis["data_fim_sancao"] == "2027-12-31"
    assert norm_ceis["orgao_sancionador"] == "Ministério da Saúde"
    assert norm_ceis["fonte_url"].startswith("https://portaldatransparencia.gov.br/")

    # Payload oficial CNEP (expirada)
    cnep_raw = {
        "dataInicioSancao": "10/02/2020",
        "dataFimSancao": "10/02/2023",
        "orgaoSancionador": {"nome": "Controladoria-Geral da União"},
        "sancionado": {"nome": "EMPRESA EXEMPLO LTDA", "codigoFormatado": "83.456.123/0001-10"},
        "tipoSancao": {"descricaoPortal": "Multa administrativa (Lei 12.846/2013)"},
    }
    norm_cnep = normalizar_registro_sancao_cgu(cnep_raw, "CNEP", data_referencia=ref)
    assert norm_cnep is not None
    assert norm_cnep["cadastro"] == "CNEP"
    assert norm_cnep["vigente"] == 0

    # Payload oficial CEPIM (sem data fim -> vigente)
    cepim_raw = {
        "dataReferencia": "01/11/2026",
        "motivo": "Pendência em prestação de contas de convênio federal",
        "orgaoSuperior": {"nome": "Ministério da Gestão"},
        "pessoaJuridica": {
            "cnpjFormatado": "00.126.152/0001-35",
            "razaoSocialReceita": "ENTIDADE EXEMPLO SC",
        },
    }
    norm_cepim = normalizar_registro_sancao_cgu(cepim_raw, "CEPIM", data_referencia=ref)
    assert norm_cepim is not None
    assert norm_cepim["cnpj"] == "00126152000135"
    assert norm_cepim["cadastro"] == "CEPIM"
    assert norm_cepim["vigente"] == 1
    assert norm_cepim["orgao_sancionador"] == "Ministério da Gestão"

    # Payload de Pessoa Física (CPF) deve ser descartado imediatamente
    pf_raw = {
        "sancionado": {"nome": "PESSOA FISICA TESTE", "codigoFormatado": "123.456.789-01"},
        "pessoa": {"tipo": "Pessoa Física", "cpfFormatado": "123.456.789-01"},
        "tipoSancao": {"descricaoResumida": "Impedimento"},
    }
    assert normalizar_registro_sancao_cgu(pf_raw, "CEIS", cnpj_consulta="83456123000110") is None


def test_fallback_offline_e_sem_chave_nao_disparam_rede(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Valida fallback offline determinístico e fallback sem CGU_API_KEY preservando registros e metadados."""
    db_path = tmp_path / "fallback_cgu.db"
    inicializar_schema(db_path=db_path)

    chamadas_rede: list[str] = []

    def _falhar_se_chamar_rede(request: httpx.Request) -> httpx.Response:
        chamadas_rede.append(str(request.url))
        raise AssertionError("Nenhuma chamada de rede deve ocorrer em modo offline ou sem CGU_API_KEY.")

    transport = httpx.MockTransport(_falhar_se_chamar_rede)

    # 1. Modo offline (padrão sob PYTEST_CURRENT_TEST)
    monkeypatch.delenv("VIGIA_USAR_REDE", raising=False)
    monkeypatch.setenv("CGU_API_KEY", "chave_nao_deve_ser_usada_offline")
    with httpx.Client(transport=transport) as mock_client:
        res_off = carregar_sancoes_cgu_no_banco(
            db_path=db_path,
            cnpjs_alvo=["83456123000110"],
            client=mock_client,
        )

    assert res_off["status"] == "offline"
    assert res_off["origem"] == "offline_teste"
    assert res_off["total_cnpjs_consultados"] == 0
    assert chamadas_rede == []
    meta_off = obter_metadata_coleta(db_path, dataset=DATASET_SANCOES_CGU)
    assert meta_off is not None
    assert meta_off["origem"] == "offline_teste"
    assert meta_off["fonte_url"] == CGU_SWAGGER_URL

    # 2. Rede habilitada explicitamente, mas sem CGU_API_KEY
    monkeypatch.delenv("CGU_API_KEY", raising=False)
    with httpx.Client(transport=transport) as mock_client:
        res_sem_chave = carregar_sancoes_cgu_no_banco(
            db_path=db_path,
            cnpjs_alvo=["83456123000110"],
            usar_rede=True,
            api_key="",
            client=mock_client,
        )

    assert res_sem_chave["status"] == "sem_chave"
    assert res_sem_chave["origem"] == "offline_sem_chave"
    assert chamadas_rede == []
    meta_sc = obter_metadata_coleta(db_path, dataset=DATASET_SANCOES_CGU)
    assert meta_sc is not None
    assert meta_sc["origem"] == "offline_sem_chave"


def test_coleta_mockada_ceis_cnep_cepim_persiste_somente_pj_e_mapa(tmp_path: Path) -> None:
    """Simula consulta oficial CGU com MockTransport, valida header chave-api-dados, descarte de CPF e mapa PJ."""
    db_path = tmp_path / "cgu_mock_online.db"
    inicializar_schema(db_path=db_path)

    requisicoes: list[tuple[str, str, str]] = []

    def _mock_cgu(request: httpx.Request) -> httpx.Response:
        requisicoes.append(
            (
                request.url.path,
                request.url.params.get("codigoSancionado", ""),
                request.headers.get("chave-api-dados", ""),
            )
        )
        cnpj_req = request.url.params.get("codigoSancionado", "")
        if request.url.path.endswith("/ceis") and cnpj_req == "83456123000110":
            return httpx.Response(
                200,
                json=[
                    {
                        "dataInicioSancao": "01/02/2026",
                        "dataFimSancao": "01/02/2028",
                        "orgaoSancionador": {"nome": "Secretaria Federal de Controle"},
                        "sancionado": {
                            "nome": "MEDSUL EQUIPAMENTOS HOSPITALARES S.A.",
                            "codigoFormatado": "83.456.123/0001-10",
                        },
                        "tipoSancao": {"descricaoResumida": "Suspensão temporária de licitar"},
                    },
                    # Registro espúrio de CPF retornado pela API deve ser descartado
                    {
                        "sancionado": {"nome": "PESSOA FISICA", "codigoFormatado": "123.456.789-01"},
                        "pessoa": {"tipo": "Pessoa Física"},
                        "tipoSancao": {"descricaoResumida": "Impedimento"},
                    },
                ],
            )
        if request.url.path.endswith("/cepim") and cnpj_req == "83456123000110":
            return httpx.Response(
                200,
                json=[
                    {
                        "dataReferencia": "15/05/2026",
                        "motivo": "Impedimento de novos convênios federais",
                        "orgaoSuperior": {"nome": "Ministério da Saúde"},
                        "pessoaJuridica": {
                            "cnpjFormatado": "83.456.123/0001-10",
                            "razaoSocialReceita": "MEDSUL EQUIPAMENTOS HOSPITALARES S.A.",
                        },
                    }
                ],
            )
        return httpx.Response(200, json=[])

    transport = httpx.MockTransport(_mock_cgu)
    with httpx.Client(transport=transport) as mock_client:
        # Consulta direta com CPF de 11 dígitos não deve gerar nenhuma requisição
        assert consultar_sancoes_cgu_por_cnpj("12345678901", "chave-teste-ficticia", client=mock_client) == []
        assert requisicoes == []

        res = carregar_sancoes_cgu_no_banco(
            db_path=db_path,
            cnpjs_alvo=["83.456.123/0001-10", "123.456.789-01"],  # CPF incluído propositalmente na entrada
            usar_rede=True,
            api_key="chave-teste-ficticia",
            client=mock_client,
            intervalo_seg=0.0,
            data_referencia=date(2026, 12, 8),
        )

    assert res["status"] == "ok"
    assert res["origem"] == "oficial_cgu"
    assert res["total_cnpjs_consultados"] == 1  # CPF filtrado antes da consulta
    assert res["total_sancoes"] == 2
    assert res["total_vigentes"] == 2
    assert len(requisicoes) == 3  # /ceis, /cnep, /cepim para o único CNPJ válido
    assert all(hdr == "chave-teste-ficticia" for _, _, hdr in requisicoes)
    assert all(len(doc) == 14 for _, doc, _ in requisicoes)

    mapa = obter_mapa_sancoes_cgu(db_path, apenas_vigentes=True)
    assert "83456123000110" in mapa
    assert mapa["83456123000110"]["cadastros"] == ["CEIS", "CEPIM"]
    assert mapa["83456123000110"]["rotulo_badge"] == "CEIS, CEPIM"
    assert mapa["83456123000110"]["total_registros"] == 2

    # Filtro de consulta com CPF deve retornar lista vazia
    assert carregar_sancoes_cgu(db_path, cnpj="12345678901") == []
    assert len(carregar_sancoes_cgu(db_path, cadastro="CEPIM")) == 1


def test_regra_sancao_cgu_ativa_e_api_sancoes_cgu(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Valida geração do alerta neutro sancao_cgu_ativa (com hash SHA-256) e endpoint GET /api/sancoes-cgu."""
    raw_dir = tmp_path / "raw"
    enriched_dir = tmp_path / "enriched"
    clean_dir = tmp_path / "clean"
    db_path = tmp_path / "vigia_cgu_e2e.db"

    monkeypatch.setenv("VIGIA_DB_PATH", str(db_path))
    executar_coleta_completa(raw_dir=raw_dir, data_ref="20261110")
    enriquecer_lote_cnpjs(list(CADASTRO_REFERENCIA_CNPJ.keys()), output_dir=enriched_dir, usar_rede=False)
    executar_etl(raw_dir=raw_dir, enriched_dir=enriched_dir, clean_dir=clean_dir, db_path=db_path)

    # Seleciona um CNPJ real existente em emendas_clean para inserir sanção ativa e uma expirada
    with conectar_banco(db_path) as conn:
        cnpj_emenda = str(
            conn.execute("SELECT fornecedor_cnpj FROM emendas_clean LIMIT 1").fetchone()[0]
        )
        conn.execute(
            """
            INSERT INTO sancoes_cgu (
                cnpj, cadastro, nome_sancionado, tipo_sancao, orgao_sancionador,
                data_inicio_sancao, data_fim_sancao, vigente, fonte_url, atualizado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cnpj_emenda,
                "CEIS",
                "FORNECEDOR MONITORADO SC",
                "Impedimento de Licitar e Contratar",
                "Ministério da Saúde",
                "2026-01-01",
                "2027-12-31",
                1,
                f"https://portaldatransparencia.gov.br/sancoes/consulta?cpfCnpj={cnpj_emenda}&cadastro=CEIS",
                "2026-12-08T12:00:00Z",
            ),
        )
        conn.execute(
            """
            INSERT INTO sancoes_cgu (
                cnpj, cadastro, nome_sancionado, tipo_sancao, orgao_sancionador,
                data_inicio_sancao, data_fim_sancao, vigente, fonte_url, atualizado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "99888777000166",
                "CNEP",
                "EMPRESA EXPIRADA LTDA",
                "Multa administrativa encerrada",
                "CGU",
                "2020-01-01",
                "2022-01-01",
                0,
                "https://portaldatransparencia.gov.br/sancoes/consulta?cpfCnpj=99888777000166&cadastro=CNEP",
                "2026-12-08T12:00:00Z",
            ),
        )
        conn.commit()

    # Executa motor de anomalias e verifica o alerta sancao_cgu_ativa
    alertas = executar_motor_anomalias(db_path=db_path)
    alertas_cgu = [a for a in alertas if a["regra"] == "sancao_cgu_ativa"]
    assert len(alertas_cgu) == 1

    alerta = alertas_cgu[0]
    assert alerta["fornecedor_cnpj"] == cnpj_emenda
    assert alerta["fonte_url"].startswith("https://portaldatransparencia.gov.br/")
    assert len(alerta["hash_auditoria"]) == 64
    assert 90.0 <= alerta["pontuacao"] <= 100.0

    just_lower = alerta["justificativa"].lower()
    assert "cadastro oficial federal" in just_lower
    assert "recomenda-se verificar vigência" in just_lower
    for termo_proibido in ("corrupção", "fraude comprovada", "crime", "desvio ilegal", "culpado", "apuração jornalística"):
        assert termo_proibido not in just_lower

    ctx = json.loads(alerta["dados_contexto"])
    assert ctx["cadastros"] == ["CEIS"]
    assert "Impedimento de Licitar e Contratar" in ctx["tipo_sancao"]
    assert "Ministério da Saúde" in ctx["orgao_sancionador"]
    assert len(ctx["vigencia"]) == 1 and ctx["vigencia"][0]["vigente"] is True

    # Testa também cruzamento via contratos_estaduais sem emendas correspondentes
    df_contratos_mock = pd.DataFrame(
        [
            {
                "id_contrato": "CT-TESTE-1",
                "fornecedor_cnpj": "11222333000181",
                "fornecedor_nome": "CONTRATADA SIGEF EXEMPLO",
                "municipio": "Florianópolis",
                "codigo_ibge": "4205407",
                "valor_contrato": 750000.0,
            }
        ]
    )
    alertas_ct = regra_sancao_cgu_ativa(
        pd.DataFrame(),
        sancoes_ativas=[
            {
                "cnpj": "11222333000181",
                "cadastro": "CEPIM",
                "nome_sancionado": "CONTRATADA SIGEF EXEMPLO",
                "tipo_sancao": "Impedimento de convênio",
                "orgao_sancionador": "CGU",
                "data_inicio_sancao": "2026-01-01",
                "data_fim_sancao": "",
                "vigente": True,
                "fonte_url": "https://portaldatransparencia.gov.br/sancoes/consulta?cpfCnpj=11222333000181&cadastro=CEPIM",
            }
        ],
        df_contratos=df_contratos_mock,
    )
    assert len(alertas_ct) == 1
    assert alertas_ct[0]["regra"] == "sancao_cgu_ativa"
    assert json.loads(alertas_ct[0]["dados_contexto"])["origem_cruzamento"] == "contratos_estaduais"

    # Testa endpoint FastAPI GET /api/sancoes-cgu com e sem filtros
    app = criar_app(db_path=db_path)
    client = TestClient(app)

    resp_all = client.get("/api/sancoes-cgu")
    assert resp_all.status_code == 200
    body_all = resp_all.json()
    assert body_all["total"] == 2
    assert "metadata" in body_all and body_all["metadata"]["dataset"] == DATASET_SANCOES_CGU
    assert len(body_all["sancoes"]) == 2
    assert "verificação documental" in body_all["aviso_etico"].lower()

    resp_filtro = client.get("/api/sancoes-cgu", params={"cnpj": cnpj_emenda, "cadastro": "ceis", "apenas_vigentes": True})
    assert resp_filtro.status_code == 200
    body_f = resp_filtro.json()
    assert body_f["total"] == 1
    assert body_f["sancoes"][0]["cnpj"] == cnpj_emenda
    assert body_f["sancoes"][0]["cadastro"] == "CEIS"
    assert body_f["sancoes"][0]["vigente"] is True

    # Consulta com CPF de 11 dígitos deve retornar 0 resultados
    resp_cpf = client.get("/api/sancoes-cgu", params={"cnpj": "12345678901"})
    assert resp_cpf.status_code == 200
    assert resp_cpf.json()["total"] == 0


def test_placeholders_cgu_api_key_sem_segredo_real() -> None:
    """Garante que .env.example e .streamlit/secrets.toml.example documentam CGU_API_KEY sem valor real."""
    env_example = (ROOT_DIR / ".env.example").read_text(encoding="utf-8")
    secrets_example = (ROOT_DIR / ".streamlit" / "secrets.toml.example").read_text(encoding="utf-8")

    assert "CGU_API_KEY=" in env_example
    for linha in env_example.splitlines():
        if linha.strip().startswith("CGU_API_KEY="):
            assert linha.strip() == "CGU_API_KEY="

    assert 'CGU_API_KEY = ""' in secrets_example
