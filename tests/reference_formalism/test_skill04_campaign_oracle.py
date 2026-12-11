"""Independent goldens for N47 (#234): no money-driven campaign analysis in Skill 04."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.skill04_campaign_reference import VERSION, Skill04CampaignError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_skill04_campaign_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "e8d0872006fb2adaeb5770b853f468648709159d"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_skill04_campaign_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(Skill04CampaignError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
