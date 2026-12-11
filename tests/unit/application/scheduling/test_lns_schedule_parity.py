"""Parity: the production LNS against the N55 oracle (P23, #314)."""

from __future__ import annotations

import dataclasses
import importlib.util
import json
import random
from pathlib import Path

import pytest

from concilium.application.scheduling import selector
from concilium.application.scheduling.lns_scheduler import LnsScheduler
from concilium.application.scheduling.models import Activity, ActivityDAG, ResourcePool
from tests.reference_formalism.lns_schedule_reference import evaluate

VECTOR = Path(__file__).resolve().parents[4] / "tests/reference_formalism/vectors/economic_lns_schedule_v1.json"


def _cases() -> list[dict]:
    return [c for c in json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"] if "expected" in c]


def _run(case: dict) -> dict:
    acts = [
        Activity(activity_id=a["id"], description="", duration_weeks=a["duration"],
                 required_resources=dict(a["demand"]), ramp_profile=a.get("ramp"))
        for a in case["activities"]
    ]
    prec = [(e["from"], e["to"]) for e in case.get("precedence", [])]
    thresholds = {(e["from"], e["to"]): float(e["threshold"]) for e in case.get("precedence", []) if "threshold" in e}
    dag = ActivityDAG(activities=acts, precedence=prec, thresholds=thresholds)
    lambdas = {tuple(k): float(v) for k, v in case.get("lambdas", [])} or None
    kwargs = {"initial_lambdas": lambdas}
    if "deadline_multiplier" in case:
        kwargs["deadline_multiplier"] = float(case["deadline_multiplier"])
    out = LnsScheduler(**kwargs).schedule(dag, ResourcePool(resources=dict(case["capacity"])))
    starts = {s.activity_id: s.start_week for s in out.scheduled_activities} if out.feasible else {}
    return {"feasible": out.feasible, "makespan": out.makespan if out.feasible else 0, "starts": starts}


@pytest.mark.parametrize("case", _cases(), ids=lambda c: c["case_id"])
def test_vector(case: dict) -> None:
    assert _run(case["case"]) == case["expected"]


def _random_case(seed: int) -> dict:
    rng = random.Random(seed)
    n = rng.randint(1, 18)
    acts = []
    for i in range(n):
        demand = {r: rng.randint(1, 5) for r in rng.sample(["E", "F", "G"], rng.randint(0, 3))}
        duration = rng.randint(1, 7)
        act = {"id": f"A{i}", "duration": duration, "demand": demand}
        if rng.random() < 0.3:
            act["ramp"] = [rng.choice([0.25, 0.5, 1.0]) for _ in range(duration)]
        acts.append(act)
    prec = []
    for j in range(n):
        for i in range(j):
            if rng.random() < 0.15:
                edge = {"from": f"A{i}", "to": f"A{j}"}
                if rng.random() < 0.3:
                    edge["threshold"] = rng.choice(["0.5", "0.75"])
                prec.append(edge)
    lambdas = [[[f"A{rng.randrange(n)}", f"A{rng.randrange(n)}", "E"], str(rng.randint(1, 9))]
               for _ in range(rng.randint(0, 4))]
    return {"kind": "lns_schedule", "activities": acts, "precedence": prec, "lambdas": lambdas,
            "capacity": {"E": rng.randint(3, 8), "F": rng.randint(3, 8), "G": rng.randint(3, 8)}}


@pytest.mark.parametrize("seed", range(80))
def test_random_instances_match_the_oracle(seed: int) -> None:
    case = _random_case(seed)
    assert _run(case) == evaluate(case)


def test_no_money_and_no_matching_oracle() -> None:
    fields = {f.name for f in dataclasses.fields(LnsScheduler)}
    assert fields == {"deadline_multiplier", "initial_lambdas", "iteration_log"}
    assert importlib.util.find_spec("concilium.domain.services.planning.matching_oracle") is None
    import concilium.domain.models.analytics.optimization as optimization

    assert not hasattr(optimization, "PerpetuationSolution") and not hasattr(optimization, "ActivityPlan")
    assert "MatchingOracle" not in Path(selector.__file__).read_text(encoding="utf-8")
