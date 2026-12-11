"""Independent goldens for N21 (#228): the exact cost criticality."""

from __future__ import annotations

import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.cost_criticality_reference import VERSION, WEIGHTS, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_cost_criticality_v1.json"
BLOB_PINNED = "0f3d837d6cc83a131294ecc05d06eccb1e58c420"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_cost_criticality_goldens(case: dict) -> None:
    assert evaluate(case["case"]) == case["expected"]


def test_weights_are_the_renormalized_legacy_weights() -> None:
    assert sum(WEIGHTS.values()) == 1
    legacy = {"custo": F(50, 100), "duracao": F(25, 100), "recurso": F(15, 100)}
    assert all(WEIGHTS[d] == legacy[d] / sum(legacy.values()) for d in WEIGHTS)


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_ranks_are_a_permutation(case: dict) -> None:
    rows = case["expected"]["atividades"]
    assert sorted(r["rank_lexicografico"] for r in rows) == list(range(1, len(rows) + 1))
    for row in rows:
        assert F(row["escore"]) == sum(WEIGHTS[d] * F(row[d]["valor"]) for d in WEIGHTS)
