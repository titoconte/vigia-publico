"""Fase 3 — Motor de Anomalias Auditável do Vigia Público SC (regras estatísticas, cadastrais e sanções CGU)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd

from database import DEFAULT_DB_PATH, carregar_sancoes_cgu, conectar_banco, inicializar_schema

NOTA_ETICA_PADRAO = (
    "Padrão estatístico/cadastral que merece verificação e análise documental. "
    "Não constitui prova de irregularidade."
)


def gerar_hash_auditoria(payload: dict[str, Any]) -> str:
    """Gera uma assinatura criptográfica SHA-256 determinística para garantir rastreabilidade do alerta."""
    serializado = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(serializado.encode("utf-8")).hexdigest()


def _limitar_pontuacao(valor: float) -> float:
    """Garante que a pontuação da anomalia fique estritamente no intervalo [0.0, 100.0]."""
    return round(float(max(0.0, min(100.0, valor))), 1)


def _montar_registro_alerta(
    *,
    tipo: str,
    regra: str,
    pontuacao: float,
    parlamentar: str,
    municipio: str,
    codigo_ibge: str,
    valor: float,
    beneficiario: str,
    fornecedor_cnpj: str,
    justificativa: str,
    dados_contexto: dict[str, Any],
    fonte_url: str,
    data_deteccao: str | None = None,
) -> dict[str, Any]:
    """Padroniza o dicionário de um alerta com justificativa ética, contexto JSON e hash SHA-256."""
    momento = data_deteccao or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    justificativa_completa = f"{justificativa.strip()} ({NOTA_ETICA_PADRAO})"
    base_hash = {
        "regra": regra,
        "parlamentar": parlamentar,
        "municipio": municipio,
        "valor": round(float(valor), 2),
        "beneficiario": beneficiario,
        "fornecedor_cnpj": fornecedor_cnpj,
        "justificativa": justificativa_completa,
    }
    return {
        "tipo": tipo,
        "regra": regra,
        "pontuacao": _limitar_pontuacao(pontuacao),
        "parlamentar": parlamentar,
        "municipio": municipio,
        "codigo_ibge": str(codigo_ibge or ""),
        "valor": round(float(valor), 2),
        "beneficiario": beneficiario,
        "fornecedor_cnpj": str(fornecedor_cnpj or ""),
        "justificativa": justificativa_completa,
        "dados_contexto": json.dumps(dados_contexto, ensure_ascii=False),
        "fonte_url": fonte_url,
        "hash_auditoria": gerar_hash_auditoria(base_hash),
        "data_deteccao": momento,
    }


def regra_triplo_desvio_valor_per_capita_area(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Regra 1: Detecta emendas que cumprem simultaneamente os 3 requisitos estatísticos:
    
    1. Valor da emenda acima da média global + 1 STD (desvio padrão);
    2. Município recebeu valor per capita elevado (acima da média + 1 STD);
    3. Valor da emenda é muito alto para a respectiva área temática (acima da média + 1 STD da área).
    """
    if df.empty or "valor" not in df.columns or "area" not in df.columns:
        return []

    serie_valor = df["valor"].astype(float)
    media_val = float(serie_valor.mean())
    std_val = float(serie_valor.std(ddof=0))
    limiar_val = media_val + std_val

    # Per capita do município: avalia tanto a emenda individual quanto o aporte acumulado municipal
    if "valor_per_capita" in df.columns:
        serie_vpc = df["valor_per_capita"].astype(float)
    else:
        serie_vpc = serie_valor / df["populacao"].astype(float).replace(0, 1)
    media_vpc = float(serie_vpc.mean())
    std_vpc = float(serie_vpc.std(ddof=0))
    limiar_vpc = media_vpc + std_vpc

    # Per capita acumulado municipal entre os municípios do conjunto
    agg_mun = df.groupby("codigo_ibge", as_index=False).agg(
        total_rec=("valor", "sum"),
        populacao=("populacao", "first"),
    )
    agg_mun["pc_acumulado"] = agg_mun["total_rec"] / agg_mun["populacao"].replace(0, 1)
    media_pc_acum = float(agg_mun["pc_acumulado"].mean())
    std_pc_acum = float(agg_mun["pc_acumulado"].std(ddof=0))
    limiar_pc_acum = media_pc_acum + std_pc_acum
    muns_pc_acum_alto = set(agg_mun[agg_mun["pc_acumulado"] > limiar_pc_acum]["codigo_ibge"].astype(str))

    # Estatísticas por área temática
    area_stats = df.groupby("area")["valor"].agg(
        media="mean",
        std=lambda s: float(s.std(ddof=0)) if len(s) > 1 else 0.0,
    ).reset_index()
    area_stats["limiar_area"] = area_stats["media"] + area_stats["std"]
    mapa_limiar_area = dict(zip(area_stats["area"], area_stats["limiar_area"]))
    mapa_media_area = dict(zip(area_stats["area"], area_stats["media"]))
    mapa_std_area = dict(zip(area_stats["area"], area_stats["std"]))

    alertas: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        val = float(row["valor"])
        cod_mun = str(row["codigo_ibge"])
        area_nome = str(row["area"])
        pop_mun = float(row.get("populacao", 1)) or 1.0
        vpc_individual = float(row.get("valor_per_capita", val / pop_mun))

        # Requisito 1: Valor individual > média + 1 std global
        atende_req1 = val > limiar_val

        # Requisito 2: Município recebeu valor per capita elevado (> média + 1 std)
        atende_req2 = (cod_mun in muns_pc_acum_alto) or (vpc_individual > limiar_vpc)

        # Requisito 3: Valor da emenda muito alto para a respectiva área (> média + 1 std da área)
        lim_area = mapa_limiar_area.get(area_nome, media_val)
        atende_req3 = val > lim_area

        if atende_req1 and atende_req2 and atende_req3:
            std_area_val = mapa_std_area.get(area_nome, 1.0) or 1.0
            z_val = (val - media_val) / max(std_val, 1.0)
            z_area = (val - mapa_media_area.get(area_nome, media_val)) / max(std_area_val, 1.0)
            score = 80.0 + min(20.0, (z_val - 1.0) * 5.0 + (z_area - 1.0) * 5.0)

            justificativa = (
                f"Emenda de R$ {val:,.2f} destinada a {row['municipio']} cumpre cumulativamente os 3 requisitos de exceção estatística: "
                f"(1) Valor individual superior à média estadual + 1 STD (R$ {val:,.2f} > limiar R$ {limiar_val:,.2f}); "
                f"(2) Município recebeu valor per capita elevado (R$ {vpc_individual:,.2f}/hab individual e/ou aporte municipal acumulado > média + 1 STD); "
                f"(3) Valor é muito alto para a área '{area_nome}' (R$ {val:,.2f} > limiar setorial R$ {lim_area:,.2f})."
            )

            alertas.append(
                _montar_registro_alerta(
                    tipo="Triplo Desvio: Valor, Per Capita e Área",
                    regra="REGRA_1_TRIPLO_DESVIO_VALOR_PER_CAPITA_AREA",
                    pontuacao=score,
                    parlamentar=str(row["parlamentar"]),
                    municipio=str(row["municipio"]),
                    codigo_ibge=cod_mun,
                    valor=val,
                    beneficiario=str(row.get("fornecedor_nome") or row.get("entidade_beneficiaria") or ""),
                    fornecedor_cnpj=str(row.get("fornecedor_cnpj") or ""),
                    justificativa=justificativa,
                    dados_contexto={
                        "id_emenda": str(row["id_emenda"]),
                        "area": area_nome,
                        "valor_emenda": val,
                        "media_estadual_valor": round(media_val, 2),
                        "std_estadual_valor": round(std_val, 2),
                        "limiar_valor_global": round(limiar_val, 2),
                        "valor_per_capita_emenda": round(vpc_individual, 2),
                        "limiar_per_capita_emenda": round(limiar_vpc, 2),
                        "media_area": round(mapa_media_area.get(area_nome, 0.0), 2),
                        "std_area": round(std_area_val, 2),
                        "limiar_area": round(lim_area, 2),
                        "z_score_global": round(z_val, 2),
                        "z_score_area": round(z_area, 2),
                    },
                    fonte_url=str(row["fonte_url"]),
                )
            )

    return alertas


def regra_valor_area_acima_media_1std(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Regra 2: Detecta valores de uma emenda específica para uma área acima da média + 1 STD dentre todas as áreas."""
    if df.empty or "valor" not in df.columns or "area" not in df.columns:
        return []

    # Estatísticas de cada área temática presente no conjunto
    area_stats = df.groupby("area")["valor"].agg(
        media="mean",
        std=lambda s: float(s.std(ddof=0)) if len(s) > 1 else 0.0,
    ).reset_index()
    area_stats["limiar_area"] = area_stats["media"] + area_stats["std"]
    mapa_limiar = dict(zip(area_stats["area"], area_stats["limiar_area"]))
    mapa_media = dict(zip(area_stats["area"], area_stats["media"]))
    mapa_std = dict(zip(area_stats["area"], area_stats["std"]))

    alertas: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        val = float(row["valor"])
        area_nome = str(row["area"])
        limiar = mapa_limiar.get(area_nome, 0.0)
        media_setor = mapa_media.get(area_nome, 0.0)
        std_setor = mapa_std.get(area_nome, 1.0) or 1.0

        if val > limiar:
            z_score = (val - media_setor) / std_setor
            score = 70.0 + min(30.0, (z_score - 1.0) * 10.0)

            justificativa = (
                f"Emenda específica para a área '{area_nome}' no valor de R$ {val:,.2f} "
                f"destinada a {row['municipio']} situa-se acima da média setorial mais 1 desvio padrão "
                f"(média da área: R$ {media_setor:,.2f}; STD: R$ {std_setor:,.2f}; "
                f"limiar: R$ {limiar:,.2f}; Z-score setorial = {z_score:.2f})."
            )

            alertas.append(
                _montar_registro_alerta(
                    tipo="Valor na Área Acima da Média + 1 STD",
                    regra="REGRA_2_VALOR_AREA_ACIMA_MEDIA_1STD",
                    pontuacao=score,
                    parlamentar=str(row["parlamentar"]),
                    municipio=str(row["municipio"]),
                    codigo_ibge=str(row["codigo_ibge"]),
                    valor=val,
                    beneficiario=str(row.get("fornecedor_nome") or row.get("entidade_beneficiaria") or ""),
                    fornecedor_cnpj=str(row.get("fornecedor_cnpj") or ""),
                    justificativa=justificativa,
                    dados_contexto={
                        "id_emenda": str(row["id_emenda"]),
                        "area": area_nome,
                        "valor_emenda": val,
                        "media_area": round(media_setor, 2),
                        "std_area": round(std_setor, 2),
                        "limiar_media_mais_1std": round(limiar, 2),
                        "z_score_setorial": round(z_score, 2),
                    },
                    fonte_url=str(row["fonte_url"]),
                )
            )

    return alertas


def regra_valor_absoluto_alto(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Regra 1: Detecta emendas individuais com valor absoluto acima do percentil 95 do conjunto."""
    if df.empty:
        return []
    p95 = float(np.percentile(df["valor"].astype(float), 95))
    max_val = float(df["valor"].max())
    alertas: list[dict[str, Any]] = []

    acima = df[df["valor"] > p95]
    for _, row in acima.iterrows():
        valor = float(row["valor"])
        razao = (valor - p95) / max(p95, 1.0)
        score = 75.0 + min(25.0, razao * 10.0)
        justificativa = (
            f"Emenda individual de R$ {valor:,.2f} destinada a {row['municipio']} situa-se acima do "
            f"percentil 95 do conjunto analisado (limiar P95 = R$ {p95:,.2f})."
        )
        alertas.append(
            _montar_registro_alerta(
                tipo="Valor Absoluto Alto",
                regra="REGRA_1_VALOR_ABSOLUTO_P95",
                pontuacao=score,
                parlamentar=str(row["parlamentar"]),
                municipio=str(row["municipio"]),
                codigo_ibge=str(row["codigo_ibge"]),
                valor=valor,
                beneficiario=str(row["entidade_beneficiaria"]),
                fornecedor_cnpj=str(row["fornecedor_cnpj"]),
                justificativa=justificativa,
                dados_contexto={
                    "id_emenda": str(row["id_emenda"]),
                    "valor_emenda": valor,
                    "percentil_95": round(p95, 2),
                    "maior_valor_conjunto": round(max_val, 2),
                    "multiplo_sobre_p95": round(valor / max(p95, 1.0), 2),
                },
                fonte_url=str(row["fonte_url"]),
            )
        )
    return alertas


def regra_valor_per_capita_alto(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Regra 2: Detecta emendas com valor_per_capita acima da média estadual + 2 desvios padrão."""
    if df.empty or "valor_per_capita" not in df.columns:
        return []
    serie = df["valor_per_capita"].astype(float)
    media = float(serie.mean())
    desvio = float(serie.std(ddof=0))
    limiar = media + (2.0 * desvio)
    if desvio <= 0:
        return []

    alertas: list[dict[str, Any]] = []
    acima = df[serie > limiar]
    for _, row in acima.iterrows():
        vpc = float(row["valor_per_capita"])
        z_score = (vpc - media) / desvio
        score = 70.0 + min(30.0, (z_score - 2.0) * 12.0)
        justificativa = (
            f"O valor per capita de R$ {vpc:,.2f}/hab em {row['municipio']} "
            f"(população: {int(row['populacao']):,} hab.) supera a média estadual mais 2 desvios padrão "
            f"(limiar = R$ {limiar:,.2f}/hab; Z-score = {z_score:.2f})."
        )
        alertas.append(
            _montar_registro_alerta(
                tipo="Valor Per Capita Alto",
                regra="REGRA_2_PER_CAPITA_ACIMA_2DP",
                pontuacao=score,
                parlamentar=str(row["parlamentar"]),
                municipio=str(row["municipio"]),
                codigo_ibge=str(row["codigo_ibge"]),
                valor=float(row["valor"]),
                beneficiario=str(row["entidade_beneficiaria"]),
                fornecedor_cnpj=str(row["fornecedor_cnpj"]),
                justificativa=justificativa,
                dados_contexto={
                    "id_emenda": str(row["id_emenda"]),
                    "populacao_municipio": int(row["populacao"]),
                    "valor_per_capita": round(vpc, 2),
                    "media_estadual_per_capita": round(media, 2),
                    "desvio_padrao_per_capita": round(desvio, 2),
                    "limiar_media_mais_2dp": round(limiar, 2),
                    "z_score": round(z_score, 2),
                },
                fonte_url=str(row["fonte_url"]),
            )
        )
    return alertas


def regra_concentracao_fornecedor(
    df: pd.DataFrame,
    limiar_percentual: float = 80.0,
    valor_minimo_relevante: float = 500000.0,
) -> list[dict[str, Any]]:
    """Regra 3: Detecta quando um parlamentar destina >80% do seu total a um único fornecedor/entidade."""
    if df.empty:
        return []
    alertas: list[dict[str, Any]] = []

    for parlamentar, grupo in df.groupby("parlamentar"):
        total_parlamentar = float(grupo["valor"].sum())
        if total_parlamentar < valor_minimo_relevante or len(grupo) < 2:
            continue

        por_forn = (
            grupo.groupby(["fornecedor_cnpj", "fornecedor_nome"], as_index=False)
            .agg(
                valor_fornecedor=("valor", "sum"),
                qtd_emendas=("id_emenda", "count"),
                municipio_exemplo=("municipio", "first"),
                codigo_ibge_exemplo=("codigo_ibge", "first"),
                fonte_exemplo=("fonte_url", "first"),
            )
            .sort_values("valor_fornecedor", ascending=False)
        )
        topo = por_forn.iloc[0]
        valor_forn = float(topo["valor_fornecedor"])
        perc = (valor_forn / total_parlamentar) * 100.0

        if perc > limiar_percentual and valor_forn >= valor_minimo_relevante:
            score = 75.0 + min(25.0, (perc - limiar_percentual) * 1.25)
            justificativa = (
                f"{parlamentar} direcionou {perc:.1f}% do total de suas emendas (R$ {valor_forn:,.2f} de "
                f"R$ {total_parlamentar:,.2f}) para um único fornecedor/entidade: "
                f"{topo['fornecedor_nome']} (CNPJ {topo['fornecedor_cnpj']})."
            )
            alertas.append(
                _montar_registro_alerta(
                    tipo="Concentração de Fornecedor",
                    regra="REGRA_3_CONCENTRACAO_FORNECEDOR_80",
                    pontuacao=score,
                    parlamentar=str(parlamentar),
                    municipio=str(topo["municipio_exemplo"]),
                    codigo_ibge=str(topo["codigo_ibge_exemplo"]),
                    valor=valor_forn,
                    beneficiario=str(topo["fornecedor_nome"]),
                    fornecedor_cnpj=str(topo["fornecedor_cnpj"]),
                    justificativa=justificativa,
                    dados_contexto={
                        "total_parlamentar": round(total_parlamentar, 2),
                        "valor_no_fornecedor": round(valor_forn, 2),
                        "percentual_concentrado": round(perc, 2),
                        "quantidade_emendas_fornecedor": int(topo["qtd_emendas"]),
                        "limiar_percentual": limiar_percentual,
                    },
                    fonte_url=str(topo["fonte_exemplo"]),
                )
            )
    return alertas


def regra_concentracao_temporal(
    df: pd.DataFrame,
    limiar_percentual_mes: float = 70.0,
    valor_minimo_anual: float = 500000.0,
) -> list[dict[str, Any]]:
    """Regra 4: Detecta quando um parlamentar destina >70% do seu valor anual em um único mês."""
    if df.empty:
        return []
    df_temp = df.copy()
    if "ano_mes" not in df_temp.columns:
        df_temp["ano_mes"] = df_temp["data"].astype(str).str.slice(0, 7)

    alertas: list[dict[str, Any]] = []
    for parlamentar, grupo in df_temp.groupby("parlamentar"):
        total_anual = float(grupo["valor"].sum())
        if total_anual < valor_minimo_anual or len(grupo) < 2:
            continue

        por_mes = (
            grupo.groupby("ano_mes", as_index=False)
            .agg(
                valor_mes=("valor", "sum"),
                qtd_mes=("id_emenda", "count"),
                municipio_exemplo=("municipio", "first"),
                codigo_ibge_exemplo=("codigo_ibge", "first"),
                beneficiario_exemplo=("entidade_beneficiaria", "first"),
                cnpj_exemplo=("fornecedor_cnpj", "first"),
                fonte_exemplo=("fonte_url", "first"),
            )
            .sort_values("valor_mes", ascending=False)
        )
        topo = por_mes.iloc[0]
        valor_mes = float(topo["valor_mes"])
        perc_mes = (valor_mes / total_anual) * 100.0

        if perc_mes > limiar_percentual_mes:
            score = 65.0 + min(30.0, (perc_mes - limiar_percentual_mes) * 1.0)
            justificativa = (
                f"{parlamentar} concentrou {perc_mes:.1f}% do valor anual de suas emendas "
                f"(R$ {valor_mes:,.2f} de R$ {total_anual:,.2f}) em um único mês ({topo['ano_mes']})."
            )
            alertas.append(
                _montar_registro_alerta(
                    tipo="Concentração Temporal",
                    regra="REGRA_4_CONCENTRACAO_TEMPORAL_70",
                    pontuacao=score,
                    parlamentar=str(parlamentar),
                    municipio=str(topo["municipio_exemplo"]),
                    codigo_ibge=str(topo["codigo_ibge_exemplo"]),
                    valor=valor_mes,
                    beneficiario=str(topo["beneficiario_exemplo"]),
                    fornecedor_cnpj=str(topo["cnpj_exemplo"]),
                    justificativa=justificativa,
                    dados_contexto={
                        "mes_concentracao": str(topo["ano_mes"]),
                        "valor_no_mes": round(valor_mes, 2),
                        "total_anual_parlamentar": round(total_anual, 2),
                        "percentual_no_mes": round(perc_mes, 2),
                        "quantidade_emendas_no_mes": int(topo["qtd_mes"]),
                    },
                    fonte_url=str(topo["fonte_exemplo"]),
                )
            )
    return alertas


def regra_beneficiario_recem_criado(df: pd.DataFrame, meses_limite: int = 12) -> list[dict[str, Any]]:
    """Regra 5: Detecta entidade beneficiária/fornecedor com CNPJ aberto há menos de 12 meses da data da emenda."""
    if df.empty or "data_abertura_fornecedor" not in df.columns:
        return []

    alertas: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        try:
            dt_emenda = pd.to_datetime(str(row["data"]), errors="coerce")
            dt_abertura = pd.to_datetime(str(row["data_abertura_fornecedor"]), errors="coerce")
        except Exception:
            continue
        if pd.isna(dt_emenda) or pd.isna(dt_abertura):
            continue

        dias_existencia = int((dt_emenda - dt_abertura).days)
        meses_existencia = round(dias_existencia / 30.44, 1)
        if 0 <= dias_existencia < (meses_limite * 30.5):
            score = 80.0 + min(20.0, max(0.0, (12.0 - meses_existencia) * 1.6))
            justificativa = (
                f"O beneficiário/fornecedor {row['fornecedor_nome']} (CNPJ {row['fornecedor_cnpj']}) "
                f"possuía {meses_existencia:.1f} meses de abertura cadastral (aberto em "
                f"{row['data_abertura_fornecedor']}) quando recebeu emenda de R$ {float(row['valor']):,.2f} "
                f"em {row['data']}."
            )
            alertas.append(
                _montar_registro_alerta(
                    tipo="Beneficiário Recém-Criado",
                    regra="REGRA_5_CNPJ_RECEM_CRIADO_12M",
                    pontuacao=score,
                    parlamentar=str(row["parlamentar"]),
                    municipio=str(row["municipio"]),
                    codigo_ibge=str(row["codigo_ibge"]),
                    valor=float(row["valor"]),
                    beneficiario=str(row["fornecedor_nome"]),
                    fornecedor_cnpj=str(row["fornecedor_cnpj"]),
                    justificativa=justificativa,
                    dados_contexto={
                        "id_emenda": str(row["id_emenda"]),
                        "data_abertura_cnpj": str(row["data_abertura_fornecedor"]),
                        "data_emenda": str(row["data"]),
                        "dias_entre_abertura_e_emenda": dias_existencia,
                        "meses_entre_abertura_e_emenda": meses_existencia,
                    },
                    fonte_url=str(row["fonte_url"]),
                )
            )
    return alertas


def regra_capital_social_baixo(
    df: pd.DataFrame,
    teto_capital_social: float = 10000.0,
    valor_minimo_emenda: float = 200000.0,
) -> list[dict[str, Any]]:
    """Regra 6: Detecta fornecedor com capital social < R$ 10.000 recebendo emenda de valor alto."""
    if df.empty or "capital_social_fornecedor" not in df.columns:
        return []

    alertas: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        capital = float(row.get("capital_social_fornecedor") or 0.0)
        valor = float(row.get("valor") or 0.0)
        if 0 < capital < teto_capital_social and valor >= valor_minimo_emenda:
            proporcao = valor / max(capital, 1.0)
            score = 75.0 + min(25.0, np.log10(max(proporcao, 1.0)) * 8.0)
            justificativa = (
                f"A empresa {row['fornecedor_nome']} (CNPJ {row['fornecedor_cnpj']}) possui capital social "
                f"declarado de R$ {capital:,.2f} (< R$ {teto_capital_social:,.2f}) e foi vinculada a "
                f"emenda de R$ {valor:,.2f} ({proporcao:.0f}x o capital social)."
            )
            alertas.append(
                _montar_registro_alerta(
                    tipo="Capital Social Baixo",
                    regra="REGRA_6_CAPITAL_SOCIAL_BAIXO",
                    pontuacao=score,
                    parlamentar=str(row["parlamentar"]),
                    municipio=str(row["municipio"]),
                    codigo_ibge=str(row["codigo_ibge"]),
                    valor=valor,
                    beneficiario=str(row["fornecedor_nome"]),
                    fornecedor_cnpj=str(row["fornecedor_cnpj"]),
                    justificativa=justificativa,
                    dados_contexto={
                        "id_emenda": str(row["id_emenda"]),
                        "capital_social": round(capital, 2),
                        "valor_emenda": round(valor, 2),
                        "razao_emenda_sobre_capital": round(proporcao, 2),
                    },
                    fonte_url=str(row["fonte_url"]),
                )
            )
    return alertas


def regra_discrepancia_geografica(df: pd.DataFrame, uf_esperada: str = "SC") -> list[dict[str, Any]]:
    """Regra 7: Detecta fornecedor sediado em outro estado recebendo emenda destinada a município de SC."""
    if df.empty or "uf_fornecedor" not in df.columns:
        return []

    alertas: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        uf = str(row.get("uf_fornecedor") or "").strip().upper()
        if uf and uf != uf_esperada.upper():
            valor = float(row["valor"])
            score = 70.0 + min(25.0, (valor / 1000000.0) * 10.0)
            justificativa = (
                f"Fornecedor {row['fornecedor_nome']} (CNPJ {row['fornecedor_cnpj']}) sediado fora de SC "
                f"(UF: {uf}) recebeu recursos de emenda parlamentar estadual (R$ {valor:,.2f}) "
                f"destinada ao município catarinense de {row['municipio']}."
            )
            alertas.append(
                _montar_registro_alerta(
                    tipo="Discrepância Geográfica",
                    regra="REGRA_7_DISCREPANCIA_GEOGRAFICA_UF",
                    pontuacao=score,
                    parlamentar=str(row["parlamentar"]),
                    municipio=str(row["municipio"]),
                    codigo_ibge=str(row["codigo_ibge"]),
                    valor=valor,
                    beneficiario=str(row["fornecedor_nome"]),
                    fornecedor_cnpj=str(row["fornecedor_cnpj"]),
                    justificativa=justificativa,
                    dados_contexto={
                        "id_emenda": str(row["id_emenda"]),
                        "uf_fornecedor": uf,
                        "uf_destino": uf_esperada.upper(),
                        "municipio_destino": str(row["municipio"]),
                        "valor_emenda": round(valor, 2),
                    },
                    fonte_url=str(row["fonte_url"]),
                )
            )
    return alertas


def _normalizar_cnpj_pj_alerta(documento: Any) -> str:
    """Extrai estritamente 14 dígitos de um CNPJ de Pessoa Jurídica, ignorando CPFs de 11 dígitos."""
    bruto = str(documento or "").strip()
    if not bruto or "*" in bruto:
        return ""
    digitos = re.sub(r"\D", "", bruto)
    if len(digitos) != 14 or len(set(digitos)) == 1:
        return ""
    return digitos


def _formatar_cnpj_legivel(cnpj_14: str) -> str:
    """Formata um CNPJ de 14 dígitos no padrão XX.XXX.XXX/XXXX-XX para exibição em justificativas."""
    if len(cnpj_14) == 14:
        return f"{cnpj_14[:2]}.{cnpj_14[2:5]}.{cnpj_14[5:8]}/{cnpj_14[8:12]}-{cnpj_14[12:]}"
    return cnpj_14


def regra_sancao_cgu_ativa(
    df_emendas: pd.DataFrame,
    sancoes_ativas: list[dict[str, Any]] | pd.DataFrame | None = None,
    df_contratos: pd.DataFrame | None = None,
) -> list[dict[str, Any]]:
    """Regra 8 (sancao_cgu_ativa): Cruza CNPJs de emendas/contratos contra registros vigentes da CGU (CEIS/CNEP/CEPIM)."""
    if sancoes_ativas is None:
        return []
    if isinstance(sancoes_ativas, pd.DataFrame):
        if sancoes_ativas.empty:
            return []
        lista_sancoes = sancoes_ativas.to_dict(orient="records")
    else:
        lista_sancoes = list(sancoes_ativas)

    if not lista_sancoes:
        return []

    sancoes_por_cnpj: dict[str, list[dict[str, Any]]] = {}
    for item in lista_sancoes:
        if not bool(item.get("vigente", True)):
            continue
        cnpj_limpo = _normalizar_cnpj_pj_alerta(item.get("cnpj"))
        if not cnpj_limpo:
            continue
        sancoes_por_cnpj.setdefault(cnpj_limpo, []).append(item)

    if not sancoes_por_cnpj:
        return []

    # Pré-agrega contratos SIGEF por CNPJ (opcional) para enriquecer o contexto auditável
    contratos_por_cnpj: dict[str, list[dict[str, Any]]] = {}
    if df_contratos is not None and not df_contratos.empty and "fornecedor_cnpj" in df_contratos.columns:
        for _, row_ct in df_contratos.iterrows():
            cnpj_ct = _normalizar_cnpj_pj_alerta(row_ct.get("fornecedor_cnpj"))
            if cnpj_ct in sancoes_por_cnpj:
                contratos_por_cnpj.setdefault(cnpj_ct, []).append(dict(row_ct))

    alertas: list[dict[str, Any]] = []
    cnpjs_alertados: set[str] = set()

    # 1. Cruzamento prioritário com CNPJs distintos de emendas_clean
    if df_emendas is not None and not df_emendas.empty and "fornecedor_cnpj" in df_emendas.columns:
        df_tmp = df_emendas.copy()
        df_tmp["_cnpj_norm"] = df_tmp["fornecedor_cnpj"].apply(_normalizar_cnpj_pj_alerta)
        df_match = df_tmp[df_tmp["_cnpj_norm"].isin(sancoes_por_cnpj.keys())]

        for cnpj_limpo, grupo in df_match.groupby("_cnpj_norm"):
            cnpjs_alertados.add(cnpj_limpo)
            sancoes_cnpj = sancoes_por_cnpj[cnpj_limpo]
            cadastros = sorted({str(s.get("cadastro") or "").strip().upper() for s in sancoes_cnpj if s.get("cadastro")})
            tipos_sancao = sorted({str(s.get("tipo_sancao") or "").strip() for s in sancoes_cnpj if s.get("tipo_sancao")})
            orgaos = sorted(
                {str(s.get("orgao_sancionador") or "").strip() for s in sancoes_cnpj if s.get("orgao_sancionador")}
            )
            vigencias = [
                {
                    "cadastro": str(s.get("cadastro") or "").strip().upper(),
                    "data_inicio_sancao": str(s.get("data_inicio_sancao") or ""),
                    "data_fim_sancao": str(s.get("data_fim_sancao") or ""),
                    "vigente": bool(s.get("vigente", True)),
                }
                for s in sancoes_cnpj
            ]
            fonte_cgu = next(
                (str(s.get("fonte_url") or "").strip() for s in sancoes_cnpj if str(s.get("fonte_url") or "").startswith("https://")),
                f"https://portaldatransparencia.gov.br/sancoes/consulta?cpfCnpj={cnpj_limpo}",
            )

            grupo_ord = grupo.sort_values("valor", ascending=False)
            topo = grupo_ord.iloc[0]
            valor_total = float(grupo["valor"].astype(float).sum())
            qtd_emendas = int(len(grupo))
            fornecedor_nome = (
                str(topo.get("fornecedor_nome") or "").strip()
                or str(sancoes_cnpj[0].get("nome_sancionado") or "").strip()
                or "Entidade favorecida"
            )
            ids_emendas = [str(x) for x in grupo_ord["id_emenda"].tolist()[:20]] if "id_emenda" in grupo_ord.columns else []
            cts_match = contratos_por_cnpj.get(cnpj_limpo, [])
            valor_contratos = sum(float(c.get("valor_contrato") or 0.0) for c in cts_match)

            score = 92.0 + min(8.0, (len(cadastros) - 1) * 4.0 + (2.0 if valor_total >= 500000.0 else 0.0))
            cnpj_fmt = _formatar_cnpj_legivel(cnpj_limpo)
            cadastros_txt = "/".join(cadastros) if cadastros else "CEIS/CNEP/CEPIM"
            justificativa = (
                f"CNPJ favorecido ({cnpj_fmt} — {fornecedor_nome}) consta em cadastro oficial federal de "
                f"sanção/impedimento da CGU ({cadastros_txt}), vinculado a {qtd_emendas} emenda(s) "
                f"totalizando R$ {valor_total:,.2f} — recomenda-se verificar vigência, órgão sancionador e abrangência legal."
            )

            alertas.append(
                _montar_registro_alerta(
                    tipo="Registro em Cadastro Oficial de Sanções CGU",
                    regra="sancao_cgu_ativa",
                    pontuacao=score,
                    parlamentar=str(topo.get("parlamentar") or "Múltiplos parlamentares"),
                    municipio=str(topo.get("municipio") or "Santa Catarina"),
                    codigo_ibge=str(topo.get("codigo_ibge") or ""),
                    valor=valor_total,
                    beneficiario=fornecedor_nome,
                    fornecedor_cnpj=cnpj_limpo,
                    justificativa=justificativa,
                    dados_contexto={
                        "cnpj": cnpj_limpo,
                        "fornecedor_nome": fornecedor_nome,
                        "cadastros": cadastros,
                        "tipo_sancao": tipos_sancao,
                        "orgao_sancionador": orgaos,
                        "vigencia": vigencias,
                        "quantidade_registros_cgu": len(sancoes_cnpj),
                        "quantidade_emendas": qtd_emendas,
                        "valor_total_emendas": round(valor_total, 2),
                        "ids_emendas": ids_emendas,
                        "quantidade_contratos_sigef": len(cts_match),
                        "valor_total_contratos_sigef": round(valor_contratos, 2),
                        "origem_cruzamento": "emendas_clean",
                    },
                    fonte_url=fonte_cgu,
                )
            )

    # 2. Cruzamento complementar com contratos_estaduais para CNPJs ainda não alertados via emendas
    for cnpj_limpo, cts_match in contratos_por_cnpj.items():
        if cnpj_limpo in cnpjs_alertados:
            continue
        sancoes_cnpj = sancoes_por_cnpj[cnpj_limpo]
        cadastros = sorted({str(s.get("cadastro") or "").strip().upper() for s in sancoes_cnpj if s.get("cadastro")})
        tipos_sancao = sorted({str(s.get("tipo_sancao") or "").strip() for s in sancoes_cnpj if s.get("tipo_sancao")})
        orgaos = sorted(
            {str(s.get("orgao_sancionador") or "").strip() for s in sancoes_cnpj if s.get("orgao_sancionador")}
        )
        vigencias = [
            {
                "cadastro": str(s.get("cadastro") or "").strip().upper(),
                "data_inicio_sancao": str(s.get("data_inicio_sancao") or ""),
                "data_fim_sancao": str(s.get("data_fim_sancao") or ""),
                "vigente": bool(s.get("vigente", True)),
            }
            for s in sancoes_cnpj
        ]
        fonte_cgu = next(
            (str(s.get("fonte_url") or "").strip() for s in sancoes_cnpj if str(s.get("fonte_url") or "").startswith("https://")),
            f"https://portaldatransparencia.gov.br/sancoes/consulta?cpfCnpj={cnpj_limpo}",
        )

        cts_ord = sorted(cts_match, key=lambda c: float(c.get("valor_contrato") or 0.0), reverse=True)
        topo_ct = cts_ord[0]
        valor_contratos = sum(float(c.get("valor_contrato") or 0.0) for c in cts_match)
        fornecedor_nome = (
            str(topo_ct.get("fornecedor_nome") or "").strip()
            or str(sancoes_cnpj[0].get("nome_sancionado") or "").strip()
            or "Fornecedor contratado"
        )
        score = 90.0 + min(8.0, (len(cadastros) - 1) * 4.0 + (2.0 if valor_contratos >= 500000.0 else 0.0))
        cnpj_fmt = _formatar_cnpj_legivel(cnpj_limpo)
        cadastros_txt = "/".join(cadastros) if cadastros else "CEIS/CNEP/CEPIM"
        justificativa = (
            f"CNPJ favorecido ({cnpj_fmt} — {fornecedor_nome}) consta em cadastro oficial federal de "
            f"sanção/impedimento da CGU ({cadastros_txt}), com {len(cts_match)} contrato(s) estadual(is) "
            f"totalizando R$ {valor_contratos:,.2f} — recomenda-se verificar vigência, órgão sancionador e abrangência legal."
        )

        alertas.append(
            _montar_registro_alerta(
                tipo="Registro em Cadastro Oficial de Sanções CGU",
                regra="sancao_cgu_ativa",
                pontuacao=score,
                parlamentar="Executivo Estadual (SIGEF)",
                municipio=str(topo_ct.get("municipio") or "Santa Catarina"),
                codigo_ibge=str(topo_ct.get("codigo_ibge") or ""),
                valor=valor_contratos,
                beneficiario=fornecedor_nome,
                fornecedor_cnpj=cnpj_limpo,
                justificativa=justificativa,
                dados_contexto={
                    "cnpj": cnpj_limpo,
                    "fornecedor_nome": fornecedor_nome,
                    "cadastros": cadastros,
                    "tipo_sancao": tipos_sancao,
                    "orgao_sancionador": orgaos,
                    "vigencia": vigencias,
                    "quantidade_registros_cgu": len(sancoes_cnpj),
                    "quantidade_emendas": 0,
                    "valor_total_emendas": 0.0,
                    "ids_emendas": [],
                    "quantidade_contratos_sigef": len(cts_match),
                    "valor_total_contratos_sigef": round(valor_contratos, 2),
                    "origem_cruzamento": "contratos_estaduais",
                },
                fonte_url=fonte_cgu,
            )
        )

    return alertas


def executar_motor_anomalias(db_path: Path | str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Executa as regras estatísticas de anomalia e o cruzamento oficial de sanções CGU (CEIS/CNEP/CEPIM),
    persiste na tabela alertas e retorna os alertas ordenados por pontuação de prioridade decrescente."""
    inicializar_schema(db_path=db_path)
    with conectar_banco(db_path=db_path) as conn:
        df_clean = pd.read_sql_query("SELECT * FROM emendas_clean", conn)
        sancoes_ativas = carregar_sancoes_cgu(conn, apenas_vigentes=True)
        tabelas = {
            str(r[0]) for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        df_contratos = (
            pd.read_sql_query("SELECT * FROM contratos_estaduais", conn)
            if "contratos_estaduais" in tabelas
            else pd.DataFrame()
        )

    todos_alertas: list[dict[str, Any]] = []
    regras = (
        regra_triplo_desvio_valor_per_capita_area,
        regra_valor_area_acima_media_1std,
    )
    for funcao_regra in regras:
        todos_alertas.extend(funcao_regra(df_clean))

    todos_alertas.extend(
        regra_sancao_cgu_ativa(
            df_clean,
            sancoes_ativas=sancoes_ativas,
            df_contratos=df_contratos,
        )
    )

    todos_alertas.sort(key=lambda item: item["pontuacao"], reverse=True)

    with conectar_banco(db_path=db_path) as conn:
        feedbacks_existentes = {
            row["hash_auditoria"]: (int(row["util_count"]), int(row["falso_positivo_count"]))
            for row in conn.execute(
                "SELECT hash_auditoria, util_count, falso_positivo_count FROM alertas"
            ).fetchall()
        }
        conn.execute("DELETE FROM alertas")
        for idx, alerta in enumerate(todos_alertas, start=1):
            util_c, fp_c = feedbacks_existentes.get(alerta["hash_auditoria"], (0, 0))
            alerta["id"] = idx
            alerta["util_count"] = util_c
            alerta["falso_positivo_count"] = fp_c
            conn.execute(
                """
                INSERT INTO alertas (
                    id, tipo, regra, pontuacao, parlamentar, municipio, codigo_ibge,
                    valor, beneficiario, fornecedor_cnpj, justificativa, dados_contexto,
                    fonte_url, hash_auditoria, data_deteccao, util_count, falso_positivo_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    alerta["id"],
                    alerta["tipo"],
                    alerta["regra"],
                    alerta["pontuacao"],
                    alerta["parlamentar"],
                    alerta["municipio"],
                    alerta["codigo_ibge"],
                    alerta["valor"],
                    alerta["beneficiario"],
                    alerta["fornecedor_cnpj"],
                    alerta["justificativa"],
                    alerta["dados_contexto"],
                    alerta["fonte_url"],
                    alerta["hash_auditoria"],
                    alerta["data_deteccao"],
                    alerta["util_count"],
                    alerta["falso_positivo_count"],
                ),
            )
        conn.commit()

    return todos_alertas


if __name__ == "__main__":
    detectados = executar_motor_anomalias()
    print(f"Motor de Anomalias Fase 3 concluído: {len(detectados)} alertas gerados.")
    for item in detectados[:5]:
        print(f" - [{item['pontuacao']} pts] {item['tipo']} | {item['parlamentar']} | R$ {item['valor']:,.2f}")
