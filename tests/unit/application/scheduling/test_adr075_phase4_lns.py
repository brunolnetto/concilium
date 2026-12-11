"""ADR-075 Phase 4 — LNS Scheduler (Mode B), after #314 (P23 N55).

One λ₀-prioritised SSGS pass; no perpetuation-matching oracle and no R$ cost.
"""

from __future__ import annotations

import dataclasses

from concilium.application.scheduling.lns_scheduler import LnsScheduler, _lns_demand_at_offset
from concilium.application.scheduling.models import Activity, ActivityDAG, ResourcePool, ScheduleOutput


def _act(aid: str, dur: int, demand: int = 2) -> Activity:
    return Activity(activity_id=aid, description="", duration_weeks=dur, required_resources={"E": demand})


def _dag_chain(n: int, dur: int = 4) -> tuple[ActivityDAG, list[Activity]]:
    acts = [_act(f"A{i}", dur) for i in range(n)]
    prec = [(f"A{i}", f"A{i + 1}") for i in range(n - 1)]
    return ActivityDAG(activities=acts, precedence=prec), acts


def _pool(cap: int = 10) -> ResourcePool:
    return ResourcePool(resources={"E": cap})


class TestConstruction:
    def test_fields_carry_no_money_or_oracle(self):
        names = {f.name for f in dataclasses.fields(LnsScheduler)}
        assert names == {"deadline_multiplier", "initial_lambdas", "iteration_log"}

    def test_defaults(self):
        scheduler = LnsScheduler()
        assert scheduler.deadline_multiplier == 3.0 and scheduler.initial_lambdas is None


class TestSchedule:
    def test_returns_feasible_output(self):
        dag, _ = _dag_chain(3, dur=4)
        result = LnsScheduler().schedule(dag, _pool(10))
        assert isinstance(result, ScheduleOutput) and result.feasible and result.heuristic == "LNS"

    def test_fs_precedences_respected(self):
        dag, _ = _dag_chain(3, dur=4)
        sa = {a.activity_id: a for a in LnsScheduler().schedule(dag, _pool(10)).scheduled_activities}
        assert sa["A1"].start_week >= sa["A0"].start_week + 4
        assert sa["A2"].start_week >= sa["A1"].start_week + 4

    def test_resource_capacity_respected(self):
        acts = [_act(f"P{i}", 4, demand=4) for i in range(4)]
        result = LnsScheduler().schedule(ActivityDAG(activities=acts, precedence=[]), _pool(10))
        assert result.feasible
        usage: dict[int, int] = {}
        for sa in result.scheduled_activities:
            for t in range(sa.start_week, sa.end_week):
                usage[t] = usage.get(t, 0) + 4
        assert all(v <= 10 for v in usage.values())

    def test_single_pass_log_is_makespan_only(self):
        dag, _ = _dag_chain(2, dur=3)
        scheduler = LnsScheduler()
        result = scheduler.schedule(dag, _pool(10))
        assert scheduler.iteration_log == [
            {"k": 0, "C_total": float(result.makespan), "C_op": float(result.makespan)}
        ]

    def test_deadline_too_tight_is_infeasible(self):
        act = Activity(activity_id="X", description="", duration_weeks=100, required_resources={"E": 1})
        scheduler = LnsScheduler(deadline_multiplier=0.001)
        result = scheduler.schedule(ActivityDAG(activities=[act], precedence=[]), _pool(cap=1))
        assert not result.feasible and scheduler.iteration_log == []

    def test_empty_dag_is_infeasible(self):
        result = LnsScheduler().schedule(ActivityDAG(activities=[], precedence=[]), ResourcePool(resources={}))
        assert not result.feasible and result.makespan == 0

    def test_simple_dag_without_resources(self):
        dag = ActivityDAG([Activity("A", "A", 2, {}), Activity("B", "B", 3, {})], precedence=[("A", "B")])
        result = LnsScheduler().schedule(dag=dag, pool=ResourcePool(resources={}))
        assert result.feasible and result.makespan >= 5


class TestLambdaPrewarming:
    def test_penalised_follower_is_pushed_back(self):
        # Two independent activities competing for the whole pool: λ₀ on B puts A first.
        acts = [_act("A", 2, demand=10), _act("B", 2, demand=10)]
        dag = ActivityDAG(activities=acts, precedence=[])
        plain = {s.activity_id: s.start_week for s in LnsScheduler().schedule(dag, _pool(10)).scheduled_activities}
        warmed = LnsScheduler(initial_lambdas={("X", "A", "E"): 5.0}).schedule(dag, _pool(10))
        starts = {s.activity_id: s.start_week for s in warmed.scheduled_activities}
        assert plain == {"A": 0, "B": 2}
        assert starts == {"B": 0, "A": 2}

    def test_initial_lambdas_not_mutated(self):
        original = {("A0", "A1", "E"): 50.0}
        scheduler = LnsScheduler(initial_lambdas=dict(original))
        scheduler.schedule(_dag_chain(3)[0], _pool(10))
        assert scheduler.initial_lambdas == original

    def test_priority_penalties_sum_on_follower(self):
        lambdas = {("A0", "UNKNOWN", "E"): 1.5, ("A0", "A1", "E"): 2.0}
        penalties = LnsScheduler._compute_priority_penalties(lambdas, ["A0", "A1"])
        assert penalties == {"A0": 0.0, "A1": 2.0, "UNKNOWN": 1.5}


def test_demand_at_offset_follows_ramp_profile():
    act = Activity(activity_id="R", description="", duration_weeks=3, required_resources={"E": 10},
                   ramp_profile=[0.5, 1.0, 0.8])
    assert [_lns_demand_at_offset(act, k, "E", 10) for k in range(4)] == [5, 10, 8, 10]
