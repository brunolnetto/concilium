"""Independent goldens for N56 (#315): physical integrity of catalog compositions."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.composition_integrity_reference import (
    VERSION,
    CompositionIntegrityError,
    evaluate,
)

PATH = Path(__file__).parent / "vectors" / "economic_composition_integrity_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "a87e9d078d5b48fef565e557f03c3892057e7ddf"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_composition_integrity_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(CompositionIntegrityError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
