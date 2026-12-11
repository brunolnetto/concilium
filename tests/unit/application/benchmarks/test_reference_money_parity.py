"""Parity: benchmark references, loader and analyses against the N51 goldens (P23, #234)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_resultado_pairs
from concilium.application.benchmarks.inference import BenchmarkInferenceService
from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader
from concilium.application.benchmarks.spec.spec_loader._project_spec import ProjectSpec
from tests.reference_formalism.reference_money_reference import strip

ROOT = Path(__file__).resolve().parents[4]
VECTOR = ROOT / "tests/reference_formalism/vectors/economic_reference_money_v1.json"
REFERENCES = sorted((ROOT / "benchmarks/data").glob("*/referencia.json"))


def _cases(kind: str) -> list[dict]:
    # Error cases are oracle-only input checks.
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


@pytest.mark.parametrize("path", REFERENCES, ids=lambda p: p.parent.name)
def test_committed_reference_carries_no_float_money(path: Path) -> None:
    reference = json.loads(path.read_text(encoding="utf-8"))
    assert strip(reference) == reference


def test_references_found() -> None:
    assert len(REFERENCES) >= 10, "no benchmark reference found: check would be vacuous"


@pytest.mark.parametrize("case", _cases("projection"), ids=lambda c: c["case_id"])
def test_inference_projection(case: dict) -> None:
    projection, trace = BenchmarkInferenceService._extract_reference_projection(case["case"]["reference"])
    assert projection == case["expected"]
    assert [t.rule_id for t in trace] == (["INF-BENCH-102"] if case["expected"] is not None else [])


@pytest.mark.parametrize("case", _cases("resultado_pairs"), ids=lambda c: c["case_id"])
def test_stage_diff_pairs(case: dict) -> None:
    assert [list(p) for p in _normalize_resultado_pairs(case["case"]["resultado"])] == case["expected"]


@pytest.mark.parametrize("case", _cases("strip"), ids=lambda c: c["case_id"])
def test_loader_injects_no_reference_money(case: dict, tmp_path: Path) -> None:
    reference = case["case"]["reference"]
    if "spec" not in reference:
        pytest.skip("v1 GOLDEN-like record: the loader path is covered by the v2 case")
    spec = BenchmarkSpecLoader(ROOT / "config").load_from_dict(reference, tmp_path / "X" / "referencia.json")
    assert not hasattr(spec, "inputs_indiretos")
    assert "inputs_indiretos" not in ProjectSpec.__dataclass_fields__
    for skill in ("06-resultado-financeiro", "06-consolidar"):
        assert skill not in spec.extra_inputs
    assert "05-equipes-e-alocacao" not in spec.extra_inputs or "planejamento_ref" not in spec.extra_inputs[
        "05-equipes-e-alocacao"
    ]
