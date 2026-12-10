"""N20 (#256): ``build_exact_activity_costs`` matches the independent oracle."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_activity_cost import build_exact_activity_costs
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_activity_cost_v1.json").read_text(encoding="utf-8")
)["vectors"]


def _canonical_for(case: dict):
    resultado = evaluated_resultado()
    p20 = dict(resultado.p20_financial_reconciliation)
    p20["event_attribution"] = case["event_attribution"]
    p20["totals"] = {**p20["totals"], "total": case["p20_total"]}
    resultado.p20_financial_reconciliation = p20
    return canonical(resultado, p17_cost_reconciliation=case["p17"])


@pytest.mark.parametrize(
    "case",
    [c for c in VECTORS if c["case"]["financeiro"]["status"] == "AVALIADO"],
    ids=lambda c: c["case_id"],
)
def test_production_matches_vector(case: dict) -> None:
    got = build_exact_activity_costs(_canonical_for(case["case"]))
    expected = case["expected"]
    if expected["status"] == "AVALIADO":
        assert got == expected
    else:
        assert got["status"] == expected["status"]
        assert [m["code"] for m in got["motivos"]] == [m["code"] for m in expected["motivos"]]
        assert set(got) == {"schema", "status", "motivos"}


def test_fixture_view_is_the_real_adapter_output() -> None:
    case = next(c for c in VECTORS if c["case_id"] == "fixture_real_adapter")
    got = build_exact_activity_costs(canonical(evaluated_resultado(), p17_cost_reconciliation=case["case"]["p17"]))
    assert got == case["expected"]


def test_not_evaluated_result_yields_no_number() -> None:
    got = build_exact_activity_costs(canonical(unknown_resultado()))
    assert got["status"] == "NOT_EVALUATED" and set(got) == {"schema", "status", "motivos"} and got["motivos"]


def test_p17_reasons_are_carried() -> None:
    p17 = {"status": "NOGO", "reasons": ["pool witness missing"], "activity_costs": []}
    got = build_exact_activity_costs(canonical(evaluated_resultado(), p17_cost_reconciliation=p17))
    assert got["motivos"][0]["code"] == "P17_NAO_RECONCILIADO"
    assert got["motivos"][0]["detail"] == ["pool witness missing"]
