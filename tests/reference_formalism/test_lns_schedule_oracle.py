"""Independent goldens for N55 (#314): the LNS as one λ0-prioritised SSGS pass."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.lns_schedule_reference import VERSION, LnsScheduleError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_lns_schedule_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "cb0a6f1bb5c37cafb7a3d5a215409dff484a5d3d"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_lns_schedule_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(LnsScheduleError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
