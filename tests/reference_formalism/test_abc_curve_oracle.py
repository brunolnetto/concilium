"""Independent goldens for N15 (#230): the exact ABC curve."""

from __future__ import annotations

import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.abc_curve_reference import VERSION, AbcError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_abc_curve_v1.json"
BLOB_PINNED = "32fe821e15ff2591f6a5abbe5b63a149656b53b6"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_abc_curve_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(AbcError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c.get("expected", {}).get("status") == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_evaluated_curve_invariants(case: dict) -> None:
    out = case["expected"]
    itens = out["itens"]
    assert [i["posicao"] for i in itens] == list(range(1, len(itens) + 1))
    values = [F(i["valor"]) for i in itens]
    assert values == sorted(values, reverse=True)
    if len(itens) == out["n_itens"]:
        assert F(itens[-1]["acumulada"]) == 1
        assert sum(values) == F(out["total_direto"])
    assert sum(F(out["classes"][c]["valor"]) for c in "ABC") == F(out["total_direto"])
