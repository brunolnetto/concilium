"""Independent goldens for N31 (#263): the ranked exact levers."""

from __future__ import annotations

import json
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.levers_reference import VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_levers_v1.json"
BLOB_PINNED = "07e505a2c01135ee8c5743799717287c857213e1"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_levers_goldens(case: dict) -> None:
    assert evaluate(deepcopy(case["case"])) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_ranking_is_gates_first_then_cost(case: dict) -> None:
    """N31.3 by substitution: no FAIL candidate precedes a PASS one, deltas are non-decreasing
    within each group, and the recommendation is the first PASS candidate with a cost cut."""
    ranked = case["expected"]["candidatos"]
    flags = [c["gates"] != "PASS" for c in ranked]
    assert flags == sorted(flags)
    for group in (False, True):
        keys = [(F(c["deltas"]["custo"]), c["ordem"]) for c in ranked if (c["gates"] != "PASS") == group]
        assert keys == sorted(keys)
    winners = [c for c in ranked if c["gates"] == "PASS" and F(c["deltas"]["custo"]) < 0]
    assert case["expected"]["recomendada"] == (winners[0] if winners else None)
    total = len(ranked) + len(case["expected"]["nao_avaliados"])
    assert total == len(case["case"]["resultados"])
