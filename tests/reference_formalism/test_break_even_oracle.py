"""Independent goldens for N24 (#257): the exact per-item break-even."""

from __future__ import annotations

import json
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.break_even_reference import VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_break_even_v1.json"
BLOB_PINNED = "08fdca5cfd6b381d4289b60b6d1ebd9b3dcf9387"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_break_even_goldens(case: dict) -> None:
    assert evaluate(deepcopy(case["case"])) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_identities(case: dict) -> None:
    rows, totals = case["expected"]["itens"], case["expected"]["totais"]
    for r in rows:
        assert F(r["gap"]) == F(r["custo"]) - F(r["catalogo"])
        assert F(r["razao"]) * F(r["catalogo"]) == F(r["custo"])
        assert F(r["pu_operacional"]) * F(r["quantidade"]) == F(r["custo"])
    assert F(totals["gap"]) == sum(F(r["gap"]) for r in rows)
    assert case["expected"]["decomposicao"]["status"] == "NOT_EVALUATED"


def test_not_evaluated_carries_no_number() -> None:
    for case in goldens():
        if case["expected"]["status"] != "AVALIADO":
            assert set(case["expected"]) == {"schema", "status", "motivos"}
