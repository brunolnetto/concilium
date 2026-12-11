"""Independent goldens for N49 (#234): direct teams without float money."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.team_money_reference import DROPPED, VERSION, TeamMoneyError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_team_money_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "a87e9d078d5b48fef565e557f03c3892057e7ddf"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_team_money_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(TeamMoneyError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]


def test_vector_reads_every_model() -> None:
    models = {c["case"].get("model") for c in goldens() if c["case"]["kind"] == "read_record"}
    assert models == set(DROPPED)
