"""Independent goldens for N48 (#234): the real-roster cube carries no float money."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.roster_cube_reference import VERSION, RosterCubeError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_roster_cube_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "bad2ad4b701a472a78dd3d2209aa43179f637314"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_roster_cube_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(RosterCubeError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
