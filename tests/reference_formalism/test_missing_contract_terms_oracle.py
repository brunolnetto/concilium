"""Independent goldens for #224 (N8 → N11.1): the declared contract term at fault per resource."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.not_evaluated_reason_reference import (
    CONTRACT_TERMS_VERSION,
    REQUIRED_TERMS,
    missing_contract_terms,
)

PATH = Path(__file__).parent / "vectors" / "economic_missing_contract_terms_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == CONTRACT_TERMS_VERSION
    assert doc["formalism"]["baseline_blob"] == "0fa24c6d50d1f2584f167066b421351fb44ed56b"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_missing_contract_terms_goldens(case: dict) -> None:
    assert missing_contract_terms(case["case"]) == case["expected"]


def test_every_required_term_is_reported_when_nothing_is_declared() -> None:
    assert missing_contract_terms({"declared": False}) == list(REQUIRED_TERMS)
