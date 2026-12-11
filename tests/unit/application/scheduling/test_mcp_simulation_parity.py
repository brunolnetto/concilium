"""Parity of production N32 (#267) with the independent oracle's vector."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_counterfactual import alavanca_da_simulacao

VECTOR = Path(__file__).parents[4] / "tests/reference_formalism/vectors/economic_mcp_simulation_v1.json"


@pytest.mark.parametrize("case", json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"], ids=lambda c: c["case_id"])
def test_production_matches_the_oracle_vector(case: dict) -> None:
    call = deepcopy(case["case"])
    assert alavanca_da_simulacao(call["tipo"], call["parametros"]) == case["expected"]
