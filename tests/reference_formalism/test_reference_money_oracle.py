"""Independent goldens for N51 (#234): benchmark references without float money."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.reference_money_reference import VERSION, ReferenceMoneyError, evaluate, strip

PATH = Path(__file__).parent / "vectors" / "economic_reference_money_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "497a5020ab68be63678f48eceb9ae78ae95a945f"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_reference_money_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(ReferenceMoneyError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]


def test_strip_is_idempotent_and_keeps_the_totals() -> None:
    for case in (c["case"] for c in goldens() if c["case"]["kind"] == "strip" and "expected" in c):
        once = strip(case["reference"])
        assert strip(once) == once
        totals = (case["reference"].get("resultado") or {}).get("benchmark_confronto_referencia")
        assert (once.get("resultado") or {}).get("benchmark_confronto_referencia") == totals
