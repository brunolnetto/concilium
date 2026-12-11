"""Independent goldens for N35 (#234): Skill05 idle-versus-release on the declared P16 tariff."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.p16_idle_rule_reference import VERSION, IdleRuleError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_p16_idle_rule_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "0f3d837d6cc83a131294ecc05d06eccb1e58c420"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_p16_idle_rule_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(IdleRuleError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]


def test_vector_covers_keep_release_and_cap() -> None:
    outcomes = [c["expected"] for c in goldens() if "expected" in c]
    assert any(o["keep"] for o in outcomes)
    assert any(not o["keep"] for o in outcomes)
    assert any(o["standby"] == o["movement"] and o["keep"] for o in outcomes)
