"""Independent goldens for N32 (#267): MCP simulation call -> N29 lever."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from tests.reference_formalism.mcp_simulation_reference import VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_mcp_simulation_v1.json"
BLOB_PINNED = "e088c837b0e0420f054e8ad632978ce6ed05f34e"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_mcp_simulation_goldens(case: dict) -> None:
    assert evaluate(deepcopy(case["case"])) == case["expected"]


def test_crew_factor_is_never_combined_with_the_journey() -> None:
    """N32.1: a crew factor other than 1 refuses the whole call, even with journey terms."""
    for case in goldens():
        params = case["case"]["parametros"]
        if case["case"]["tipo"] == "lever_adjust" and isinstance(params, dict) and params.get("fator_equipes", 1) != 1:
            assert case["expected"]["alavanca"] is None
