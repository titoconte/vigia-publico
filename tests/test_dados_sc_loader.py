"""Testes unitários para o módulo de ingestão de Dados Abertos SC (dados_sc_loader.py)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from dados_sc_loader import (
    baixar_contratos_sc_ckan,
    baixar_servidores_ativos_sc_ckan,
    carregar_dados_abertos_sc,
    descobrir_recurso_contratos_ckan,
    descobrir_recurso_servidores_ckan,
    extrair_ano_contrato,
    extrair_municipio_unidade,
    garantir_cpf_mascarado,
    normalizar_nome_busca,
    obter_metadata_coleta_dados_sc,
    parse_valor_monetario_br,
)
from database import conectar_banco


def test_normalizar_nome_busca() -> None:
    """Verifica se nomes próprios são normalizados para permitir busca e matching sem ruído."""
    assert normalizar_nome_busca("José da Silva Júnior") == "JOSE DA SILVA JUNIOR"
    assert normalizar_nome_busca("Ângela Maria D'Ávila") == "ANGELA MARIA D AVILA"
    assert normalizar_nome_busca("  MARCOS   AURELIO   ") == "MARCOS AURELIO"
    assert normalizar_nome_busca("") == ""
    assert normalizar_nome_busca(None) == ""


def test_parsers_monetarios_lgpd_e_campos_oficiais() -> None:
    """Valida parse monetário pt-BR, mascaramento LGPD obrigatório de CPF e extração de município/ano."""
    assert parse_valor_monetario_br("10324,74") == 10324.74
    assert parse_valor_monetario_br("1.234.567,89") == 1234567.89
    assert parse_valor_monetario_br("450000.0") == 450000.0
    assert parse_valor_monetario_br("") == 0.0

    # LGPD: nunca armazenar CPF completo de 11 dígitos sem máscara
    assert garantir_cpf_mascarado("***.901.109-**") == "***.901.109-**"
    assert garantir_cpf_mascarado("12345678901") == "***.456.789-**"
    assert garantir_cpf_mascarado("123.456.789-01") == "***.456.789-**"

    assert extrair_municipio_unidade("761001046120 - CEDUP GETULIO VARGAS - SAO MIGUEL DO OESTE") == "Sao Miguel Do Oeste"
    assert extrair_ano_contrato("2026-02-10 00:00:00.0") == 2026
    assert extrair_ano_contrato("", None, "2024CT009994") == 2024


def test_inicializar_schema_e_carga_dados_abertos_offline(tmp_path: Path) -> None:
    """Verifica se as tabelas e metadados são populados de forma determinística offline."""
    db_path = tmp_path / "teste_dados_sc.db"
    csv_serv = tmp_path / "servidores_teste.csv"
    csv_cont = tmp_path / "contratos_teste.csv"

    resultado = carregar_dados_abertos_sc(
        db_path=db_path,
        csv_servidores=csv_serv,
        csv_contratos=csv_cont,
        enriched_dir=Path("data/enriched"),
        usar_rede=False,
    )

    assert resultado["servidores_carregados"] >= 5
    assert resultado["contratos_carregados"] >= 3
    assert resultado["origem_servidores"] == "referencia"
    assert resultado["origem_contratos"] == "referencia"

    with conectar_banco(db_path) as conn:
        cont_serv = conn.execute("SELECT COUNT(*) FROM servidores_estaduais").fetchone()[0]
        cont_cont = conn.execute("SELECT COUNT(*) FROM contratos_estaduais").fetchone()[0]
        cont_socios = conn.execute("SELECT COUNT(*) FROM cnpj_socios").fetchone()[0]

    assert cont_serv >= 5
    assert cont_cont >= 3
    assert cont_socios >= 0

    meta = obter_metadata_coleta_dados_sc(db_path)
    assert meta["servidores_estaduais"]["origem"] == "referencia"
    assert meta["contratos_estaduais"]["origem"] == "referencia"


def test_descoberta_e_ingestao_ckan_mockada_formato_oficial(tmp_path: Path) -> None:
    """Valida descoberta CKAN, download streaming, filtro por CNPJ e ingestão do formato oficial ';'."""
    csv_serv_oficial = (
        "Nome;CPF;Cargo;OrgaoExercicio;UnidadeExercicio;RegimeTrabalho;CargaHorariaCargo;CargaHorariaServidor;Situacao;ValorBruto\n"
        "JUSSARA GIACOMEL;12345678901;PROFESSOR;2001-SECRETARIA DE ESTADO DA EDUCACAO;761001 - CEDUP - SAO MIGUEL DO OESTE;ESTATUTARIO;40;40;ATIVO;10324,74\n"
        "IVAN FREDERICO HUDLER;***.112.334-**;ANALISTA;2401-SECRETARIA DE ESTADO DA SAUDE;100 - SEDE - JOINVILLE;ESTATUTARIO;40;40;ATIVO;14250,50\n"
    ).encode("utf-8")

    csv_cont_oficial = (
        "CDUNIDADEGESTORA;NMUNIDADEGESTORA;CDGESTAO;NMGESTAO;NUCONTRATO;IDCONTRATADO;CONTRATADO;RESUMO;OBJETO;DTINICIO;DTFIM;DTFIMATUAL;DTASSINATURA;SITUACAO;NUPROCESSO;VLORIGINAL;VLATUAL\n"
        "480091;Secretaria de Estado da Saúde;1;Geral;2026CT000100;00126152000135;ASSOCIACAO DOS BOMBEIROS VOLUNTARIOS;Atendimento pré-hospitalar;Prestação de serviços de atendimento pré-hospitalar em saúde;2026-01-10 00:00:00.0;2026-12-31 00:00:00.0;2026-12-31 00:00:00.0;2026-01-05 00:00:00.0;Vigente;PROC1;450000,00;480000,50\n"
        "530023;Deinfra;1;Geral;2025CT000999;99999999000199;EMPRESA FORA DO ALVO;Combustivel;Aquisicao de combustivel;2025-01-01 00:00:00.0;2025-12-31 00:00:00.0;2025-12-31 00:00:00.0;2025-01-01 00:00:00.0;Encerrado;PROC2;10000,00;10000,00\n"
    ).encode("utf-8")

    def _mock_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "id=remuneracao-servidores" in url:
            return httpx.Response(
                200,
                json={
                    "result": {
                        "resources": [
                            {"format": "CSV", "name": "Servidores-Ativos-2026-08.csv", "url": "https://dados.sc.gov.br/s-2026-08.csv"},
                            {"format": "CSV", "name": "Servidores-Ativos-2026-10.csv", "url": "https://dados.sc.gov.br/s-2026-10.csv"},
                            {"format": "CSV", "name": "Servidores-Inativos-2026-10.csv", "url": "https://dados.sc.gov.br/inativos.csv"},
                        ]
                    }
                },
            )
        if "id=contratos" in url:
            return httpx.Response(
                200,
                json={
                    "result": {
                        "metadata_modified": "2026-12-04T10:02:35",
                        "resources": [
                            {"format": "CSV", "name": "contratos.csv", "url": "https://dados.sc.gov.br/contratos.csv"},
                        ],
                    }
                },
            )
        if url.endswith("s-2026-10.csv"):
            return httpx.Response(200, content=csv_serv_oficial)
        if url.endswith("contratos.csv"):
            return httpx.Response(200, content=csv_cont_oficial)
        return httpx.Response(404)

    transport = httpx.MockTransport(_mock_handler)
    with httpx.Client(transport=transport) as mock_client:
        rec_serv = descobrir_recurso_servidores_ckan(mock_client)
        assert rec_serv is not None
        assert rec_serv["competencia"] == "2026-10"

        rec_cont = descobrir_recurso_contratos_ckan(mock_client)
        assert rec_cont is not None
        assert rec_cont["competencia"] == "2026-12-04"

        csv_serv_path = tmp_path / "servidores_oficial.csv"
        csv_cont_path = tmp_path / "contratos_oficial.csv"
        meta_s = baixar_servidores_ativos_sc_ckan(csv_serv_path, usar_rede=True, client=mock_client)
        meta_c = baixar_contratos_sc_ckan(
            csv_cont_path,
            usar_rede=True,
            client=mock_client,
            cnpjs_alvo={"00126152000135"},
            apenas_fornecedores_emendas=True,
        )

    assert meta_s["origem"] == "oficial_ckan"
    assert meta_c["origem"] == "oficial_ckan"

    db_path = tmp_path / "teste_oficial.db"
    res = carregar_dados_abertos_sc(
        db_path=db_path,
        csv_servidores=csv_serv_path,
        csv_contratos=csv_cont_path,
        enriched_dir=tmp_path / "vazio",
        usar_rede=False,
    )
    assert res["servidores_carregados"] == 2
    assert res["contratos_carregados"] == 1  # Somente o CNPJ alvo foi retido
    assert res["origem_servidores"] == "oficial_ckan"
    assert res["origem_contratos"] == "oficial_ckan"

    with conectar_banco(db_path) as conn:
        cpfs = [r[0] for r in conn.execute("SELECT cpf_mascarado FROM servidores_estaduais").fetchall()]
        assert all("*" in c for c in cpfs)
        valor_ct = conn.execute("SELECT valor_contrato FROM contratos_estaduais").fetchone()[0]
        assert valor_ct == 480000.50
