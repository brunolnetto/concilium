"""Independent goldens for N38 (#234): result-workbook sheets without legacy team money."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.legacy_money_sheets_reference import VERSION, SheetsError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_legacy_money_sheets_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "07e505a2c01135ee8c5743799717287c857213e1"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_legacy_money_sheets_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(SheetsError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
