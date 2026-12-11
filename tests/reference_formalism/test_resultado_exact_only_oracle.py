"""Independent goldens for N12 (#223): exact-only result, legacy analytics not evaluated."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.reference_formalism.resultado_exact_only_reference import (
    LEGACY_ANALYTICS,
    MONETARY_FACES,
    PHYSICAL_FACES,
    REBUILT_ANALYTICS,
    REBUILT_FACES,
    VERSION,
    ResultadoError,
    evaluate,
)

PATH = Path(__file__).parent / "vectors" / "economic_resultado_exact_only_v1.json"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == "83ee4e7992d7f68fe37f079997cceadd43aa61d0"
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_resultado_exact_only_goldens(case: dict) -> None:
    if "expected_error" in case:
        with pytest.raises(ResultadoError, match=case["expected_error"]):
            evaluate(case["case"])
    else:
        assert evaluate(case["case"]) == case["expected"]


def test_vector_covers_every_analytic_and_face() -> None:
    cases = [c["case"] for c in goldens()]
    assert {c["field"] for c in cases if c["kind"] == "read_analytic"} >= set(LEGACY_ANALYTICS) | set(REBUILT_ANALYTICS)
    faces = PHYSICAL_FACES | set(MONETARY_FACES) | set(REBUILT_FACES)
    assert {c["face"] for c in cases if c["kind"] == "cube_face"} >= faces
