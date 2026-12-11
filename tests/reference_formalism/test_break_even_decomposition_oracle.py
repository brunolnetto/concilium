"""Independent goldens for N25 (#258): the exact decomposition of the break-even gap."""

from __future__ import annotations

import json
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.break_even_decomposition_reference import ORDEM, VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_break_even_decomposition_v1.json"
BLOB_PINNED = "5b65e38638e04b71c7b2c28cd03a4272df2f6957"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_break_even_decomposition_goldens(case: dict) -> None:
    assert evaluate(deepcopy(case["case"])) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_columns_sum_to_the_gap(case: dict) -> None:
    """Telescoping identity of N25.3: the columns of each item sum to C_i - C^cat_i."""
    custo = {a["atividade"]: F(a["total"]) for a in case["case"]["custo"]["atividades"]}
    pai = {a["atividade"]: a["eap_item_id"] for a in case["case"]["atividades"]}
    for row in case["expected"]["itens"]:
        env = next(e for e in case["case"]["envelope_itens"] if e["item"] == row["item"])
        c_i = sum(v for a, v in custo.items() if pai.get(a, a) == row["item"])
        assert sum(F(row[k]) for k in ORDEM) == c_i - F(env["total"])

