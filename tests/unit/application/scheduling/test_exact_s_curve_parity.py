"""N16 (#231): ``build_exact_s_curve`` and the S-curve face match the independent oracle."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_s_curve import build_exact_s_curve, group_s_curve
from concilium.application.services.analytics.cube_projection_views import (
    bucket_from_week_iso,
    resolve_s_curve_rows,
)
from tests.reference_formalism.s_curve_reference import GRANULARITIES, period
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_s_curve_v1.json").read_text(encoding="utf-8")
)["vectors"]


def _canonical_for(case: dict):
    resultado = evaluated_resultado()
    p20 = dict(resultado.p20_financial_reconciliation)
    if case["weekly_balances"] is None:
        p20.pop("weekly_balances")
    else:
        p20["weekly_balances"] = case["weekly_balances"]
    p20["weekly_category_balances"] = case["weekly_category_balances"]
    resultado.p20_financial_reconciliation = p20
    resultado.pricing_diagnostics = {
        **resultado.pricing_diagnostics,
        "direct_cost": case["direct_cost"],
        "total_cost": case["total_cost"],
    }
    return canonical(resultado)


def _expected_curve(case: dict) -> dict:
    return case["expected"].get("curva", case["expected"])


@pytest.mark.parametrize(
    "case",
    [c for c in VECTORS if c["case"]["financeiro"]["status"] == "AVALIADO"],
    ids=lambda c: c["case_id"],
)
def test_production_matches_vector(case: dict) -> None:
    got = build_exact_s_curve(_canonical_for(case["case"]))
    expected = _expected_curve(case)
    if expected["status"] == "AVALIADO":
        assert got == expected
    else:
        assert got["status"] == expected["status"]
        assert [m["code"] for m in got["motivos"]] == [m["code"] for m in expected["motivos"]]
        assert set(got) == {"schema", "status", "motivos"}
    if "granularidade" in case["case"]:
        c = case["case"]
        assert group_s_curve(got, c["granularidade"], c.get("top_n", 300)) == case["expected"]["face"]


def test_fixture_balances_are_the_real_adapter_output() -> None:
    case = next(c for c in VECTORS if c["case_id"] == "fixture_real_adapter_balances")
    resultado = evaluated_resultado()
    p20 = json.loads(json.dumps(resultado.p20_financial_reconciliation, default=str))
    assert p20["weekly_balances"] == case["case"]["weekly_balances"]
    assert p20["weekly_category_balances"] == case["case"]["weekly_category_balances"]
    assert build_exact_s_curve(canonical(resultado)) == case["expected"]


def test_not_evaluated_result_yields_no_number() -> None:
    got = build_exact_s_curve(canonical(unknown_resultado()))
    assert got["status"] == "NOT_EVALUATED" and set(got) == {"schema", "status", "motivos"} and got["motivos"]


@pytest.mark.parametrize("granularidade", GRANULARITIES)
@pytest.mark.parametrize("week", ["2026-W01", "2026-W09", "2026-W27", "2026-W53", "2027-W01", "2025-W52"])
def test_bucket_rule_matches_oracle(week: str, granularidade: str) -> None:
    assert bucket_from_week_iso(week, granularidade) == period(week, granularidade)  # type: ignore[arg-type]


def test_cube_face_rows_are_the_grouped_curve() -> None:
    case = next(c for c in VECTORS if c["case_id"] == "face_by_month")
    rows, _cols, hint, unit, meta = resolve_s_curve_rows(_canonical_for(case["case"]), "mes", 300)
    assert [(r["periodo"], r["custo_exato"], r["acumulado_exato"]) for r in rows] == [
        (g["periodo"], g["custo"], g["acumulado"]) for g in case["expected"]["face"]
    ]
    assert meta == {"status": "AVALIADO", "total": "40", "n_semanas": 4} and hint == "line" and unit == "currency_brl"
    empty, _c, _h, _u, meta_ne = resolve_s_curve_rows(canonical(unknown_resultado()), "mes", 300)
    assert empty == [] and meta_ne["status"] == "NOT_EVALUATED" and meta_ne["motivos"]
