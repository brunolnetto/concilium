"""Independent goldens for N13 (#223 slice C): catalog prices only without BDI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.catalog_sem_bdi_reference import VERSION, CatalogError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_catalog_sem_bdi_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "925bcc30d4879301d7188d1cd1c30ab681f15928"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_catalog_sem_bdi_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(CatalogError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]


def test_vector_covers_every_kind() -> None:
    kinds = {c["case"]["kind"] for c in goldens()}
    assert kinds == {"catalog_item", "read_planejamento", "read_canonical_keys", "apply_override"}


def test_no_expected_output_carries_a_with_bdi_price() -> None:
    blob = json.dumps([c.get("expected") for c in goldens()])
    assert "com_bdi" not in blob
    assert '"bdi"' not in blob
