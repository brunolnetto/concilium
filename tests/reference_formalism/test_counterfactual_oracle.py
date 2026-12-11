"""Independent goldens for N30 (#262): the exact counterfactual evaluator."""

from __future__ import annotations

import json
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.counterfactual_reference import VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_counterfactual_v1.json"
BLOB_PINNED = "13abe7e568de6b4c93bdfe36902e9ac02f05e941"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_counterfactual_goldens(case: dict) -> None:
    assert evaluate(deepcopy(case["case"])) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_deltas_are_scenario_minus_identity(case: dict) -> None:
    """N30.6 by substitution: each delta is the scenario fact minus the identity fact, and the item
    cost deltas sum to the delta of the N24 total."""
    out = case["expected"]
    base, after, deltas = out["base"], out["cenario"], out["deltas"]
    assert F(deltas["custo"]) == F(after["custo"]["total"]) - F(base["custo"]["total"])
    assert F(deltas["preco"]) == F(after["preco"]) - F(base["preco"])
    assert F(deltas["catalogo"]) == F(after["catalogo"]) - F(base["catalogo"])
    assert sum(F(d["custo"]) for d in deltas["itens"]) == (
        F(case["case"]["cenario"]["pe"]["totais"]["custo"]) - F(case["case"]["identidade"]["pe"]["totais"]["custo"]))
    assert out["meta"]["atende_alvo"] == (after["gates"] == "PASS" and F(deltas["custo"]) < 0)


def test_identity_gives_zero_deltas() -> None:
    case = next(c for c in goldens() if c["case_id"] == "identity_zero_deltas")
    deltas = case["expected"]["deltas"]
    assert {deltas["custo"], deltas["preco"], deltas["catalogo"]} == {"0"}
    assert all(d["custo"] == d["catalogo"] == "0" for d in deltas["itens"])


def test_not_evaluated_publishes_no_number() -> None:
    for case in goldens():
        out = case["expected"]
        if out["status"] != "AVALIADO":
            assert set(out) == {"schema", "status", "alavanca", "motivos"} and out["motivos"]
