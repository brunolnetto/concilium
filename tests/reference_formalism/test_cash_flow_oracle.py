"""Independent goldens for N17 (#231): the exact cash flow."""

from __future__ import annotations

import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.cash_flow_reference import VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_cash_flow_v1.json"
BLOB_PINNED = "43f67b2ecc4369eea408ccf06965b9515f1d8658"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_cash_flow_goldens(case: dict) -> None:
    assert evaluate(case["case"]) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_evaluated_flow_invariants(case: dict) -> None:
    out = case["expected"]
    months = out["meses"]
    n = out["n_meses_execucao"]
    assert len(months) == n + 1
    assert F(months[0]["receita"]) == 0 and all(F(m["receita"]) == F(out["parcela"]) for m in months[1:])
    assert sum(F(m["receita"]) for m in months) == F(out["preco"])
    assert sum(F(m["despesa"]) for m in months) == F(out["custo_total"]) and F(months[-1]["despesa"]) == 0
    assert F(months[-1]["saldo_acumulado"]) == F(out["saldo_final"])
    for m in months:
        assert F(m["exposicao"]) == -F(m["saldo_acumulado"])
