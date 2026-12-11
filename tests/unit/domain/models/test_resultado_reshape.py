"""#223: Resultado carries only exact P21 evidence; legacy analytics are dropped on load."""

from __future__ import annotations

from concilium.domain.models.canonical import CanonicalModel, Resultado
from concilium.domain.models.canonical._canonical_model import LEGACY_FINANCIAL_ANALYTICS
from tests.support.exact_financial import evaluated_resultado, unknown_resultado

LEGACY_RESULTADO = {
    "venda": {"total_com_bdi": 1e30},
    "custo": {"total": 12345.678},
    "margem_pct": 0.42,
    "status_margem": "VERDE",
    "resultado_financeiro": 99.0,
    "balanco_ponto_equilibrio": {"custo_fixo_total": 1.0},
}


def test_persisted_legacy_resultado_keys_are_dropped_on_load() -> None:
    resultado = Resultado.model_validate(LEGACY_RESULTADO)
    dumped = resultado.model_dump()
    assert not set(LEGACY_RESULTADO) & set(dumped)
    assert resultado.financeiro_exato == "NAO_AVALIADO"


def test_persisted_legacy_analytics_are_dropped_on_load() -> None:
    from tests.unit.domain.models.test_cubo_analitico import _make_canonical

    base = _make_canonical(n_atividades=1, with_schedule=False).model_dump(mode="json")
    stale = {
        **base,
        "ponto_equilibrio": [{"item_id": "I1", "custo_venda_cpu": 1e30}],
        "bridge_analysis": {"n1": 1.0},
        "diagnostico_pe": {"gap_total_rs": 5.0},
        "backtracking_pe": {"itens": []},
        "curva_abc_insumo": {"itens": []},
        "s_curve": {"agregacao_semanal": []},
        "cubo_analitico": {"celulas": []},
        "memorial_calculo_bdi": {"linhas": []},
    }
    assert set(stale) >= LEGACY_FINANCIAL_ANALYTICS
    loaded = CanonicalModel.model_validate(stale)
    derivados = {
        "memorial_calculo_bdi", "curva_abc_insumo", "s_curve", "cubo_analitico", "ponto_equilibrio",
        "diagnostico_pe", "backtracking_pe", "bridge_analysis",
    }
    for campo in LEGACY_FINANCIAL_ANALYTICS - derivados:
        assert getattr(loaded, campo) is None, campo
    # N14 (#233), N15 (#230), N16 (#231), N18 (#232), N24–N26 (#257–#260) e N28 (#226): memorial,
    # curva ABC, curva S, cubo, ponto de equilíbrio, seu diagnóstico, backtracking e a ponte N1→N4
    # são derivados sob demanda e não são mais campos do canônico.
    assert not derivados & set(loaded.model_dump())


def test_p21_adapter_records_exact_status() -> None:
    evaluated = evaluated_resultado(legacy={})
    assert (evaluated.financeiro_exato, evaluated.motivo_nao_avaliado) == ("AVALIADO", None)
    unknown = unknown_resultado(legacy={})
    assert unknown.financeiro_exato == "NAO_AVALIADO"
    assert unknown.motivo_nao_avaliado
