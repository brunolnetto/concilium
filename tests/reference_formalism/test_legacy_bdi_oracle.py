"""Independent goldens for N44 (#234): no float BDI resolution in Skill 06."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.legacy_bdi_reference import VERSION, LegacyBdiError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_legacy_bdi_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "a3f3b006d97ce6f722c4149482817dc8864ac03d"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_legacy_bdi_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(LegacyBdiError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
