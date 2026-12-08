"""Testes unitários para a Fase 5 — Funções de carregamento, filtragem e perfis do Frontend Streamlit (app.py)."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import pandas as pd

from anomalies import executar_motor_anomalias
from app import (
    AVISO_ETICO_FRONTEND,
    calcular_resumo_grupos_cnpj,
    calcular_valor_por_populacao_filtrada,
    carregar_dados_painel,
    carregar_estilos_customizados,
    carregar_mapa_macrorregioes_sc,
    eh_bancada_regional,
    filtrar_emendas_explorador,
    formatar_cpf_cnpj,
    montar_tabela_cnaes_cnpjs,
    obter_dados_perfil_municipio,
    obter_dados_perfil_parlamentar,
    obter_metricas_detalhadas_municipio,
    obter_quantidade_emendas_por_autor,
    obter_totais_gerais_municipios,
    obter_totais_por_ano,
    obter_totais_por_cpf_cnpj,
    obter_totais_por_macrorregiao,
    obter_totais_por_municipio,
    obter_totais_por_parlamentar,
    obter_totais_por_partido,
    obter_valor_por_populacao_municipios,
    registrar_feedback_local,
    separar_autores_por_tipo,
)
from collect_tce import executar_coleta_completa
from enrich_cnpj import CADASTRO_REFERENCIA_CNPJ, enriquecer_lote_cnpjs
from etl import executar_etl


def _preparar_banco_frontend(tmp_path: Path) -> Path:
    """Cria e popula um banco SQLite temporário para validar as visões do Streamlit."""
    raw_dir = tmp_path / "raw"
    enriched_dir = tmp_path / "enriched"
    clean_dir = tmp_path / "clean"
    db_path = tmp_path / "vigia_frontend.db"

    executar_coleta_completa(raw_dir=raw_dir, data_ref="20261110")
    enriquecer_lote_cnpjs(list(CADASTRO_REFERENCIA_CNPJ.keys()), output_dir=enriched_dir, usar_rede=False)
    executar_etl(raw_dir=raw_dir, enriched_dir=enriched_dir, clean_dir=clean_dir, db_path=db_path)
    executar_motor_anomalias(db_path=db_path)
    return db_path


def test_aviso_etico_obrigatorio_presente() -> None:
    """Verifica se a frase ética exigida está presente no banner do frontend."""
    assert (
        "Esta ferramenta não substitui a verificação documental nem a apuração oficial."
        in AVISO_ETICO_FRONTEND
    )


def test_carregar_dados_painel_e_explorador(tmp_path: Path) -> None:
    """Verifica se as 4 tabelas base são carregadas e filtradas corretamente para as Páginas 1 e 2."""
    db_path = _preparar_banco_frontend(tmp_path)
    dados = carregar_dados_painel(db_path=db_path)
    assert not dados["alertas"].empty
    assert not dados["emendas"].empty
    assert not dados["parlamentares"].empty
    assert not dados["municipios"].empty

    df_filtrado = filtrar_emendas_explorador(
        dados["emendas"],
        parlamentar="Todos",
        municipio="Florianópolis",
        area="Saúde",
        valor_minimo=100000.0,
    )
    assert len(df_filtrado) >= 1
    assert (df_filtrado["municipio"] == "Florianópolis").all()


def test_perfis_parlamentar_e_municipio_e_feedback(tmp_path: Path) -> None:
    """Verifica os dados das Páginas 3 (Perfil do Parlamentar) e 4 (Perfil do Município) e o feedback."""
    db_path = _preparar_banco_frontend(tmp_path)
    dados = carregar_dados_painel(db_path=db_path)

    parlamentar_nome = str(dados["parlamentares"].iloc[0]["parlamentar"])
    perfil_parl = obter_dados_perfil_parlamentar(parlamentar_nome, db_path=db_path)
    assert perfil_parl["resumo"]["parlamentar"] == parlamentar_nome
    assert not perfil_parl["por_area"].empty
    assert not perfil_parl["por_municipio"].empty
    assert "municipio" in perfil_parl["por_municipio"].columns
    assert "valor" in perfil_parl["por_municipio"].columns
    assert round(perfil_parl["por_municipio"]["valor"].sum(), 2) == round(perfil_parl["emendas"]["valor"].sum(), 2)
    assert not perfil_parl["por_cpf_cnpj"].empty
    assert "fornecedor_cnpj" in perfil_parl["por_cpf_cnpj"].columns
    assert "valor_total" in perfil_parl["por_cpf_cnpj"].columns
    assert "quantidade_emendas" in perfil_parl["por_cpf_cnpj"].columns
    assert round(perfil_parl["por_cpf_cnpj"]["valor_total"].sum(), 2) == round(perfil_parl["emendas"]["valor"].sum(), 2)
    assert perfil_parl["por_cpf_cnpj"]["quantidade_emendas"].sum() == len(perfil_parl["emendas"])

    perfil_mun = obter_dados_perfil_municipio("4218954", db_path=db_path)
    assert perfil_mun["resumo"]["municipio"] == "Urupema"
    assert perfil_mun["resumo"]["populacao"] == 2656
    assert isinstance(perfil_mun["alertas"], list)

    alerta_id = int(dados["alertas"].iloc[0]["id"])
    atualizado = registrar_feedback_local(
        alerta_id=alerta_id,
        avaliacao="util",
        comentario="Verificado pela reportagem",
        jornalista="Jornalista SC",
        db_path=db_path,
    )
    assert atualizado["util_count"] == 1


def test_eh_bancada_regional_e_separacao_autores() -> None:
    """Verifica se bancadas regionais são diferenciadas por iniciar estritamente com 'BANCADA '."""
    assert eh_bancada_regional("BANCADA DA SERRA") is True
    assert eh_bancada_regional("Bancada do Vale do Itajai") is True
    assert eh_bancada_regional("bancada do oeste") is True
    assert eh_bancada_regional("BANCADA") is False
    assert eh_bancada_regional("BANCADA_TESTE") is False
    assert eh_bancada_regional("Dep. Paulinha") is False
    assert eh_bancada_regional("Luciane Carminatti") is False
    assert eh_bancada_regional("") is False
    assert eh_bancada_regional(None) is False

    autores = [
        "BANCADA DA SERRA",
        "Dep. Paulinha",
        "BANCADA DO NORTE",
        "Ivan Naatz",
        "BANCADA DO SUL",
    ]
    separados = separar_autores_por_tipo(autores)
    assert len(separados["bancadas"]) == 3
    assert len(separados["parlamentares"]) == 2
    assert "BANCADA DA SERRA" in separados["bancadas"]
    assert "Dep. Paulinha" in separados["parlamentares"]


def test_histogramas_partido_parlamentar_ano(tmp_path: Path) -> None:
    """Verifica o cálculo correto dos histogramas por partido, por parlamentar e por ano para o Perfil Parlamentar."""
    db_path = _preparar_banco_frontend(tmp_path)
    dados = carregar_dados_painel(db_path=db_path)
    df_emendas = dados["emendas"]

    totais_partido = obter_totais_por_partido(df_emendas)
    assert not totais_partido.empty
    assert totais_partido.sum() == df_emendas["valor"].sum()
    assert "PSD" in totais_partido.index or "PL" in totais_partido.index or "MDB" in totais_partido.index

    totais_bancadas = obter_totais_por_parlamentar(df_emendas, tipo_autor="Bancadas")
    totais_individuais = obter_totais_por_parlamentar(df_emendas, tipo_autor="Parlamentares")
    totais_todos = obter_totais_por_parlamentar(df_emendas, tipo_autor="Todos")

    assert not totais_bancadas.empty
    assert not totais_individuais.empty
    assert len(totais_bancadas) + len(totais_individuais) == len(totais_todos)
    assert all("BANCADA" in str(nome).upper() for nome in totais_bancadas.index)
    assert all("BANCADA" not in str(nome).upper() for nome in totais_individuais.index)

    totais_ano = obter_totais_por_ano(df_emendas)
    assert not totais_ano.empty
    assert "2026" in totais_ano.index
    assert totais_ano["2026"] == df_emendas["valor"].sum()


def test_filtrar_emendas_por_tipo_autor(tmp_path: Path) -> None:
    """Verifica a filtragem de emendas separando parlamentares individuais de bancadas regionais."""
    db_path = _preparar_banco_frontend(tmp_path)
    dados = carregar_dados_painel(db_path=db_path)
    df_emendas = dados["emendas"]

    df_bancadas = filtrar_emendas_explorador(df_emendas, tipo_autor="Bancada Regional")
    df_individuais = filtrar_emendas_explorador(df_emendas, tipo_autor="Parlamentar Individual")
    df_todos = filtrar_emendas_explorador(df_emendas, tipo_autor="Todos")

    assert len(df_bancadas) > 0
    assert len(df_individuais) > 0
    assert len(df_bancadas) + len(df_individuais) == len(df_todos)
    assert df_bancadas["parlamentar"].apply(eh_bancada_regional).all()
    assert (~df_individuais["parlamentar"].apply(eh_bancada_regional)).all()


def test_calcular_valor_por_populacao_filtrada(tmp_path: Path) -> None:
    """Verifica o cálculo da razão valor total / população total dos municípios contemplados no Explorador."""
    db_path = _preparar_banco_frontend(tmp_path)
    dados = carregar_dados_painel(db_path=db_path)
    df_emendas = dados["emendas"]

    # Caso geral com base completa
    resumo_geral = calcular_valor_por_populacao_filtrada(df_emendas)
    assert resumo_geral["total_valor"] == df_emendas["valor"].sum()
    assert resumo_geral["populacao_total"] > 0
    assert resumo_geral["valor_por_habitante"] > 0
    esperado = round(resumo_geral["total_valor"] / resumo_geral["populacao_total"], 2)
    assert resumo_geral["valor_por_habitante"] == esperado

    # Caso filtrado por um município específico (Florianópolis)
    df_floripa = df_emendas[df_emendas["municipio"] == "Florianópolis"]
    resumo_floripa = calcular_valor_por_populacao_filtrada(df_floripa)
    assert resumo_floripa["total_valor"] == df_floripa["valor"].sum()
    assert resumo_floripa["populacao_total"] == 537211  # População IBGE de Florianópolis
    assert resumo_floripa["valor_por_habitante"] == round(df_floripa["valor"].sum() / 537211, 2)

    # Caso DataFrame vazio
    resumo_vazio = calcular_valor_por_populacao_filtrada(df_emendas.iloc[0:0])
    assert resumo_vazio["total_valor"] == 0.0
    assert resumo_vazio["populacao_total"] == 0
    assert resumo_vazio["valor_por_habitante"] == 0.0


def test_obter_valor_por_populacao_municipios_e_qtd_emendas(tmp_path: Path) -> None:
    """Valida a geração das séries para gráficos de Valor/População por município e Número de Emendas por autor."""
    db_path = _preparar_banco_frontend(tmp_path)
    dados = carregar_dados_painel(db_path=db_path)
    df_emendas = dados["emendas"]

    # 1. Gráfico de Valor / População por município
    serie_per_capita = obter_valor_por_populacao_municipios(df_emendas, top_n=10)
    assert not serie_per_capita.empty
    assert len(serie_per_capita) <= 10
    # Urupema tem população 2656 e valor alto, deve ter razão alta
    assert serie_per_capita.iloc[0] >= serie_per_capita.iloc[-1]

    # Vazio
    serie_vazia = obter_valor_por_populacao_municipios(df_emendas.iloc[0:0])
    assert serie_vazia.empty

    # 2. Gráfico de Quantidade de Emendas por Autor (separando Todos, Bancadas e Parlamentares)
    qtd_todos = obter_quantidade_emendas_por_autor(df_emendas, tipo_autor="Todos")
    qtd_bancadas = obter_quantidade_emendas_por_autor(df_emendas, tipo_autor="Bancadas")
    qtd_individuais = obter_quantidade_emendas_por_autor(df_emendas, tipo_autor="Parlamentares")

    assert not qtd_todos.empty
    assert not qtd_bancadas.empty
    assert not qtd_individuais.empty
    assert qtd_todos.sum() == len(df_emendas)
    assert qtd_bancadas.sum() + qtd_individuais.sum() == len(df_emendas)

    # Verifica se os índices contêm estritamente bancadas / individuais
    assert all(eh_bancada_regional(str(b)) for b in qtd_bancadas.index)
    assert all(not eh_bancada_regional(str(p)) for p in qtd_individuais.index)


def test_graficos_garantem_todos_municipios(tmp_path: Path) -> None:
    """Garante que todos os municípios cadastrados no estado aparecem nos gráficos analíticos quando solicitado."""
    db_path = _preparar_banco_frontend(tmp_path)
    dados = carregar_dados_painel(db_path=db_path)
    df_emendas = dados["emendas"]
    df_municipios = dados["municipios"]

    # 1. Total financeiro por município incluindo todos de SC
    serie_totais = obter_totais_por_municipio(df_emendas, df_municipios, incluir_todos_sc=True, top_n=None)
    assert not serie_totais.empty
    assert len(serie_totais) == len(df_municipios)
    # Todos os municípios da base estão presentes no índice
    for mun in df_municipios["municipio"]:
        assert mun in serie_totais.index

    # 2. Razão Valor / População incluindo todos de SC
    serie_per_capita = obter_valor_por_populacao_municipios(
        df_filtrado=df_emendas,
        df_todos_municipios=df_municipios,
        incluir_todos_sc=True,
        top_n=None,
    )
    assert not serie_per_capita.empty
    assert len(serie_per_capita) == len(df_municipios)
    for mun in df_municipios["municipio"]:
        assert mun in serie_per_capita.index

    # 3. Caso filtrado por um município específico (exibe apenas aquele município)
    df_apenas_um = df_emendas[df_emendas["municipio"] == "Florianópolis"]
    serie_um_mun = obter_totais_por_municipio(df_apenas_um, df_municipios, incluir_todos_sc=False, top_n=None)
    assert len(serie_um_mun) == 1
    assert "Florianópolis" in serie_um_mun.index


def test_obter_totais_por_cpf_cnpj_e_formatacao(tmp_path: Path) -> None:
    """Valida a formatação de CPF/CNPJ e agregação por documento (valor total e quantidade de emendas)."""
    # 1. Valida formatação de CPF e CNPJ
    assert formatar_cpf_cnpj("12345678901") == "123.456.789-01"
    assert formatar_cpf_cnpj("123.456.789-01") == "123.456.789-01"
    assert formatar_cpf_cnpj("83108357000115") == "83.108.357/0001-15"
    assert formatar_cpf_cnpj("83.108.357/0001-15") == "83.108.357/0001-15"
    assert formatar_cpf_cnpj("") == "Não informado"

    # 2. Valida agregação com banco de dados
    db_path = _preparar_banco_frontend(tmp_path)
    dados = carregar_dados_painel(db_path=db_path)
    df_emendas = dados["emendas"]

    totais_cpf = obter_totais_por_cpf_cnpj(df_emendas)
    assert not totais_cpf.empty
    assert "doc_formatado" in totais_cpf.columns
    assert "valor_total" in totais_cpf.columns
    assert "quantidade_emendas" in totais_cpf.columns

    # O total financeiro e de emendas agrupados por CPF/CNPJ deve bater com o total geral da base
    assert round(totais_cpf["valor_total"].sum(), 2) == round(df_emendas["valor"].sum(), 2)
    assert totais_cpf["quantidade_emendas"].sum() == len(df_emendas)

    # 3. Caso vazio
    vazio_cpf = obter_totais_por_cpf_cnpj(df_emendas.iloc[0:0])
    assert vazio_cpf.empty


def test_macrorregioes_ibge_sc_e_totais(tmp_path: Path) -> None:
    """Verifica o carregamento do mapa IBGE e os totais de emendas por Macrorregião de Santa Catarina."""
    # 1. Mapa de macrorregiões
    mapa = carregar_mapa_macrorregioes_sc()
    assert isinstance(mapa, dict)
    assert len(mapa) >= 295
    assert mapa.get("4205407") == "Grande Florianópolis"

    # Caso arquivo inexistente
    mapa_inexistente = carregar_mapa_macrorregioes_sc(tmp_path / "nao_existe.json")
    assert mapa_inexistente == {}

    # 2. Agregação por Macrorregião com dados reais do banco
    db_path = _preparar_banco_frontend(tmp_path)
    dados = carregar_dados_painel(db_path=db_path)
    df_emendas = dados["emendas"]

    totais_macro = obter_totais_por_macrorregiao(df_emendas, mapa)
    assert not totais_macro.empty
    assert "macrorregiao" in totais_macro.columns
    assert "valor_total" in totais_macro.columns
    assert "quantidade_emendas" in totais_macro.columns

    # A soma das macrorregiões deve bater 100% com o total das emendas
    assert round(totais_macro["valor_total"].sum(), 2) == round(df_emendas["valor"].sum(), 2)
    assert totais_macro["quantidade_emendas"].sum() == len(df_emendas)

    # 3. Caso de dataframe vazio
    totais_vazio = obter_totais_por_macrorregiao(df_emendas.iloc[0:0], mapa)
    assert totais_vazio.empty


def test_obter_totais_gerais_municipios(tmp_path: Path) -> None:
    """Verifica a consolidação geral de emendas por município em SC para o panorama comparativo."""
    db_path = _preparar_banco_frontend(tmp_path)
    dados = carregar_dados_painel(db_path=db_path)
    df_emendas = dados["emendas"]
    df_municipios = dados["municipios"]

    resultado = obter_totais_gerais_municipios(df_emendas, df_municipios)
    assert not resultado.empty
    assert len(resultado) == len(df_municipios)
    assert "municipio" in resultado.columns
    assert "valor_total" in resultado.columns
    assert "quantidade_emendas" in resultado.columns

    # Municípios com emendas devem ter valor maior que zero
    assert resultado["valor_total"].max() > 0


def test_obter_metricas_detalhadas_municipio(tmp_path: Path) -> None:
    """Verifica as 8 métricas detalhadas do município antes dos alertas (áreas, deputados, emendas, partidos, CNPJ)."""
    db_path = _preparar_banco_frontend(tmp_path)
    dados = carregar_dados_painel(db_path=db_path)
    df_emendas = dados["emendas"]

    # Testa com emendas de Florianópolis
    df_floripa = df_emendas[df_emendas["municipio"] == "Florianópolis"]
    assert not df_floripa.empty

    detalhes = obter_metricas_detalhadas_municipio(df_floripa)
    assert isinstance(detalhes, dict)

    # 1.1 e 1.2: Áreas
    assert not detalhes["por_area_valor"].empty
    assert round(detalhes["por_area_valor"]["valor_total"].sum(), 2) == round(df_floripa["valor"].sum(), 2)
    assert not detalhes["por_area_qtd"].empty
    assert detalhes["por_area_qtd"]["quantidade"].sum() == len(df_floripa)

    # 2.1 e 2.2: Deputados e Emendas Individuais
    assert not detalhes["por_deputado_valor"].empty
    assert round(detalhes["por_deputado_valor"]["valor_total"].sum(), 2) == round(df_floripa["valor"].sum(), 2)
    assert not detalhes["ranking_emendas"].empty
    assert len(detalhes["ranking_emendas"]) == len(df_floripa)
    assert "id_rotulo" in detalhes["ranking_emendas"].columns

    # 3.1 e 3.2: Partidos
    assert not detalhes["por_partido_valor"].empty
    assert round(detalhes["por_partido_valor"]["valor_total"].sum(), 2) == round(df_floripa["valor"].sum(), 2)
    assert not detalhes["por_partido_qtd"].empty
    assert detalhes["por_partido_qtd"]["quantidade"].sum() == len(df_floripa)

    # 4 e 5: CNPJ (Top 50)
    assert not detalhes["por_cnpj_total_top50"].empty
    assert len(detalhes["por_cnpj_total_top50"]) <= 50
    assert "identificador_cnpj" in detalhes["por_cnpj_total_top50"].columns
    assert "valor_total" in detalhes["por_cnpj_total_top50"].columns

    assert not detalhes["por_cnpj_maior_emenda_top50"].empty
    assert len(detalhes["por_cnpj_maior_emenda_top50"]) <= 50
    assert "identificador_cnpj" in detalhes["por_cnpj_maior_emenda_top50"].columns
    assert "maior_valor" in detalhes["por_cnpj_maior_emenda_top50"].columns

    # 6. Verifica integração com obter_dados_perfil_municipio
    perfil_mun = obter_dados_perfil_municipio("4205407", db_path=db_path)
    assert "detalhes" in perfil_mun
    assert not perfil_mun["detalhes"]["por_area_valor"].empty

    # 7. Caso de dataframe vazio
    detalhes_vazio = obter_metricas_detalhadas_municipio(df_emendas.iloc[0:0])
    assert detalhes_vazio["por_area_valor"].empty
    assert detalhes_vazio["por_cnpj_total_top50"].empty


def test_carregar_estilos_customizados_e_arquivos_tema(tmp_path: Path) -> None:
    """Verifica a integridade dos arquivos de tema Dark Mode e a injeção de CSS em carregar_estilos_customizados."""
    from unittest.mock import MagicMock

    # 1. Valida existência e diretivas de .streamlit/config.toml
    config_path = Path(".streamlit/config.toml")
    assert config_path.exists(), "O arquivo .streamlit/config.toml deve existir na raiz do projeto."
    conteudo_config = config_path.read_text(encoding="utf-8")
    assert "[theme]" in conteudo_config
    assert 'base = "dark"' in conteudo_config
    assert 'primaryColor = "#00B4D8"' in conteudo_config
    assert 'backgroundColor = "#0E1117"' in conteudo_config

    # 2. Valida existência e regras de assets/style.css
    css_path = Path("assets/style.css")
    assert css_path.exists(), "O arquivo assets/style.css deve existir."
    conteudo_css = css_path.read_text(encoding="utf-8")
    assert "data-testid=\"stMetric\"" in conteudo_css
    assert "border-top: 3px solid #00B4D8" in conteudo_css
    assert "JetBrains Mono" in conteudo_css
    assert "badge-status" in conteudo_css

    # 3. Testa injeção de CSS com Mock do Streamlit
    mock_st = MagicMock()
    carregar_estilos_customizados(mock_st, caminho_css=css_path)
    assert mock_st.markdown.called
    args, kwargs = mock_st.markdown.call_args
    assert "<style>" in args[0]
    assert "</style>" in args[0]
    assert kwargs.get("unsafe_allow_html") is True

    # 4. Testa comportamento com arquivo inexistente (graceful skip)
    mock_st_inexistente = MagicMock()
    caminho_inexistente = tmp_path / "arquivo_inexistente.css"
    carregar_estilos_customizados(mock_st_inexistente, caminho_css=caminho_inexistente)
    assert not mock_st_inexistente.markdown.called


def test_layout_menu_abas_e_remocao_sidebar() -> None:
    """Verifica que o layout principal opera com abas superiores (st.tabs) e remove completamente a sidebar."""
    import inspect
    from app import executar_interface_streamlit

    # 1. Valida que o CSS oculta e desativa a sidebar
    css_path = Path("assets/style.css")
    assert css_path.exists()
    conteudo_css = css_path.read_text(encoding="utf-8")
    assert 'section[data-testid="stSidebar"]' in conteudo_css
    assert "display: none !important" in conteudo_css
    assert 'div[data-testid="stTabs"]' in conteudo_css
    assert 'button[data-baseweb="tab"]' in conteudo_css

    # 2. Inspeciona o código-fonte de executar_interface_streamlit
    codigo_fonte = inspect.getsource(executar_interface_streamlit)
    assert "st.tabs([" in codigo_fonte, "A interface deve usar st.tabs para o menu superior de navegação."
    assert "st.sidebar" not in codigo_fonte, "A interface não deve conter referências à barra lateral st.sidebar."
    assert 'initial_sidebar_state="collapsed"' in codigo_fonte, "O page_config deve configurar a sidebar como colapsada."


def test_separacao_cnpjs_municipio_vs_outros_e_tabela_cnaes(tmp_path: Path) -> None:
    """Valida a separação entre CNPJs de Municípios e Outros CNPJs e a montagem da tabela de CNAEs."""
    import pandas as pd
    from cnpj_validator import limpar_mem_cache_cnpj, salvar_cnpj_cache
    from database import inicializar_schema

    limpar_mem_cache_cnpj()
    db_path = tmp_path / "cnpjs_grupos.db"
    inicializar_schema(db_path)

    salvar_cnpj_cache(
        {
            "cnpj": "01566620000155",
            "razao_social": "MUNICIPIO DE TIGRINHOS",
            "natureza_juridica": "Município",
            "natureza_juridica_codigo": "1244",
            "cnae_principal": "8411-6/00 - Administração pública em geral",
            "cnaes_secundarios": [],
        },
        db_path=db_path,
    )
    salvar_cnpj_cache(
        {
            "cnpj": "00058956000144",
            "razao_social": "ASSOCIACAO DE MORADORES DE BARRAGEM SUL",
            "natureza_juridica": "Associação Privada",
            "natureza_juridica_codigo": "3999",
            "cnae_principal": "9430-8/00 - Atividades de associações de defesa de direitos sociais",
            "cnaes_secundarios": [
                "9493-6/00 - Atividades de organizações associativas ligadas à cultura e à arte",
                "9499-5/00 - Atividades associativas não especificadas anteriormente",
            ],
        },
        db_path=db_path,
    )

    df_emendas = pd.DataFrame(
        [
            {
                "id_emenda": "EM-1",
                "parlamentar": "Dep. Teste",
                "partido": "PSD",
                "municipio": "Tigrinhos",
                "codigo_ibge": "4217956",
                "populacao": 2329,
                "area": "Infraestrutura e Mobilidade",
                "valor": 400000.0,
                "fornecedor_nome": "MUNICIPIO DE TIGRINHOS",
                "fornecedor_cnpj": "01566620000155",
            },
            {
                "id_emenda": "EM-2",
                "parlamentar": "Dep. Teste",
                "partido": "PSD",
                "municipio": "Tigrinhos",
                "codigo_ibge": "4217956",
                "populacao": 2329,
                "area": "Assistência Social",
                "valor": 150000.0,
                "fornecedor_nome": "ASSOCIACAO DE MORADORES DE BARRAGEM SUL",
                "fornecedor_cnpj": "00058956000144",
            },
        ]
    )

    # 1. Resumo comparativo dos dois grupos
    resumo = calcular_resumo_grupos_cnpj(df_emendas, db_path=db_path)
    assert resumo["municipios"]["cnpjs_unicos"] == 1
    assert resumo["municipios"]["valor_total"] == 400000.0
    assert resumo["outros"]["cnpjs_unicos"] == 1
    assert resumo["outros"]["valor_total"] == 150000.0

    # 2. Filtro na Aba 2 (Explorador)
    df_mun = filtrar_emendas_explorador(df_emendas, grupo_cnpj="CNPJs de Municípios", db_path=db_path)
    df_out = filtrar_emendas_explorador(df_emendas, grupo_cnpj="Outros CNPJs", db_path=db_path)
    assert len(df_mun) == 1
    assert df_mun.iloc[0]["fornecedor_cnpj"] == "01566620000155"
    assert len(df_out) == 1
    assert df_out.iloc[0]["fornecedor_cnpj"] == "00058956000144"

    # 3. Agregação de favorecidos na Aba 3 (Perfil do Parlamentar)
    tot_mun = obter_totais_por_cpf_cnpj(df_emendas, grupo_cnpj="CNPJs de Municípios", db_path=db_path)
    tot_out = obter_totais_por_cpf_cnpj(df_emendas, grupo_cnpj="Outros CNPJs", db_path=db_path)
    assert len(tot_mun) == 1
    assert tot_mun.iloc[0]["grupo_cnpj"] == "CNPJ de Município"
    assert len(tot_out) == 1
    assert tot_out.iloc[0]["grupo_cnpj"] == "Outro CNPJ"

    # 4. Métricas detalhadas na Aba 4 (Perfil do Município)
    det_mun = obter_metricas_detalhadas_municipio(df_emendas, grupo_cnpj="CNPJs de Municípios", db_path=db_path)
    det_out = obter_metricas_detalhadas_municipio(df_emendas, grupo_cnpj="Outros CNPJs", db_path=db_path)
    assert len(det_mun["por_cnpj_total_top50"]) == 1
    assert det_mun["por_cnpj_total_top50"].iloc[0]["grupo_cnpj"] == "CNPJ de Município"
    assert len(det_out["por_cnpj_total_top50"]) == 1
    assert det_out["por_cnpj_total_top50"].iloc[0]["grupo_cnpj"] == "Outro CNPJ"

    # 5. Tabela estruturada de CNAEs para os expanders recolhidos
    tab_cnaes = montar_tabela_cnaes_cnpjs(df_emendas, db_path=db_path)
    assert len(tab_cnaes) == 2
    assert list(tab_cnaes.columns) == [
        "CNPJ",
        "Favorecido",
        "Grupo CNPJ",
        "Natureza Jurídica",
        "CNAE Principal",
        "Qtd. CNAEs Secundários",
        "CNAEs Secundários",
        "Valor Total (R$)",
    ]
    linha_assoc = tab_cnaes[tab_cnaes["Grupo CNPJ"] == "Outro CNPJ"].iloc[0]
    assert linha_assoc["CNAE Principal"].startswith("9430-8/00")
    assert linha_assoc["Qtd. CNAEs Secundários"] == 2
    assert "9493-6/00" in linha_assoc["CNAEs Secundários"]


def test_abas_2_3_4_possuem_separacao_cnpj_e_expander_cnaes_recolhido() -> None:
    """Garante que as Abas 2, 3 e 4 expõem a separação de grupo de CNPJ e st.expander recolhido de CNAEs."""
    import inspect
    from app import (
        renderizar_pagina_explorador_emendas,
        renderizar_pagina_perfil_municipio,
        renderizar_pagina_perfil_parlamentar,
    )

    for func in (
        renderizar_pagina_explorador_emendas,
        renderizar_pagina_perfil_parlamentar,
        renderizar_pagina_perfil_municipio,
    ):
        src = inspect.getsource(func)
        assert "CNPJs de Municípios" in src, f"{func.__name__} deve ter opção 'CNPJs de Municípios'"
        assert "Outros CNPJs" in src, f"{func.__name__} deve ter opção 'Outros CNPJs'"
        assert "CNAEs" in src and "expanded=False" in src, (
            f"{func.__name__} deve apresentar os CNAEs recolhidos em st.expander(..., expanded=False)"
        )


def test_filtrar_emendas_destinadas_municipio_por_grupo_cnpj(tmp_path: Path) -> None:
    """Verifica a filtragem da tabela de emendas destinadas ao município entre CNPJs de Municípios e Outros CNPJs."""
    import pandas as pd
    from app import filtrar_emendas_destinadas_municipio
    from cnpj_validator import limpar_mem_cache_cnpj, salvar_cnpj_cache
    from database import inicializar_schema

    limpar_mem_cache_cnpj()
    db_path = tmp_path / "filtro_emendas_mun.db"
    inicializar_schema(db_path)

    salvar_cnpj_cache(
        {
            "cnpj": "82577636000165",
            "razao_social": "MUNICIPIO DE FLORIANOPOLIS",
            "natureza_juridica": "Município",
            "natureza_juridica_codigo": "1244",
            "cnae_principal": "8411-6/00 - Administração pública em geral",
        },
        db_path=db_path,
    )
    salvar_cnpj_cache(
        {
            "cnpj": "11444777000161",
            "razao_social": "FUNDO MUNICIPAL DE SAUDE DE FLORIANOPOLIS",
            "natureza_juridica": "Fundo Público da Administração Direta Municipal",
            "natureza_juridica_codigo": "1333",
            "cnae_principal": "8411-6/00 - Administração pública em geral",
        },
        db_path=db_path,
    )
    salvar_cnpj_cache(
        {
            "cnpj": "00058956000144",
            "razao_social": "ASSOCIACAO BENEFICENTE CATARINENSE",
            "natureza_juridica": "Associação Privada",
            "natureza_juridica_codigo": "3999",
            "cnae_principal": "9430-8/00 - Atividades de associações de defesa de direitos sociais",
        },
        db_path=db_path,
    )

    df_emendas_mun = pd.DataFrame(
        [
            {
                "id_emenda": "EM-MUN-1",
                "parlamentar": "Dep. A",
                "partido": "PSD",
                "municipio": "Florianópolis",
                "codigo_ibge": "4205407",
                "populacao": 537211,
                "area": "Infraestrutura e Mobilidade",
                "valor": 500000.0,
                "entidade_beneficiaria": "MUNICIPIO DE FLORIANOPOLIS",
                "fornecedor_nome": "MUNICIPIO DE FLORIANOPOLIS",
                "fornecedor_cnpj": "82577636000165",
                "status_execucao": "Pago",
                "data": "2026-03-10",
            },
            {
                "id_emenda": "EM-MUN-2",
                "parlamentar": "Dep. B",
                "partido": "MDB",
                "municipio": "Florianópolis",
                "codigo_ibge": "4205407",
                "populacao": 537211,
                "area": "Saúde",
                "valor": 300000.0,
                "entidade_beneficiaria": "FUNDO MUNICIPAL DE SAUDE DE FLORIANOPOLIS",
                "fornecedor_nome": "FUNDO MUNICIPAL DE SAUDE DE FLORIANOPOLIS",
                "fornecedor_cnpj": "11444777000161",
                "status_execucao": "Empenhado",
                "data": "2026-04-12",
            },
            {
                "id_emenda": "EM-OUT-1",
                "parlamentar": "Dep. C",
                "partido": "PL",
                "municipio": "Florianópolis",
                "codigo_ibge": "4205407",
                "populacao": 537211,
                "area": "Assistência Social",
                "valor": 200000.0,
                "entidade_beneficiaria": "ASSOCIACAO BENEFICENTE CATARINENSE",
                "fornecedor_nome": "ASSOCIACAO BENEFICENTE CATARINENSE",
                "fornecedor_cnpj": "00058956000144",
                "status_execucao": "Pago",
                "data": "2026-05-01",
            },
        ]
    )

    # 1. Opção "Todos" retorna as 3 emendas com coluna grupo_cnpj visível
    df_todos = filtrar_emendas_destinadas_municipio(df_emendas_mun, grupo_cnpj="Todos", db_path=db_path)
    assert len(df_todos) == 3
    assert "grupo_cnpj" in df_todos.columns
    # A coluna grupo_cnpj deve anteceder fornecedor_nome para leitura imediata na tabela
    cols_lista = list(df_todos.columns)
    assert cols_lista.index("grupo_cnpj") < cols_lista.index("fornecedor_nome")

    # 2. Opção "CNPJs de Municípios" retorna apenas Prefeitura + Fundo Municipal (2 emendas = R$ 800k)
    df_so_mun = filtrar_emendas_destinadas_municipio(
        df_emendas_mun, grupo_cnpj="CNPJs de Municípios", db_path=db_path
    )
    assert len(df_so_mun) == 2
    assert (df_so_mun["grupo_cnpj"] == "CNPJ de Município").all()
    assert round(float(df_so_mun["valor"].sum()), 2) == 800000.0

    # 3. Opção "Outros CNPJs" retorna apenas a Associação Privada (1 emenda = R$ 200k)
    df_so_outros = filtrar_emendas_destinadas_municipio(
        df_emendas_mun, grupo_cnpj="Outros CNPJs", db_path=db_path
    )
    assert len(df_so_outros) == 1
    assert (df_so_outros["grupo_cnpj"] == "Outro CNPJ").all()
    assert df_so_outros.iloc[0]["id_emenda"] == "EM-OUT-1"
    assert round(float(df_so_outros["valor"].sum()), 2) == 200000.0

    # 4. DataFrame vazio mantém integridade sem exceções
    df_vazio = filtrar_emendas_destinadas_municipio(
        df_emendas_mun.iloc[0:0], grupo_cnpj="CNPJs de Municípios", db_path=db_path
    )
    assert df_vazio.empty
    assert "grupo_cnpj" in df_vazio.columns


def test_renderizar_pagina_perfil_municipio_filtra_tabela_emendas_destinadas(monkeypatch) -> None:
    """Garante que a tabela 'Emendas Destinadas ao Município' na Aba 4 possui seletor próprio e filtra os dados exibidos."""
    import pandas as pd
    import app as app_module
    from app import renderizar_pagina_perfil_municipio

    df_mun = pd.DataFrame(
        [
            {
                "codigo_ibge": "4205407",
                "municipio": "Florianópolis",
                "populacao": 537211,
                "total_recebido": 750000.0,
                "quantidade_emendas": 2,
                "valor_per_capita": 1.40,
            }
        ]
    )
    df_emendas_todas = pd.DataFrame(
        [
            {
                "id_emenda": "EM-M1",
                "parlamentar": "Dep. Alpha",
                "partido": "PSD",
                "municipio": "Florianópolis",
                "codigo_ibge": "4205407",
                "populacao": 537211,
                "valor_per_capita": 0.93,
                "entidade_beneficiaria": "PREFEITURA MUNICIPAL DE FLORIANOPOLIS",
                "area": "Saúde",
                "data": "2026-02-01",
                "fornecedor_nome": "PREFEITURA MUNICIPAL DE FLORIANOPOLIS",
                "fornecedor_cnpj": "82577636000165",
                "valor": 500000.0,
                "status_execucao": "Pago",
            },
            {
                "id_emenda": "EM-O1",
                "parlamentar": "Dep. Beta",
                "partido": "PL",
                "municipio": "Florianópolis",
                "codigo_ibge": "4205407",
                "populacao": 537211,
                "valor_per_capita": 0.47,
                "entidade_beneficiaria": "ASSOCIACAO CULTURAL FLORIPA",
                "area": "Educação",
                "data": "2026-03-01",
                "fornecedor_nome": "ASSOCIACAO CULTURAL FLORIPA",
                "fornecedor_cnpj": "00058956000144",
                "valor": 250000.0,
                "status_execucao": "Empenhado",
            },
        ]
    )

    perfil_fake = {
        "resumo": df_mun.iloc[0].to_dict(),
        "emendas": df_emendas_todas.copy(),
        "detalhes": app_module.obter_metricas_detalhadas_municipio(df_emendas_todas, mapa_cache={}),
        "alertas": [],
    }
    monkeypatch.setattr(app_module, "obter_dados_perfil_municipio", lambda cod: perfil_fake)

    class _DummyCtx:
        """Context manager falso para simular colunas e expanders do Streamlit durante os testes."""

        def __enter__(self):
            """Entra no bloco contextual simulado retornando a própria instância."""
            return self

        def __exit__(self, exc_type, exc, tb):
            """Encerra o bloco contextual simulado sem suprimir exceções."""
            return False

        def radio(self, label, options, **kwargs):
            """Delega chamadas de radio feitas em colunas para o mock principal do Streamlit."""
            return self._st.radio(label, options, **kwargs)

        def selectbox(self, label, options, **kwargs):
            """Delega chamadas de selectbox feitas em colunas para o mock principal do Streamlit."""
            return self._st.selectbox(label, options, **kwargs)

        def metric(self, *args, **kwargs):
            """Simula renderização de card de métrica em colunas."""
            return None

        def markdown(self, *args, **kwargs):
            """Simula renderização de texto markdown em colunas."""
            return None

        def caption(self, *args, **kwargs):
            """Simula renderização de legenda em colunas."""
            return None

        def bar_chart(self, *args, **kwargs):
            """Simula renderização de gráfico de barras em colunas."""
            return None

    class _FakeStreamlit:
        """Dublê de Streamlit para capturar filtros e DataFrames renderizados após o título da tabela municipal."""

        def __init__(self, escolha_filtro_tabela: str) -> None:
            """Inicializa o dublê com a opção desejada no filtro da tabela de emendas destinadas ao município."""
            self.escolha_filtro_tabela = escolha_filtro_tabela
            self.entrou_secao_tabela_emendas = False
            self.opcoes_filtro_tabela: list[str] = []
            self.dataframes_apos_secao: list[pd.DataFrame] = []

        def _criar_ctx(self) -> _DummyCtx:
            """Instancia um contexto auxiliar vinculado a este dublê de Streamlit."""
            ctx = _DummyCtx()
            ctx._st = self
            return ctx

        def header(self, *args, **kwargs):
            """Simula cabeçalho principal da página."""
            return None

        def subheader(self, texto: str, *args, **kwargs):
            """Detecta a entrada na seção 'Emendas Destinadas ao Município'."""
            if "Emendas Destinadas ao Município" in str(texto):
                self.entrou_secao_tabela_emendas = True

        def caption(self, *args, **kwargs):
            """Simula exibição de legenda."""
            return None

        def markdown(self, *args, **kwargs):
            """Simula exibição de markdown."""
            return None

        def columns(self, spec, **kwargs):
            """Retorna lista de colunas falsas compatíveis com desempacotamento e context manager."""
            qtd = spec if isinstance(spec, int) else len(spec)
            return [self._criar_ctx() for _ in range(qtd)]

        def expander(self, *args, **kwargs):
            """Simula bloco recolhível st.expander."""
            return self._criar_ctx()

        def metric(self, *args, **kwargs):
            """Simula componente st.metric."""
            return None

        def bar_chart(self, *args, **kwargs):
            """Simula componente st.bar_chart."""
            return None

        def radio(self, label: str, options: list[str], **kwargs):
            """Captura e responde aos seletores st.radio, retornando a opção alvo na seção da tabela final."""
            if self.entrou_secao_tabela_emendas:
                self.opcoes_filtro_tabela = list(options)
                return self.escolha_filtro_tabela
            return options[0]

        def selectbox(self, label: str, options: list[str], **kwargs):
            """Captura e responde aos seletores st.selectbox, retornando a opção alvo se usado na tabela final."""
            if self.entrou_secao_tabela_emendas:
                self.opcoes_filtro_tabela = list(options)
                return self.escolha_filtro_tabela
            return options[0]

        def dataframe(self, df: pd.DataFrame, *args, **kwargs):
            """Registra os DataFrames renderizados na seção 'Emendas Destinadas ao Município'."""
            if self.entrou_secao_tabela_emendas:
                self.dataframes_apos_secao.append(df.copy())

    dados_painel = {"municipios": df_mun, "emendas": df_emendas_todas, "mapa_cnpjs": {}}

    # Caso 1: Filtrando por "CNPJs de Municípios"
    st_mun = _FakeStreamlit("CNPJs de Municípios")
    renderizar_pagina_perfil_municipio(st_mun, dados_painel)
    assert "CNPJs de Municípios" in st_mun.opcoes_filtro_tabela
    assert "Outros CNPJs" in st_mun.opcoes_filtro_tabela
    assert len(st_mun.dataframes_apos_secao) == 1
    df_render_mun = st_mun.dataframes_apos_secao[0]
    assert len(df_render_mun) == 1
    assert df_render_mun.iloc[0]["id_emenda"] == "EM-M1"
    assert df_render_mun.iloc[0]["grupo_cnpj"] == "CNPJ de Município"

    # Caso 2: Filtrando por "Outros CNPJs"
    st_out = _FakeStreamlit("Outros CNPJs")
    renderizar_pagina_perfil_municipio(st_out, dados_painel)
    assert len(st_out.dataframes_apos_secao) == 1
    df_render_out = st_out.dataframes_apos_secao[0]
    assert len(df_render_out) == 1
    assert df_render_out.iloc[0]["id_emenda"] == "EM-O1"
    assert df_render_out.iloc[0]["grupo_cnpj"] == "Outro CNPJ"

    # Caso 3: Opção "Todos"
    st_todos = _FakeStreamlit("Todos")
    renderizar_pagina_perfil_municipio(st_todos, dados_painel)
    assert len(st_todos.dataframes_apos_secao) == 1
    assert len(st_todos.dataframes_apos_secao[0]) == 2


class _FakeStreamlitRenderer:
    """Mock abrangente de Streamlit para validar execução sem erros das novas abas."""

    def __init__(self):
        self.headers = []
        self.captions = []
        self.warnings = []
        self.dataframes = []
        self.metrics = []
        self.infos = []

    def header(self, text: str):
        self.headers.append(text)

    def caption(self, text: str = "", *args, **kwargs):
        self.captions.append(str(text))

    def warning(self, text: str):
        self.warnings.append(text)

    def info(self, text: str):
        self.infos.append(text)

    def success(self, *args, **kwargs):
        pass

    def error(self, *args, **kwargs):
        pass

    def metric(self, label: str, value: Any, **kwargs):
        self.metrics.append((label, value))

    def markdown(self, *args, **kwargs):
        pass

    def columns(self, spec):
        n = spec if isinstance(spec, int) else len(spec)
        return [self] * n

    def selectbox(self, label: str, options: list[Any], **kwargs):
        return options[0] if options else None

    def text_input(self, label: str, **kwargs):
        return ""

    def dataframe(self, df: pd.DataFrame, **kwargs):
        self.dataframes.append(df)

    def expander(self, label: str):
        class _Context:
            def __enter__(inner_self):
                return self
            def __exit__(inner_self, *args):
                pass
        return _Context()

    def write(self, *args, **kwargs):
        pass

    def subheader(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


def test_renderizar_aba_conflito_interesses(monkeypatch) -> None:
    """Verifica se a Aba 6 de Conflito de Interesses renderiza cabeçalhos, métricas e tabelas com dados."""
    import app
    st_mock = _FakeStreamlitRenderer()

    # Cenário com dados de conflito
    df_fake = pd.DataFrame([{
        "servidor_nome": "JOAO DA SILVA",
        "cargo": "MEDICO",
        "orgao": "SECRETARIA DA SAUDE",
        "fornecedor_nome": "MEDICAMENTOS SC LTDA",
        "fornecedor_cnpj": "12345678000199",
        "qualificacao_socio": "Sócio-Administrador",
        "id_emenda": "EM-001",
        "emenda_area": "Saúde",
        "emenda_valor": 500000.0,
        "severidade": "alta",
        "motivo": "Atua na mesma pasta da emenda",
    }])
    monkeypatch.setattr(
        app,
        "detectar_conflitos_servidores",
        lambda *args, **kwargs: {
            "conflitos": df_fake,
            "total_conflitos": 1,
            "alta_severidade": 1,
            "moderada_severidade": 0,
        },
    )

    app.renderizar_aba_conflito_interesses(st_mock, {})
    assert any("Conflito de Interesses" in h for h in st_mock.headers)
    assert len(st_mock.metrics) == 4
    assert len(st_mock.dataframes) == 1


def test_renderizar_aba_conformidade_contratos(monkeypatch) -> None:
    """Verifica se a Aba 7 de Conformidade de Contratos renderiza cabeçalhos, métricas e tabelas com dados."""
    import app
    st_mock = _FakeStreamlitRenderer()

    df_fake = pd.DataFrame([{
        "numero_contrato": "CT-2024-001",
        "sistema_origem": "SIGEF",
        "municipio": "Florianópolis",
        "emenda_area": "Saúde",
        "fornecedor_nome": "EVENTOS E SHOWS LTDA",
        "fornecedor_cnpj": "98765432000188",
        "valor_contrato": 120000.0,
        "emenda_valor": 100000.0,
        "status_conformidade": "inconsistente",
        "justificativa_auditoria": "Desvio temático",
        "termos_discrepantes": ["show", "palco"],
        "objeto": "Locação de palco e som para shows",
    }])
    monkeypatch.setattr(
        app,
        "auditar_contratos_emendas",
        lambda *args, **kwargs: {
            "contratos": df_fake,
            "total_contratos": 1,
            "inconsistentes": 1,
            "aderentes": 0,
            "valor_total_contratos": 120000.0,
        },
    )

    app.renderizar_aba_conformidade_contratos(st_mock, {})
    assert any("Conformidade de Contratos" in h for h in st_mock.headers)
    assert len(st_mock.metrics) == 4
    assert len(st_mock.dataframes) == 1


def test_formatar_selo_procedencia_base_oficial_e_referencia() -> None:
    """Valida a formatação do selo transparente de procedência oficial CKAN vs referência offline."""
    from app import formatar_selo_procedencia_base

    selo_oficial = formatar_selo_procedencia_base(
        {
            "origem": "oficial_ckan",
            "recurso_nome": "Servidores-Ativos-2026-10.csv",
            "competencia": "2026-10",
            "total_registros": 85420,
            "atualizado_em": "2026-12-04T22:00:00Z",
        },
        "Servidores Ativos SC",
    )
    assert "Base Oficial CKAN SC" in selo_oficial
    assert "2026-10" in selo_oficial
    assert "85,420" in selo_oficial

    selo_ref = formatar_selo_procedencia_base(
        {"origem": "referencia", "total_registros": 12},
        "Servidores Ativos SC",
    )
    assert "Base de Referência Local" in selo_ref
    assert "dados_sc_loader.py" in selo_ref


def test_helpers_selo_e_badge_sancoes_cgu() -> None:
    """Valida selos neutros de procedência e coluna CGU (CEIS/CNEP/CEPIM) rejeitando CPFs."""
    from app import (
        COLUNA_REGISTRO_CGU,
        anexar_coluna_sancoes_cgu,
        formatar_badge_sancao_cgu,
        formatar_selo_procedencia_cgu,
    )

    selo_of = formatar_selo_procedencia_cgu(
        {
            "origem": "oficial_cgu",
            "competencia": "2026-12-08",
            "total_registros": 5,
            "atualizado_em": "2026-12-08T12:00:00Z",
        }
    )
    assert "Base Oficial CGU (CEIS/CNEP/CEPIM)" in selo_of
    assert "2026-12-08" in selo_of

    selo_sem_chave = formatar_selo_procedencia_cgu({"origem": "offline_sem_chave", "total_registros": 0})
    assert "CGU_API_KEY" in selo_sem_chave

    selo_offline = formatar_selo_procedencia_cgu(None)
    assert "Modo Offline / Local" in selo_offline

    mapa = {
        "12345678000199": {
            "cadastros": ["CEIS", "CEPIM"],
            "rotulo_badge": "CEIS, CEPIM",
            "fonte_url": "https://portaldatransparencia.gov.br/sancoes/consulta?cpfCnpj=12345678000199",
        }
    }
    assert formatar_badge_sancao_cgu("12.345.678/0001-99", mapa) == "⚠️ Consta em CGU (CEIS, CEPIM)"
    assert formatar_badge_sancao_cgu("99888777000166", mapa) == "Sem registro vigente"
    assert formatar_badge_sancao_cgu("123.456.789-01", mapa) == "Sem registro vigente"

    df_in = pd.DataFrame(
        [
            {"fornecedor_cnpj": "12.345.678/0001-99", "valor": 100.0},
            {"fornecedor_cnpj": "99888777000166", "valor": 200.0},
        ]
    )
    df_out = anexar_coluna_sancoes_cgu(df_in, mapa)
    assert COLUNA_REGISTRO_CGU not in df_in.columns
    assert list(df_out[COLUNA_REGISTRO_CGU]) == ["⚠️ Consta em CGU (CEIS, CEPIM)", "Sem registro vigente"]


def test_renderizar_aba_conformidade_contratos_exibe_coluna_cgu(monkeypatch) -> None:
    """Confirma que a Aba 7 exibe a coluna neutra de registro CGU e o selo de procedência."""
    import app

    st_mock = _FakeStreamlitRenderer()
    df_fake = pd.DataFrame(
        [
            {
                "numero_contrato": "CT-2026-999",
                "sistema_origem": "SIGEF",
                "municipio": "Joinville",
                "emenda_area": "Saúde",
                "fornecedor_nome": "EMPRESA TESTE CGU LTDA",
                "fornecedor_cnpj": "12345678000199",
                "valor_contrato": 250000.0,
                "emenda_valor": 200000.0,
                "status_conformidade": "aderente",
                "justificativa_auditoria": "Objeto compatível",
                "termos_discrepantes": [],
                "objeto": "Aquisição de insumos hospitalares",
            }
        ]
    )
    monkeypatch.setattr(
        app,
        "auditar_contratos_emendas",
        lambda *args, **kwargs: {
            "contratos": df_fake,
            "total_contratos": 1,
            "inconsistentes": 0,
            "aderentes": 1,
            "valor_total_contratos": 250000.0,
        },
    )
    dados_mock = {
        "mapa_sancoes_cgu": {
            "12345678000199": {
                "cadastros": ["CEIS"],
                "rotulo_badge": "CEIS",
                "fonte_url": "https://portaldatransparencia.gov.br/sancoes/consulta?cpfCnpj=12345678000199",
            }
        },
        "metadata_sancoes_cgu": {
            "origem": "oficial_cgu",
            "competencia": "2026-12-08",
            "total_registros": 1,
            "atualizado_em": "2026-12-08T12:00:00Z",
        },
    }

    app.renderizar_aba_conformidade_contratos(st_mock, dados_mock)
    assert len(st_mock.dataframes) == 1
    df_render = st_mock.dataframes[0]
    assert app.COLUNA_REGISTRO_CGU in df_render.columns
    assert df_render.iloc[0][app.COLUNA_REGISTRO_CGU] == "⚠️ Consta em CGU (CEIS)"


def test_helpers_selo_e_filtro_pncp_aba_7() -> None:
    """Valida selo de procedência PNCP e filtro SIGEF/SC vs PNCP sem mutar o DataFrame de entrada."""
    from app import filtrar_contratos_por_sistema_origem, formatar_selo_procedencia_pncp

    selo_of = formatar_selo_procedencia_pncp(
        {
            "origem": "oficial_pncp",
            "competencia": "2025-12-08..2026-12-08",
            "total_registros": 42,
            "atualizado_em": "2026-12-08T14:00:00Z",
        }
    )
    assert "Base Oficial PNCP" in selo_of
    assert "42" in selo_of

    selo_off = formatar_selo_procedencia_pncp(None)
    assert "pncp_contratos_loader.py" in selo_off
    assert "sem token" in selo_off

    df_misto = pd.DataFrame(
        [
            {"numero_contrato": "CT-SIGEF-1", "sistema_origem": "SIGEF", "valor_contrato": 100000.0},
            {"numero_contrato": "CT-PNCP-1", "sistema_origem": "PNCP", "valor_contrato": 200000.0},
        ]
    )
    df_pncp = filtrar_contratos_por_sistema_origem(df_misto, "PNCP")
    df_sigef = filtrar_contratos_por_sistema_origem(df_misto, "SIGEF/SC")
    df_todos = filtrar_contratos_por_sistema_origem(df_misto, "Todos")

    assert len(df_misto) == 2
    assert list(df_pncp["numero_contrato"]) == ["CT-PNCP-1"]
    assert list(df_sigef["numero_contrato"]) == ["CT-SIGEF-1"]
    assert len(df_todos) == 2











