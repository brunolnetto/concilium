"""Independent goldens for N53 (#234): the physical planning record."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.planning_record_reference import VERSION, PlanningRecordError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_planning_record_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "cb0a6f1bb5c37cafb7a3d5a215409dff484a5d3d"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_planning_record_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(PlanningRecordError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]


def test_vector_covers_every_kind_and_outcome() -> None:
    cases = [c for c in goldens() if "expected" in c]
    assert {c["case"]["kind"] for c in cases} == {"read_record", "plan_item", "report_row"}
    codes = {code for c in cases if c["case"]["kind"] == "plan_item" for code in c["expected"]["codes"]}
    assert codes == {
        "VAL-PLAN-OVR-IGNORADO", "VAL-CPU-SINTETICO", "VAL-EAP-01",
        "VAL-PLAN-PROD-REF-01", "VAL-PLAN-PROD-REF-02", "VAL-PLAN-PROD-HORARIO",
    }
