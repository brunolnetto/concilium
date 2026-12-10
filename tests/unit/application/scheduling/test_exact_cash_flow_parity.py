"""N17 (#231): ``build_exact_cash_flow`` matches the independent oracle and its vector."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_cash_flow import build_exact_cash_flow
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_cash_flow_v1.json").read_text(encoding="utf-8")
)["vectors"]


def _canonical_for(case: dict):
    resultado = evaluated_resultado()
    p20 = dict(resultado.p20_financial_reconciliation)
    p20["weekly_balances"] = case["weekly_balances"]
    p20["weekly_category_balances"] = case["weekly_category_balances"]
    resultado.p20_financial_reconciliation = p20
    diagnostics = {
        **resultado.pricing_diagnostics,
        "direct_cost": case["direct_cost"],
        "total_cost": case["total_cost"],
    }
    if case["price"] is None:
        diagnostics.pop("operational_price")
    else:
        diagnostics["operational_price"] = case["price"]
    resultado.pricing_diagnostics = diagnostics
    return canonical(resultado)


@pytest.mark.parametrize("case", VECTORS, ids=lambda c: c["case_id"])
def test_production_matches_vector(case: dict) -> None:
    got = build_exact_cash_flow(_canonical_for(case["case"]))
    expected = case["expected"]
    if expected["status"] == "AVALIADO":
        assert got == expected
    else:
        assert got["status"] == expected["status"]
        assert set(got) == {"schema", "status", "motivos"} and got["motivos"]
        if case["case_id"] != "price_absent":
            assert [m["code"] for m in got["motivos"]] == [m["code"] for m in expected["motivos"]]


def test_price_absent_is_rejected_by_the_exact_view_first() -> None:
    """Without a recorded price the exact result itself is not evaluated (N12.1), so the
    cash flow fails closed with the view's reason before N17.1's PRECO_AUSENTE."""
    case = next(c for c in VECTORS if c["case_id"] == "price_absent")
    got = build_exact_cash_flow(_canonical_for(case["case"]))
    assert got["status"] == "NOT_EVALUATED" and "PRECO_AUSENTE" not in [m["code"] for m in got["motivos"]]


def test_fixture_is_the_real_adapter_price_and_balances() -> None:
    case = next(c for c in VECTORS if c["case_id"] == "fixture_one_month")
    resultado = evaluated_resultado()
    assert str(resultado.pricing_diagnostics["operational_price"]) == case["case"]["price"]
    assert build_exact_cash_flow(canonical(resultado)) == case["expected"]


def test_not_evaluated_result_yields_no_number() -> None:
    got = build_exact_cash_flow(canonical(unknown_resultado()))
    assert got["status"] == "NOT_EVALUATED" and set(got) == {"schema", "status", "motivos"} and got["motivos"]
