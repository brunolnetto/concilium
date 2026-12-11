"""Parity of production N31 (#263) with the independent oracle's vector."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_levers import candidatos, ranking_from
from tests.reference_formalism.levers_reference import candidates

VECTOR = Path(__file__).parents[4] / "tests/reference_formalism/vectors/economic_levers_v1.json"
CASES = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["case_id"])
def test_production_matches_the_oracle_vector(case: dict) -> None:
    assert ranking_from(deepcopy(case["case"])) == case["expected"]


@pytest.mark.parametrize("h", range(1, 25))
@pytest.mark.parametrize("d", range(1, 8))
def test_candidates_match_the_oracle_on_every_regime(h: int, d: int) -> None:
    project = {"horas_dia": h, "dias_semana": d}
    assert candidatos(project) == candidates(project)


def test_service_route_reads_the_current_version_and_never_estimates() -> None:
    from types import SimpleNamespace

    from concilium.application.services.concilium_service._artifacts_reference import _ArtifactsReferenceMixin

    calls: list[tuple[str, str]] = []
    pipeline = SimpleNamespace(evaluate_levers=lambda pid, v: calls.append((pid, v)) or {"status": "AVALIADO"})
    project = SimpleNamespace(current_version=lambda: "v3")
    host = _ArtifactsReferenceMixin()
    host._dependencies = SimpleNamespace(  # type: ignore[attr-defined]
        repository=SimpleNamespace(get_project=lambda pid: project), pipeline_service=pipeline)
    assert host.get_alavancas_exatas("p1") == {"version": "v3", "status": "AVALIADO"}
    assert host.get_alavancas_exatas("p1", "v1") == {"version": "v1", "status": "AVALIADO"}
    assert calls == [("p1", "v3"), ("p1", "v1")]
    project.current_version = lambda: None
    out = host.get_alavancas_exatas("p1")
    assert out["status"] == "NOT_EVALUATED" and out["motivos"][0]["code"] == "SEM_CANONICO"
