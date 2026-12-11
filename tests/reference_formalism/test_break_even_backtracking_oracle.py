"""Independent goldens for N26 (#259, #281): exact break-even backtracking."""

from __future__ import annotations

import json
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.break_even_backtracking_reference import VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_break_even_backtracking_v2.json"
BLOB_PINNED = "5dcd30913555cbb4592addb599b3c681de85c46c"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_break_even_backtracking_goldens(case: dict) -> None:
    assert evaluate(deepcopy(case["case"])) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_front_weeks_inverse_closes_the_gap_exactly(case: dict) -> None:
    """Roundtrip of N26.3 by substitution, independent of the oracle's own check; no rho* (N26.2)."""
    envs = {e["item"]: e for e in case["case"]["envelope_itens"]}
    for row in case["expected"]["itens"]:
        assert not {"rho", "rho_estrela", "fator_rho"} & set(row)
        cat = F(envs[row["item"]]["total"])
        c_i = cat + F(row["gap"])
        t = F(row["tarifa_efetiva"])
        w = F(row["frente_semanas"])
        fixo = c_i - t * w  # allocation + consumables of the item
        if row["viavel"]:
            ws = F(row["frente_semanas_estrela"])
            assert fixo + t * ws == cat
            assert ws < w
        else:
            assert row["frente_semanas_estrela"] is None
            assert fixo > cat
