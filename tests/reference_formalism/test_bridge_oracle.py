"""Independent goldens for N28 (#226): the exact N1→N4 bridge."""

from __future__ import annotations

import json
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.bridge_reference import VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_bridge_v1.json"
BLOB_PINNED = "c044f1597c2dec5039fa3f8635d145ef15493f24"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_bridge_goldens(case: dict) -> None:
    assert evaluate(deepcopy(case["case"])) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_levels_telescope_from_catalog_to_cost(case: dict) -> None:
    """N28.2 by substitution: each level is the previous one plus its step; N1 is the catalog
    and N4 the exact cost, both summed from the raw items."""
    itens = case["case"]["itens"]
    niveis = {k: F(v) for k, v in case["expected"]["niveis"].items()}
    passos = [F(d["valor"]) for d in case["expected"]["degraus"]]
    assert niveis["N1"] == sum(F(i["catalogo"]) for i in itens)
    assert [niveis["N2"], niveis["N3"], niveis["N4"]] == [
        niveis["N1"] + sum(passos[:1]), niveis["N1"] + sum(passos[:2]), niveis["N1"] + sum(passos)
    ]
    assert niveis["N4"] == sum(F(i["custo"]) for i in itens)
    for degrau in case["expected"]["degraus"]:
        assert F(degrau["valor"]) == sum(F(v) for v in degrau["colunas"].values())
