"""Parity of production N26 (#259, #281) with the independent oracle's vector."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_break_even import break_even_from
from concilium.application.scheduling.exact_break_even_backtracking import backtracking_from

VECTOR = Path(__file__).parents[4] / "tests/reference_formalism/vectors/economic_break_even_backtracking_v2.json"


@pytest.mark.parametrize("case", json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"], ids=lambda c: c["case_id"])
def test_production_matches_the_oracle_vector(case: dict) -> None:
    c = deepcopy(case["case"])
    envelope = {"status": "AVALIADO", "itens": [{"item": e["item"], "total": e["total"]} for e in c["envelope_itens"]]}
    # N24 needs Q only for the unit price; the gap (all N26 reads) does not depend on it.
    pe = break_even_from(c["custo"], envelope, [{**e, "Q": "1"} for e in c["eap"]], c["atividades"])
    got = backtracking_from(pe, c["custo"], c["cronograma"], c["eap"], c["atividades"])
    assert got == case["expected"]
