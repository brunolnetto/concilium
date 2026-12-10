"""Independent goldens for N14 (#233): the exact BDI memorial."""

from __future__ import annotations

import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.bdi_memorial_reference import CATEGORIES, VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_bdi_memorial_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "627dce43411039fc09c64aeb1774203175e92d57"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_bdi_memorial_goldens(case: dict) -> None:
    assert evaluate(case["case"]) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_evaluated_memorial_reproduces_the_price(case: dict) -> None:
    out = case["expected"]
    assert [row["categoria"] for row in out["categorias"]] == list(CATEGORIES)
    for row in out["categorias"]:
        assert F(row["preco"]) == F(row["custo"]) * (1 + F(row["bdi"]))
    assert sum(F(row["preco"]) for row in out["categorias"]) == F(out["total"]["preco"])


def test_not_evaluated_memorial_carries_no_number() -> None:
    for case in goldens():
        out = case["expected"]
        if out["status"] != "AVALIADO":
            assert set(out) == {"schema", "status", "motivos"}
            assert out["motivos"]
