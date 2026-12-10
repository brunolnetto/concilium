"""N21 (#228): the exact cost criticality and the Skill07 report match the independent oracle."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from concilium.application.scheduling.exact_cost_criticality import build_exact_cost_criticality, classify
from concilium.domain.models.canonical import EXACT_COST_CRITICALITY_SCHEMA, CostCriticalityResult

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_cost_criticality_v1.json").read_text(encoding="utf-8")
)["vectors"]
skill07 = importlib.import_module("concilium.application.skills.manifests.07-diagnostico-criticidade.skill")


@pytest.mark.parametrize("case", VECTORS, ids=lambda c: c["case_id"])
def test_production_matches_vector(case: dict) -> None:
    c = case["case"]
    got = build_exact_cost_criticality(c["custo"], c["timings"], c["D"], set(c["constrangidas"]))
    assert got == case["expected"]


def test_integer_thresholds_keep_the_legacy_class_boundaries() -> None:
    """The exact integer thresholds give the same classes as the legacy float ``ceil(n * 0.2)``."""
    import math

    for n in range(1, 501):
        for r in range(1, n + 1):
            legacy = (
                "A+" if r <= math.ceil(n * 0.2) else "A" if r <= math.ceil(n * 0.4)
                else "B" if r <= math.ceil(n * 0.7) else "C"
            )
            assert classify(r, n) == legacy, (n, r)


def test_skill07_report_carries_the_exact_classes(monkeypatch) -> None:
    case = next(c for c in VECTORS if c["case_id"] == "three_activities")["case"]
    monkeypatch.setattr(
        "concilium.application.scheduling.exact_activity_cost.build_exact_activity_costs", lambda _c: case["custo"]
    )
    canonical = SimpleNamespace(
        alocacoes=[SimpleNamespace(atividade_id="B", criticidade_recurso="CONSTRANGIDO")]
    )
    timings = {aid: {"duration": d} for aid, d in case["timings"].items()}
    report = skill07._build_cost_criticality_report(canonical, timings, case["D"])
    assert report.status == "AVALIADO" and report.schema_exato == EXACT_COST_CRITICALITY_SCHEMA
    assert [(p.atividade_id, p.classe, p.escore_exato, p.custo.valor_exato) for p in report.atividades] == [
        ("A", "A", "4/9", "11/20"), ("B", "A+", "43/72", "2/5"), ("C", "B", "7/72", "1/20")
    ]
    assert all(p.sensibilidade is None for p in report.atividades)


def test_skill07_without_exact_cost_classifies_nothing(monkeypatch) -> None:
    monkeypatch.setattr(
        "concilium.application.scheduling.exact_activity_cost.build_exact_activity_costs",
        lambda _c: {"status": "NOT_EVALUATED", "motivos": [{"code": "P17_NAO_RECONCILIADO", "detail": None}]},
    )
    report = skill07._build_cost_criticality_report(SimpleNamespace(alocacoes=[]), {"A": {"duration": 1}}, 1)
    assert report.status == "NOT_EVALUATED" and report.atividades == []
    assert [m["code"] for m in report.motivos] == ["P17_NAO_RECONCILIADO"]


def test_persisted_legacy_report_is_dropped_on_read() -> None:
    legacy = {
        "atividades": [{
            "atividade_id": "A",
            "custo": {"valor_raw": 0.7, "rank": 1, "percentil": 1.0},
            "duracao": {"valor_raw": 0.5, "rank": 1, "percentil": 1.0},
            "recurso": {"valor_raw": 0.0, "rank": 1, "percentil": 0.0},
            "sensibilidade": {"valor_raw": 0.01, "rank": 1, "percentil": 0.0},
            "pareto_frontier": True, "rank_lexicografico": 1, "classe": "A+", "interpretacao": "x",
        }],
        "n_pareto_frontier": 1, "n_atividades": 1,
    }
    report = CostCriticalityResult.model_validate(legacy)
    assert report.status == "NOT_EVALUATED" and report.atividades == []
    assert report.motivos[0]["code"] == "CRITICIDADE_LEGADA_DESCARTADA"
