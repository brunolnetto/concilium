"""Independent goldens for N54 (#234, D11): no dead money inputs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.dead_money_inputs_reference import VERSION, DeadMoneyInputsError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_dead_money_inputs_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "497a5020ab68be63678f48eceb9ae78ae95a945f"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_dead_money_inputs_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(DeadMoneyInputsError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
