"""Independent goldens for N42 (#234): the MO roster does not rewrite the pool contract."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.roster_contract_reference import VERSION, RosterContractError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_roster_contract_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "c044f1597c2dec5039fa3f8635d145ef15493f24"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_roster_contract_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(RosterContractError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
