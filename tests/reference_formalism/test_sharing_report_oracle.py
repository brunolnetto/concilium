"""Independent goldens for N41 (#234): no sharing-opportunity report."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.sharing_report_reference import VERSION, SharingReportError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_sharing_report_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "0b2a57f745008512e1dd1d62a75e865bdd349a7e"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_sharing_report_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(SharingReportError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
