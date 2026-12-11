"""Independent goldens for N18 (#232): the exact analytics cube."""

from __future__ import annotations

import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.cube_reference import VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_cube_v1.json"
BLOB_PINNED = "711d4e5131b4356b4eaca51399b7bc38f923dba8"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_cube_goldens(case: dict) -> None:
    assert evaluate(case["case"]) == case["expected"]


def _cube(case: dict) -> dict:
    return case["expected"].get("cubo", case["expected"])


@pytest.mark.parametrize("case", [c for c in goldens() if _cube(c)["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_evaluated_cube_invariants(case: dict) -> None:
    cube = _cube(case)
    cells = cube["celulas"]
    assert len(cells) == cube["n_celulas"]
    assert sum(F(c["componentes"]["custo"]) for c in cells) == F(cube["total_custo"])
    assert sum(F(c["preco"]) for c in cells) == F(cube["total_preco"])
    for c in cells:
        assert sum(F(v) for v in c["componentes"].values()) == F(c["preco"])
