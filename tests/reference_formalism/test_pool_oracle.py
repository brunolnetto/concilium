"""Independent goldens for N19 (#232): the exact pool decomposition."""

from __future__ import annotations

import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.pool_reference import STATE_ORDER, VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_pool_v1.json"
BLOB_PINNED = "eeab0ca834c76078c2a550f03cb704b610215c21"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_pool_goldens(case: dict) -> None:
    assert evaluate(case["case"]) == case["expected"]


def _pool(case: dict) -> dict:
    return case["expected"].get("pool", case["expected"])


@pytest.mark.parametrize("case", [c for c in goldens() if _pool(c)["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_evaluated_pool_invariants(case: dict) -> None:
    pool = _pool(case)
    insts = pool["instancias"]
    assert len(insts) == pool["n_instancias"]
    assert sum(F(i["total"]) for i in insts) == F(pool["total_pool"])
    assert sum(F(pool["por_estado"][s]) for s in STATE_ORDER) == F(pool["total_pool"])
    assert sum(F(r["valor"]) for r in pool["por_estado_categoria"]) == F(pool["total_pool"])
    for i in insts:
        assert sum(F(v) for v in i["por_estado"].values()) == F(i["total"])
