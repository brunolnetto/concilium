"""Independent goldens for N36 (#234): legacy float money is not served by the documents."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.legacy_money_documents_reference import VERSION, DocumentsError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_legacy_money_documents_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "af12abcae894cce11a0b273eb54fe42b277d0de0"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_legacy_money_documents_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(DocumentsError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
