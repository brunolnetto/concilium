"""Independent goldens for N26 (#259): exact break-even backtracking."""

from __future__ import annotations

import json
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.break_even_backtracking_reference import VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_break_even_backtracking_v1.json"
BLOB_PINNED = "2124424c830233bfe6ff4bb236bbb0d231c0fb3a"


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
def test_inverses_close_the_gap_exactly(case: dict) -> None:
    """Roundtrip of N26.2/N26.3 by substitution, independent of the oracle's own check."""
    envs = {e["item"]: e for e in case["case"]["envelope_itens"]}
    q = {e["item"]: F(e["Q"]) for e in case["case"]["eap"]}
    for row in case["expected"]["itens"]:
        env = envs[row["item"]]
        gamma, cat_v = F(env["taxa_contratual_horaria"]), F(env["consumivel"])
        cat = F(env["total"])
        c_i = cat + F(row["gap"])
        assert q[row["item"]] * gamma / F(row["rho_estrela"]) + cat_v == c_i
        assert F(row["fator_rho"]) < 1
        if row["viavel"]:
            assert F(row["frente_semanas_estrela"]) < F(row["frente_semanas"])
