"""Skill09 GRAFICOS.financeiro — fluxo de caixa exato (P23 N17, #231)."""

from __future__ import annotations

import importlib

from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

_graficos = importlib.import_module(
    "concilium.application.skills.manifests.09-relatorio-e-artefatos._skill_helpers._graficos"
)


def test_evaluated_flow_feeds_the_series_with_exact_values() -> None:
    graficos: dict = {"nao_avaliados": {}}
    _graficos._bgs_add_financeiro_exato(graficos, canonical(evaluated_resultado()))
    fin = graficos["financeiro"]
    assert fin["labels"] == ["2025-12", "2026-01"]
    assert fin["receita"] == [0.0, 31.8] and fin["despesa"] == [25.5, 0.0]
    assert fin["exato"]["parcela"] == "159/5" and fin["exato"]["saldo_final"] == "63/10"
    assert "financeiro" not in graficos["nao_avaliados"]


def test_not_evaluated_flow_has_only_the_notice() -> None:
    graficos: dict = {"nao_avaliados": {}}
    _graficos._bgs_add_financeiro_exato(graficos, canonical(unknown_resultado()))
    assert "financeiro" not in graficos
    assert graficos["nao_avaliados"]["financeiro"]["status"] == "NOT_EVALUATED"
