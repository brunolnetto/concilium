"""Independent goldens for N22 (#255): the persisted per-item catalog envelope."""

from __future__ import annotations

import json
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.catalog_envelope_items_reference import VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_catalog_envelope_items_v1.json"
BLOB_PINNED = "efd9073b33f3dcb780a411c28f0f1386e4e4d528"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_catalog_envelope_items_goldens(case: dict) -> None:
    assert evaluate(deepcopy(case["case"])) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_evaluated_items_close_with_the_benchmark(case: dict) -> None:
    items = case["expected"]["itens"]
    assert sum(F(i["total"]) for i in items) == F(case["case"]["catalog_benchmark"])
    assert all(F(i["contratual"]) + F(i["consumivel"]) == F(i["total"]) for i in items)


def test_not_evaluated_carries_no_number() -> None:
    for case in goldens():
        if case["expected"]["status"] != "AVALIADO":
            assert set(case["expected"]) == {"schema", "status", "motivos"}
