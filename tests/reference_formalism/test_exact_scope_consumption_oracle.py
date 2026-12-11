"""Independent goldens for N57 (#288): consumables on the exact scope Q."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import pytest

from tests.reference_formalism.exact_scope_consumption_reference import VERSION, ExactScopeError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_exact_scope_consumption_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "a87e9d078d5b48fef565e557f03c3892057e7ddf"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_exact_scope_consumption_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(ExactScopeError, match=case["expected_error"]):
            evaluate(case["case"])
        return
    got = evaluate(case["case"])
    assert got == case["expected"]
    assert Fraction(got["delivered_total"]) == Fraction(case["case"]["scope"])


def test_start_shift_invariance() -> None:
    by_id = {c["case_id"]: c for c in goldens()}
    a, b = by_id["shift_invariance_a"]["expected"], by_id["shift_invariance_b"]["expected"]
    assert a["cost"] == b["cost"] == "3250000"
