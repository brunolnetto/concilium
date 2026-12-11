"""Independent goldens for N37 (#234): schedule-compression money on the declared P16 tariff."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.compression_money_reference import VERSION, CompressionMoneyError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_compression_money_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "cb0a6f1bb5c37cafb7a3d5a215409dff484a5d3d"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_compression_money_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(CompressionMoneyError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
