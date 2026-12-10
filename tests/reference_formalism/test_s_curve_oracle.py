"""Independent goldens for N16 (#231): the exact cost S-curve."""

from __future__ import annotations

import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.s_curve_reference import VERSION, evaluate, period

PATH = Path(__file__).parent / "vectors" / "economic_s_curve_v1.json"
BLOB_PINNED = "b8b73251636f5e8a6eaae1461e37ff7883f4c6d8"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_s_curve_goldens(case: dict) -> None:
    assert evaluate(case["case"]) == case["expected"]


def _curve(case: dict) -> dict:
    return case["expected"].get("curva", case["expected"])


@pytest.mark.parametrize("case", [c for c in goldens() if _curve(c)["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_evaluated_curve_invariants(case: dict) -> None:
    out = _curve(case)
    weeks = out["semanas"]
    assert len(weeks) == out["n_semanas"]
    assert F(weeks[-1]["acumulado"]) == F(out["total"]) and F(weeks[-1]["pct_acumulado"]) == 1
    cumulative = [F(w["acumulado"]) for w in weeks]
    assert cumulative == sorted(cumulative)
    assert sum(F(w["custo"]) for w in weeks) == F(out["total"])
    assert F(out["total_direto"]) + F(out["total_indireto"]) == F(out["total"])
    for w in weeks:
        assert F(w["direto"]) + F(w["indireto"]) == F(w["custo"])


def test_period_uses_the_iso_monday() -> None:
    assert period("2026-W01", "mes") == "2025-12"  # Monday 2025-12-29
    assert period("2026-W53", "ano") == "2026"  # Monday 2026-12-28
    assert period("2026-W27", "semestre") == "2026-S1"  # Monday 2026-06-29
