"""Independent goldens for N20 (#256): the exact per-activity cost view."""

from __future__ import annotations

import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.activity_cost_view_reference import VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_activity_cost_v1.json"
BLOB_PINNED = "36d18f4e487debbb1680e02f8f3b246cf7787789"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_activity_cost_goldens(case: dict) -> None:
    assert evaluate(case["case"]) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_evaluated_view_invariants(case: dict) -> None:
    view = case["expected"]
    rows = view["atividades"]
    assert sum(F(r["total"]) for r in rows) == F(view["total_atividades"])
    assert sum(F(r["participacao"]) for r in rows) == 1
    total = F(view["total_atividades"]) + F(view["fora_de_atividades"])
    assert total == F(view["total"]) == F(case["case"]["p20_total"])
    for r in rows:
        parts = F(r["contratual_ativo"]) + F(r["standby_mobilizacao"]) + sum(F(v) for v in r["consumiveis"].values())
        assert parts == F(r["total"])
