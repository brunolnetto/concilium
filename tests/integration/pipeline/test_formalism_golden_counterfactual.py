"""P23 N30/N31 (#262, #263) acceptance on both golden RFPs: the exact counterfactual
evaluator and the ranked exact levers.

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

from concilium.presentation.mcp.tools.replan import simular_alavanca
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
        out["alavancas"] = pipeline.evaluate_levers(result["project_id"], result["version"])
        out["mcp"] = simular_alavanca(
            service._dependencies.repository.get_project(result["project_id"]), result["project_id"],
            "lever_adjust", {"fator_equipes": 1.0, "horas_dia": 9, "dias_semana": 6},
            service_factory=lambda: pipeline)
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


JOR = "jornada"
INI = "inicio"
# N31 ranking pinned from the golden runs: (lever, parameters, exact cost delta, scenario gates).
# The tiny deltas (single -28 days: -6.4e-9; sharing 7 days/week: +1.9e-10) are float residue the
# upstream skills carry into the exact ledgers; they are pinned as computed, not rounded (see #263).
RANKING = {
    "single_plant_sequence": (0, None, [
        (JOR, {"horas_dia": 9, "dias_semana": 6}, "-2165631600000041630295717/5000000000000000000"),
        (JOR, {"horas_dia": 8, "dias_semana": 7}, "-541407900000009310762467/1250000000000000000"),
        (INI, {"deslocamento_dias": -56}, "-394758400000053095033967/5000000000000000000"),
        (INI, {"deslocamento_dias": -91}, "-50729700000062936705207/5000000000000000000"),
        (INI, {"deslocamento_dias": -28}, "-31786153129/5000000000000000000"),
        (INI, {"deslocamento_dias": 28}, "1133545499999995087428137/5000000000000000000"),
        (INI, {"deslocamento_dias": 56}, "2216361299999996803834483/5000000000000000000"),
        (JOR, {"horas_dia": 7, "dias_semana": 6}, "2560389999999985251538193/5000000000000000000"),
        (INI, {"deslocamento_dias": 91}, "512077999999997186663373/1000000000000000000"),
        (JOR, {"horas_dia": 8, "dias_semana": 5}, "43819929000000213088355741/50000000000000000000"),
    ]),
    "sharing_theta_standby_remob": (None, "SEM_REDUCAO_COM_GATES", [
        (JOR, {"horas_dia": 9, "dias_semana": 6}, "0"),
        (INI, {"deslocamento_dias": 28}, "0"),
        (INI, {"deslocamento_dias": 56}, "0"),
        (INI, {"deslocamento_dias": 91}, "0"),
        (JOR, {"horas_dia": 8, "dias_semana": 7}, "2911613/15625000000000000"),
        (INI, {"deslocamento_dias": -28}, "1172744600000000364674287/5000000000000000000"),
        (JOR, {"horas_dia": 7, "dias_semana": 6}, "1516773299999999200029087/5000000000000000000"),
        (JOR, {"horas_dia": 8, "dias_semana": 5}, "1516773300000000015280727/5000000000000000000"),
        (INI, {"deslocamento_dias": -91}, "758386650000000070622339/2500000000000000000"),
        (INI, {"deslocamento_dias": -56}, "379193325000000130299923/1250000000000000000"),
    ]),
}


def test_ranked_levers_are_pinned(golden: dict[str, Any]) -> None:
    """N31 on the golden runs: every candidate is evaluated with gates PASS; single recommends
    +1 h/day (the largest exact cut), sharing has no cost cut at all."""
    out = golden["out"]["alavancas"]
    assert out["status"] == "AVALIADO", out.get("motivos")
    recomendada, motivo, ranking = RANKING[golden["name"]]
    got = [(c["alavanca"]["tipo"], c["alavanca"]["parametros"], c["deltas"]["custo"]) for c in out["candidatos"]]
    assert got == ranking
    assert all(c["gates"] == "PASS" for c in out["candidatos"]) and out["nao_avaliados"] == []
    assert (out["recomendada"] and out["recomendada"]["ordem"], out["motivo_sem_recomendacao"]) == (recomendada, motivo)
    assert out["base"] == golden["out"]["identidade"]["base"]


def test_mcp_simulation_reproduces_the_counterfactual(golden: dict[str, Any]) -> None:
    """N32: the diagnostico-pe app call (crew 1.0, 9 h, 6 d) is the jornada lever and returns
    exactly the N30 result pinned above; the current exact view rides along."""
    out = golden["out"]["mcp"]
    assert out["alavanca"] == {"tipo": "jornada", "parametros": {"horas_dia": 9, "dias_semana": 6}}
    assert out["contrafactual"] == golden["out"]["jornada"]
    assert out["financeiro_exato_atual"]["status"] == "AVALIADO"
