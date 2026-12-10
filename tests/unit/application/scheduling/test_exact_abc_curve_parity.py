"""N15 (#230): ``build_exact_abc_curve`` matches the independent oracle and its vector."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_abc_curve import abc_thresholds, build_exact_abc_curve
from concilium.application.services.analytics.cube_projection_views import resolve_abc_curva_rows
from tests.reference_formalism.abc_curve_reference import evaluate
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_abc_curve_v1.json").read_text(encoding="utf-8")
)["vectors"]


def _canonical_for(case: dict):
    resultado = evaluated_resultado()
    p20 = dict(resultado.p20_financial_reconciliation)
    if case["postings"] is None:
        p20.pop("postings")
    else:
        p20["postings"] = case["postings"]
    resultado.p20_financial_reconciliation = p20
    resultado.pricing_diagnostics = {**resultado.pricing_diagnostics, "direct_cost": case["direct_cost"]}
    return canonical(resultado)


def _kwargs(case: dict) -> dict:
    limiares = case.get("limiares") or {}
    return {"threshold_a": limiares.get("a"), "threshold_b": limiares.get("b"), "top_n": case.get("top_n")}


@pytest.mark.parametrize(
    "case",
    [c for c in VECTORS if c["case"]["financeiro"]["status"] == "AVALIADO"],
    ids=lambda c: c["case_id"],
)
def test_production_matches_vector(case: dict) -> None:
    c = case["case"]
    if "expected_error" in case:
        with pytest.raises(ValueError, match="limiares ABC inválidos"):
            build_exact_abc_curve(_canonical_for(c), **_kwargs(c))
        return
    got = build_exact_abc_curve(_canonical_for(c), **_kwargs(c))
    expected = case["expected"]
    if expected["status"] == "AVALIADO":
        assert got == expected
    else:
        assert got["status"] == expected["status"]
        assert [m["code"] for m in got["motivos"]] == [m["code"] for m in expected["motivos"]]
        assert set(got) == {"schema", "status", "motivos"}


def test_fixture_postings_are_the_real_adapter_output() -> None:
    case = next(c for c in VECTORS if c["case_id"] == "fixture_real_adapter_postings")
    resultado = evaluated_resultado()
    assert json.loads(json.dumps(resultado.p20_financial_reconciliation["postings"], default=str)) == (
        case["case"]["postings"]
    )
    assert build_exact_abc_curve(canonical(resultado)) == case["expected"]


def test_not_evaluated_result_yields_no_number() -> None:
    got = build_exact_abc_curve(canonical(unknown_resultado()))
    assert got["status"] == "NOT_EVALUATED" and set(got) == {"schema", "status", "motivos"} and got["motivos"]


def test_api_float_thresholds_are_exact() -> None:
    assert abc_thresholds(0.80, 0.95) == abc_thresholds()
    assert abc_thresholds(0.8, 1.0)[1] == 1


def test_cube_face_rows_are_the_curve() -> None:
    case = next(c for c in VECTORS if c["case_id"] == "pareto_boundaries_are_inclusive")
    rows, _cols, _hint, unit, meta = resolve_abc_curva_rows(_canonical_for(case["case"]), 2, 0.80, 0.95)
    expected = case["expected"]
    assert [r["valor_exato"] for r in rows] == [i["valor"] for i in expected["itens"][:2]]
    assert [r["classe_abc"] for r in rows] == [i["classe"] for i in expected["itens"][:2]]
    assert meta["status"] == "AVALIADO" and meta["n_itens"] == 3 and unit == "currency_brl"
    empty, _c, _h, _u, meta_ne = resolve_abc_curva_rows(canonical(unknown_resultado()), 10, 0.8, 0.95)
    assert empty == [] and meta_ne["status"] == "NOT_EVALUATED" and meta_ne["motivos"]


def test_vector_is_reproduced_by_oracle() -> None:
    for case in VECTORS:
        if "expected" in case:
            assert evaluate(case["case"]) == case["expected"]
