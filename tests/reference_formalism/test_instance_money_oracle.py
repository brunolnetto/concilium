"""Independent goldens for N39 (#234): no instance money nor causal partition in Skill 05."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.instance_money_reference import VERSION, InstanceMoneyError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_instance_money_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "a87e9d078d5b48fef565e557f03c3892057e7ddf"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_instance_money_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(InstanceMoneyError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
