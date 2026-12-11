"""Independent goldens for N40 (#234): no idle bridge without a declared P16 tariff."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.p16_no_tariff_reference import VERSION, NoTariffError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_p16_no_tariff_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "91fdd47c4eb7c04a83036aa2fa8111fa18ff04e3"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_p16_no_tariff_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(NoTariffError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]
