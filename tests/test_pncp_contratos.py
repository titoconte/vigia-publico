"""Testes unitários e de integração 100% offline para US-025 — Contratos Municipais/Estaduais via PNCP."""

from __future__ import annotations

from datetime import date
from pathlib import Path
import sqlite3

from fastapi.testclient import TestClient
import httpx
import pytest

from collect_tce import executar_coleta_completa
from contract_auditor import auditar_contratos_emendas
from database import (
    carregar_contratos_pncp,
    conectar_banco,
    garantir_tabela_contratos_pncp,
    inicializar_schema,
    obter_metadata_coleta,
)
from enrich_cnpj import CADASTRO_REFERENCIA_CNPJ, enriquecer_lote_cnpjs
from etl import executar_etl
from main import criar_app
from pncp_contratos_loader import (
    DATASET_CONTRATOS_PNCP,
    PNCP_SWAGGER_URL,
    carregar_contratos_pncp_no_banco,
    consultar_contratos_pncp_por_cnpj,
    extrair_cnpj_pncp_valido,
    gerar_janelas_datas_pncp,
    normalizar_contrato_pncp,
)


def test_migracao_retrocompativel_tabela_contratos_pncp_e_indices(tmp_path: Path) -> None:
    """Garante criação retrocompatível da tabela contratos_pncp e índices sem perder tabelas legadas."""
    db_legado = tmp_path / "legado_pncp.db"
    with sqlite3.connect(db_legado) as raw_conn:
        raw_conn.execute("CREATE TABLE legado (id INTEGER PRIMARY KEY, descricao TEXT)")
        raw_conn.execute("INSERT INTO legado (descricao) VALUES ('ok')")
        raw_conn.commit()

    garantir_tabela_contratos_pncp(db_legado)

    with conectar_banco(db_legado) as conn:
        tabelas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        indices = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()}
        valor = conn.execute("SELECT descricao FROM legado").fetchone()[0]

    assert "contratos_pncp" in tabelas
    assert "metadata_coleta" in tabelas
    assert "idx_contratos_pncp_cnpj" in indices
    assert "idx_contratos_pncp_ibge" in indices
    assert "idx_contratos_pncp_ano" in indices
    assert valor == "ok"


def test_janelas_yyyymmdd_rejeicao_cpf_e_normalizacao_pncp() -> None:
    """Valida janelas 'yyyyMMdd', descarte estrito de CPFs (LGPD) e normalização de payload oficial do PNCP."""
    janelas = gerar_janelas_datas_pncp(date(2026, 1, 1), date(2026, 4, 15), bloco_dias=90)
    assert janelas == [("20260101", "20260331"), ("20260401", "20260415")]

    assert extrair_cnpj_pncp_valido("83.456.123/0001-10") == "83456123000110"
    assert extrair_cnpj_pncp_valido("123.456.789-01") == ""
    assert extrair_cnpj_pncp_valido("12345678901") == ""
    assert extrair_cnpj_pncp_valido("***.456.789-**") == ""

    payload_pj = {
        "numeroControlePNCP": "82892282000143-2-000042/2026",
        "numeroContratoEmpenho": "CT-MUN-042/2026",
        "anoContrato": 2026,
        "sequencialContrato": 42,
        "tipoPessoa": "PJ",
        "niFornecedor": "83.456.123/0001-10",
        "nomeRazaoSocialFornecedor": "MEDSUL EQUIPAMENTOS HOSPITALARES S.A.",
        "objetoContrato": "Aquisição de equipamentos hospitalares e insumos para UBS municipal",
        "valorGlobal": 450000.5,
        "dataAssinatura": "2026-06-10",
        "dataVigenciaInicio": "2026-06-15",
        "dataVigenciaFim": "2027-06-15",
        "orgaoEntidade": {
            "cnpj": "82892282000143",
            "razaoSocial": "MUNICIPIO DE FLORIANOPOLIS",
            "esferaId": "M",
        },
        "unidadeOrgao": {
            "ufSigla": "SC",
            "municipioNome": "Florianópolis",
            "codigoIbge": "4205407",
        },
    }
    norm = normalizar_contrato_pncp(payload_pj)
    assert norm is not None
    assert norm["numero_controle_pncp"] == "82892282000143-2-000042/2026"
    assert norm["fornecedor_cnpj"] == "83456123000110"
    assert norm["esfera"] == "Municipal"
    assert norm["uf"] == "SC"
    assert norm["codigo_ibge"] == "4205407"
    assert norm["valor_contrato"] == 450000.5
    assert norm["fonte_url"] == "https://pncp.gov.br/app/contratos/82892282000143/2026/42"

    # Payload de Pessoa Física (CPF) deve ser descartado imediatamente
    payload_pf = {
        "numeroControlePNCP": "82892282000143-2-000099/2026",
        "tipoPessoa": "PF",
        "niFornecedor": "12345678901",
        "nomeRazaoSocialFornecedor": "PESSOA FISICA EXEMPLO",
        "objetoContrato": "Locação de imóvel",
        "valorGlobal": 10000.0,
    }
    assert normalizar_contrato_pncp(payload_pf) is None


def test_pncp_fallback_offline_nao_dispara_rede(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Garante fallback determinístico offline sob PYTEST_CURRENT_TEST / VIGIA_USAR_REDE=0 sem chamadas HTTP."""
    db_path = tmp_path / "pncp_offline.db"
    inicializar_schema(db_path=db_path)

    def _falhar_rede(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"Chamada HTTP indevida em modo offline: {request.url}")

    monkeypatch.delenv("VIGIA_USAR_REDE", raising=False)
    with httpx.Client(transport=httpx.MockTransport(_falhar_rede)) as mock_client:
        res = carregar_contratos_pncp_no_banco(
            db_path=db_path,
            cnpjs_alvo=["83456123000110"],
            client=mock_client,
        )

    assert res["status"] == "offline"
    assert res["origem"] == "offline_teste"
    assert res["total_cnpjs_consultados"] == 0
    meta = obter_metadata_coleta(db_path, dataset=DATASET_CONTRATOS_PNCP)
    assert meta is not None
    assert meta["origem"] == "offline_teste"
    assert meta["fonte_url"] == PNCP_SWAGGER_URL


def test_pncp_coleta_mockada_200_204_429_e_rejeicao_cpf(tmp_path: Path) -> None:
    """Testa coleta mockada PNCP cobrindo 200 OK, 204 No Content, retry em 429 e filtragem estrita PJ."""
    db_path = tmp_path / "pncp_mock.db"
    inicializar_schema(db_path=db_path)

    chamadas: list[dict[str, str]] = []
    tentativas_429 = {"count": 0}

    def _mock_pncp(request: httpx.Request) -> httpx.Response:
        params = dict(request.url.params)
        chamadas.append(params)
        cnpj = params.get("niFornecedor", "")

        # Simula 429 na primeira chamada para testar retry gentil
        if cnpj == "83456123000110" and tentativas_429["count"] == 0:
            tentativas_429["count"] += 1
            return httpx.Response(429, json={"message": "Too Many Requests"})

        if cnpj == "83456123000110":
            return httpx.Response(
                200,
                json={
                    "totalPaginas": 1,
                    "data": [
                        {
                            "numeroControlePNCP": "82892282000143-2-000101/2026",
                            "numeroContratoEmpenho": "CT-PMF-101/2026",
                            "anoContrato": 2026,
                            "sequencialContrato": 101,
                            "tipoPessoa": "PJ",
                            "niFornecedor": "83456123000110",
                            "nomeRazaoSocialFornecedor": "MEDSUL EQUIPAMENTOS HOSPITALARES S.A.",
                            "objetoContrato": "Fornecimento de medicamentos e insumos hospitalares",
                            "valorGlobal": 320000.0,
                            "dataAssinatura": "2026-08-01",
                            "dataVigenciaInicio": "2026-08-05",
                            "dataVigenciaFim": "2027-08-05",
                            "orgaoEntidade": {
                                "cnpj": "82892282000143",
                                "razaoSocial": "PREFEITURA MUNICIPAL DE FLORIANOPOLIS",
                                "esferaId": "M",
                            },
                            "unidadeOrgao": {
                                "ufSigla": "SC",
                                "municipioNome": "Florianópolis",
                                "codigoIbge": "4205407",
                            },
                        },
                        # Registro PF espúrio deve ser descartado antes de gravar no banco
                        {
                            "numeroControlePNCP": "82892282000143-2-000102/2026",
                            "tipoPessoa": "PF",
                            "niFornecedor": "12345678901",
                            "nomeRazaoSocialFornecedor": "CPF ESPURIO",
                            "objetoContrato": "Serviço avulso",
                            "valorGlobal": 5000.0,
                        },
                    ],
                },
            )
        # Outro CNPJ retorna 204 No Content (sem contratos)
        return httpx.Response(204)

    with httpx.Client(transport=httpx.MockTransport(_mock_pncp)) as mock_client:
        # CPF direto não gera nenhuma chamada
        assert consultar_contratos_pncp_por_cnpj("12345678901", "20260101", "20260331", client=mock_client) == []
        assert chamadas == []

        res = carregar_contratos_pncp_no_banco(
            db_path=db_path,
            cnpjs_alvo=["83.456.123/0001-10", "00.126.152/0001-35", "123.456.789-01"],
            usar_rede=True,
            client=mock_client,
            dias_janela=30,
            intervalo_seg=0.0,
            data_referencia=date(2026, 12, 8),
        )

    assert res["status"] == "ok"
    assert res["origem"] == "oficial_pncp"
    assert res["total_cnpjs_consultados"] == 2  # CPF filtrado
    assert res["total_contratos"] == 1
    assert all(len(c["dataInicial"]) == 8 and len(c["dataFinal"]) == 8 for c in chamadas)
    assert all(len(c["niFornecedor"]) == 14 for c in chamadas)

    salvos = carregar_contratos_pncp(db_path, cnpj="83456123000110")
    assert len(salvos) == 1
    assert salvos[0]["codigo_ibge"] == "4205407"
    assert carregar_contratos_pncp(db_path, cnpj="12345678901") == []


def test_auditoria_unificada_sigef_e_pncp_e_endpoint_api(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Valida unificação SIGEF + PNCP no contract_auditor e resposta do endpoint GET /api/contratos-pncp."""
    raw_dir = tmp_path / "raw"
    enriched_dir = tmp_path / "enriched"
    clean_dir = tmp_path / "clean"
    db_path = tmp_path / "vigia_pncp_e2e.db"

    monkeypatch.setenv("VIGIA_DB_PATH", str(db_path))
    executar_coleta_completa(raw_dir=raw_dir, data_ref="20261110")
    enriquecer_lote_cnpjs(list(CADASTRO_REFERENCIA_CNPJ.keys()), output_dir=enriched_dir, usar_rede=False)
    executar_etl(raw_dir=raw_dir, enriched_dir=enriched_dir, clean_dir=clean_dir, db_path=db_path)

    with conectar_banco(db_path) as conn:
        cnpj_emenda = str(conn.execute("SELECT fornecedor_cnpj FROM emendas_clean LIMIT 1").fetchone()[0])
        conn.execute(
            """
            INSERT INTO contratos_pncp (
                numero_controle_pncp, numero_contrato, ano, orgao_contratante, cnpj_orgao,
                esfera, uf, municipio, codigo_ibge, fornecedor_nome, fornecedor_cnpj,
                objeto_contrato, valor_contrato, data_assinatura, data_vigencia_inicio,
                data_vigencia_fim, fonte_url, atualizado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "82892282000143-2-000777/2026",
                "CT-PNCP-777/2026",
                2026,
                "PREFEITURA MUNICIPAL DE FLORIANOPOLIS",
                "82892282000143",
                "Municipal",
                "SC",
                "Florianópolis",
                "4205407",
                "FORNECEDOR PNCP SC LTDA",
                cnpj_emenda,
                "Aquisição de medicamentos hospitalares para unidade de saúde municipal",
                280000.0,
                "2026-09-10",
                "2026-09-15",
                "2027-09-15",
                "https://pncp.gov.br/app/contratos/82892282000143/2026/777",
                "2026-12-08T14:00:00Z",
            ),
        )
        conn.commit()

    relatorio = auditar_contratos_emendas(db_path=db_path)
    df_contratos = relatorio["contratos"]
    assert not df_contratos.empty
    assert "PNCP" in set(df_contratos["sistema_origem"])
    assert relatorio["contratos_pncp"] >= 1
    assert "metadata_pncp" in relatorio

    # Valida endpoint FastAPI GET /api/contratos-pncp
    app = criar_app(db_path=db_path)
    client = TestClient(app)

    resp = client.get("/api/contratos-pncp", params={"cnpj": cnpj_emenda, "codigo_ibge": "4205407", "ano": 2026})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["contratos"][0]["numero_contrato"] == "CT-PNCP-777/2026"
    assert body["metadata"]["dataset"] == DATASET_CONTRATOS_PNCP
    assert "verificação documental" in body["aviso_etico"].lower()

    resp_cpf = client.get("/api/contratos-pncp", params={"cnpj": "12345678901"})
    assert resp_cpf.status_code == 200
    assert resp_cpf.json()["total"] == 0
