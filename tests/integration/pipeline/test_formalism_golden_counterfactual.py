"""P23 N30 (#262) acceptance on both golden RFPs: the exact counterfactual evaluator.

The identity re-runs to exactly zero deltas, the journey and start-window levers give pinned
exact deltas, the scenario catalog envelope is the independent oracle's C^cat for the changed
regime, and the evaluation writes nothing to the project. All runs are ``slow``.
"""

from __future__ import annotations

import hashlib
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from tests.support.golden_pipeline import climate_snapshot, oracle_c_cat_envelope, pinned_climate, run, scenario

pytestmark = pytest.mark.slow

GOLDEN = ("single_plant_sequence", "sharing_theta_standby_remob")

# Pinned from the golden runs: exact cost delta in R$ and the scenario's P21 gates.
# single: 9 h/day takes each 13-week activity to 11 weeks (−433,126.32); the 91-day shift moves
# both activities into a later climate window (+512,078.00). sharing: its 2-week activities stay at 2
# weeks under both levers (the schedule is in whole weeks), so the exact effect is zero.
PINNED = {
    ("single_plant_sequence", "jornada"): ("-2165631600000041630295717/5000000000000000000", "PASS"),
    ("single_plant_sequence", "inicio"): ("512077999999997186663373/1000000000000000000", "PASS"),
    ("sharing_theta_standby_remob", "jornada"): ("0", "PASS"),
    ("sharing_theta_standby_remob", "inicio"): ("0", "PASS"),
}
LEVERS = {
    "jornada": {"tipo": "jornada", "parametros": {"horas_dia": 9}},
    "inicio": {"tipo": "inicio", "parametros": {"deslocamento_dias": 91}},
}


def _digest(root: Path) -> dict[str, str]:
    files = sorted(p for p in root.rglob("*") if p.is_file())
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


@pytest.fixture(scope="module", params=GOLDEN)
def golden(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    root = tmp_path_factory.mktemp(request.param)
    spec = scenario(request.param)
    result, service = run(root, spec)
    pipeline = service._dependencies.pipeline_service
    project_root = root / "projetos"
    before = _digest(project_root)
    with pinned_climate(climate_snapshot(spec)) as calls:
        out = {name: pipeline.evaluate_counterfactual(result["project_id"], result["version"], lever)
               for name, lever in LEVERS.items()}
        out["identidade"] = pipeline.evaluate_counterfactual(
            result["project_id"], result["version"], {"tipo": "inicio", "parametros": {"deslocamento_dias": 0}})
    assert not calls, "the counterfactual consulted the climate source"
    return {"spec": spec, "name": request.param, "out": out, "unchanged": _digest(project_root) == before}


def test_evaluation_persists_nothing(golden: dict[str, Any]) -> None:
    assert golden["unchanged"]


def test_identity_gives_exactly_zero_deltas(golden: dict[str, Any]) -> None:
    out = golden["out"]["identidade"]
    assert out["status"] == "AVALIADO", out.get("motivos")
    assert out["base"] == out["cenario"]
    assert {out["deltas"]["custo"], out["deltas"]["preco"], out["deltas"]["catalogo"]} == {"0"}
    assert out["meta"] == {"gates_pass": True, "reduz_custo": False, "atende_alvo": False}
    assert out["declaracao_p21"] == "religada"


@pytest.mark.parametrize("lever", sorted(LEVERS))
def test_lever_deltas_are_pinned(golden: dict[str, Any], lever: str) -> None:
    out = golden["out"][lever]
    assert out["status"] == "AVALIADO", out.get("motivos")
    delta, gates = PINNED[(golden["name"], lever)]
    assert (out["deltas"]["custo"], out["cenario"]["gates"]) == (delta, gates)
    antes = sum(Fraction(i["custo"]) for i in out["base"]["itens"])
    depois = sum(Fraction(i["custo"]) for i in out["cenario"]["itens"])
    assert sum(Fraction(d["custo"]) for d in out["deltas"]["itens"]) == depois - antes


def test_journey_scenario_catalog_is_the_oracle_envelope(golden: dict[str, Any]) -> None:
    """N30.4: the catalog is unchanged, but its envelope follows the regime: the scenario C^cat is
    the independent oracle's envelope with 9 h/day."""
    spec = golden["spec"]
    changed = {**spec, "dates": {**spec["dates"], "horas_dia": 9}}
    out = golden["out"]["jornada"]
    assert Fraction(out["base"]["catalogo"]) == Fraction(oracle_c_cat_envelope(spec)["total"])
    assert Fraction(out["cenario"]["catalogo"]) == Fraction(oracle_c_cat_envelope(changed)["total"])


def test_start_shift_leaves_the_catalog_envelope_unchanged(golden: dict[str, Any]) -> None:
    out = golden["out"]["inicio"]
    assert out["deltas"]["catalogo"] == "0"
    assert out["projeto_cenario"]["data_inicio"] != golden["spec"]["dates"]["data_inicio"]
