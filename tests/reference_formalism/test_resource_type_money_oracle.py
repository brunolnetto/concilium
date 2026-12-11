"""Independent goldens for N52 (#234): resource types and pools without float money."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.resource_type_money_reference import (
    DROPPED,
    VERSION,
    ResourceTypeMoneyError,
    evaluate,
)

PATH = Path(__file__).parent / "vectors" / "economic_resource_type_money_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "c044f1597c2dec5039fa3f8635d145ef15493f24"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_resource_type_money_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(ResourceTypeMoneyError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]


def test_vector_reads_every_model() -> None:
    models = {c["case"].get("model") for c in goldens() if c["case"]["kind"] == "read_record"}
    assert models == set(DROPPED)
