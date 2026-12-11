"""Independent goldens for N34 (#234): float team-cost fields dropped on read."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.team_cost_fields_reference import (
    DROPPED,
    VERSION,
    TeamCostFieldsError,
    evaluate,
)

PATH = Path(__file__).parent / "vectors" / "economic_team_cost_fields_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "711d4e5131b4356b4eaca51399b7bc38f923dba8"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_team_cost_fields_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(TeamCostFieldsError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]


def test_vector_covers_every_model() -> None:
    cases = [c["case"] for c in goldens() if "expected" in c]
    assert {c["model"] for c in cases} >= set(DROPPED)
