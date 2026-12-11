"""Independent goldens for N50 (#234): fuel consumption without money derivation, no P_canonico."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.fuel_consumption_reference import VERSION, FuelConsumptionError, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_fuel_consumption_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "bad2ad4b701a472a78dd3d2209aa43179f637314"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_fuel_consumption_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(FuelConsumptionError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]


def test_money_never_changes_the_consumption() -> None:
    # N50.1: the R$ decomposition and the diesel price are ignored inputs.
    for case in (c["case"] for c in goldens() if c["case"]["kind"] == "consumption"):
        rich = dict(case, decomposicao_equip={"custo_diesel_h": 999.0}, preco_diesel=1.0)
        poor = {k: v for k, v in case.items() if k not in ("decomposicao_equip", "preco_diesel")}
        assert evaluate(rich) == evaluate(poor) == evaluate(case)
