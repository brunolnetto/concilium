"""ADR-075 Phase 4 — LNS Scheduler (Mode B: heuristic, n > 200).

One SSGS (Serial Schedule Generation Scheme) pass over the topological order,
re-ranked by the optional λ₀ pre-warming (ADR-079): activities that follow a
penalised pair are pushed back in the priority queue.

#314 (P23 N55): the perpetuation-matching oracle (ADR-075 §4.2) and its float R$
mobilisation cost are gone. Production always built it with no costs, so it never
matched a resource: C_mob was 0, no concurrent pair was ever reported, λ was never
updated past λ₀, and the second Lagrangian iteration always repeated the first
schedule (cycle exit). The single pass below is that behaviour, without the money.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from concilium.application.scheduling.models import (
    Activity,
    ActivityDAG,
    ResourcePool,
    ScheduledActivity,
    ScheduleError,
    ScheduleMetrics,
    ScheduleOutput,
)

_log = logging.getLogger(__name__)

# Horizon for schedule bound: 10 × sum of durations (generous)
_HORIZON_MULTIPLIER = 10


# ─────────────────────────────────────────────────────────────────────────────
# LNS Scheduler
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class LnsScheduler:
    """λ₀-prioritised SSGS scheduler for large instances (ADR-075 Mode B, P23 N55).

    Args:
        deadline_multiplier: Multiplier on the sum of durations for the deadline.
        initial_lambdas:     Optional λ₀ pre-warming (ADR-079), keyed by
                             (atividade_i, atividade_j, tipo_id).
    """

    deadline_multiplier: float = 3.0
    # ADR-079: optional λ₀ pre-warming (the ADR-078 report that fed it was removed, #234).
    initial_lambdas: dict[tuple[str, str, str], float] | None = None

    # ── state after the last schedule() call ──────────────────────────────────
    iteration_log: list[dict[str, Any]] = field(default_factory=list, init=False, repr=False)

    # ── public API ────────────────────────────────────────────────────────────

    def schedule(self, dag: ActivityDAG, pool: ResourcePool) -> ScheduleOutput:
        """Schedule every activity once, in λ₀-adjusted topological priority.

        Returns an infeasible empty output when there is no activity or when an
        activity does not fit before the deadline.
        """
        self.iteration_log = []

        acts = dag.activities
        if not acts:
            return self._empty_output()

        topo = dag.topological_order()
        act_map: dict[str, Activity] = {a.activity_id: a for a in acts}
        deadline = int(self.deadline_multiplier * sum(a.duration_weeks for a in acts)) + 1
        penalties = self._compute_priority_penalties(dict(self.initial_lambdas or {}), topo)
        sorted_topo = sorted(topo, key=lambda aid: penalties.get(aid, 0.0))
        try:
            output = self._ssgs(act_map, sorted_topo, dag, pool, deadline)
        except ScheduleError as exc:
            _log.warning("LnsScheduler: SSGS failed: %s", exc)
            return self._empty_output()
        self.iteration_log.append({"k": 0, "C_total": float(output.makespan), "C_op": float(output.makespan)})
        return output

    # ── inner SSGS ────────────────────────────────────────────────────────────

    def _ssgs(
        self,
        act_map: dict[str, Activity],
        sorted_order: list[str],
        dag: ActivityDAG,
        pool: ResourcePool,
        deadline: int,
    ) -> ScheduleOutput:
        """Lightweight Serial Schedule Generation Scheme.

        Schedules activities in `sorted_order` (already λ-adjusted priority).
        Respects FS precedences and resource capacities.
        Raises ScheduleError if deadline is exceeded.
        """
        resource_usage: dict[int, dict[str, int]] = {}
        scheduled: dict[str, ScheduledActivity] = {}
        earliest_start = _compute_earliest_starts(act_map, dag, dag.topological_order())

        import math as _math_lns

        for aid in sorted_order:
            a = act_map[aid]
            preds = dag.predecessors(aid)
            # ADR-081: threshold-based release
            pred_finish = max(
                (
                    scheduled[p].start_week + _math_lns.ceil(dag.get_threshold(p, aid) * act_map[p].duration_weeks)
                    for p in preds
                    if p in scheduled
                ),
                default=0,
            )
            t = max(earliest_start.get(aid, 0), pred_finish)
            t = self._find_start(a, t, resource_usage, pool, deadline)
            end = t + a.duration_weeks
            scheduled[aid] = ScheduledActivity(
                activity_id=aid,
                start_week=t,
                end_week=end,
                duration_weeks=a.duration_weeks,
                assigned_resources=dict(a.required_resources),
            )
            _book_resources(a, t, end, resource_usage)

        result_acts = list(scheduled.values())
        makespan_val = max(s.end_week for s in result_acts) if result_acts else 0
        metrics = _compute_lns_metrics(resource_usage, pool, makespan_val, deadline)
        return ScheduleOutput(
            scheduled_activities=result_acts,
            makespan=makespan_val,
            feasible=True,
            metrics=metrics,
            heuristic="LNS",
        )

    def _find_start(
        self,
        a: Activity,
        earliest: int,
        resource_usage: dict[int, dict[str, int]],
        pool: ResourcePool,
        deadline: int,
    ) -> int:
        t = earliest
        while t + a.duration_weeks <= deadline:
            if all(
                resource_usage.get(t + offset, {}).get(res, 0) + _lns_demand_at_offset(a, offset, res, qty)
                <= pool.resources.get(res, 0)
                for res, qty in a.required_resources.items()
                for offset in range(a.duration_weeks)
            ):
                return t
            t += 1
        raise ScheduleError(f"Activity '{a.activity_id}' cannot be scheduled within deadline {deadline}")

    # ── helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _compute_priority_penalties(
        lambdas: dict[tuple[str, str, str], float],
        topo: list[str],
    ) -> dict[str, float]:
        """Sum λ penalties per activity (activity j as follower in concurrent pair)."""
        penalties: dict[str, float] = {aid: 0.0 for aid in topo}
        for (_aid_i, aid_j, _res), lam in lambdas.items():
            penalties[aid_j] = penalties.get(aid_j, 0.0) + lam
        return penalties

    def _empty_output(self) -> ScheduleOutput:
        return ScheduleOutput(
            scheduled_activities=[],
            makespan=0,
            feasible=False,
            metrics=_compute_lns_metrics({}, ResourcePool(), 0, 0),
            heuristic="LNS",
        )


# ─────────────────────────────────────────────────────────────────────────────
# Module-level helpers
# ─────────────────────────────────────────────────────────────────────────────


def _compute_earliest_starts(
    act_map: dict[str, Activity],
    dag: ActivityDAG,
    topo: list[str],
) -> dict[str, int]:
    """ADR-081: forward pass usando completion_threshold_pct por aresta."""
    import math as _math

    es: dict[str, int] = {}
    for aid in topo:
        preds = dag.predecessors(aid)
        if preds:
            es[aid] = max(
                es.get(p, 0) + _math.ceil(dag.get_threshold(p, aid) * act_map[p].duration_weeks) for p in preds
            )
        else:
            es[aid] = 0
    return es


def _lns_demand_at_offset(a: Activity, offset: int, res: str, qty: int) -> int:
    """Ramp-aware demand for resource *res* at *offset* weeks into activity *a*.

    Mirrors scheduler._demand_at_offset() — NEP-047.
    When ramp_profile is absent, returns *qty* (flat demand).
    """
    if a.ramp_profile is None or offset >= len(a.ramp_profile):
        return qty
    return max(0, round(qty * a.ramp_profile[offset]))


def _book_resources(
    a: Activity,
    t_start: int,
    t_end: int,
    usage: dict[int, dict[str, int]],
) -> None:
    for offset, t in enumerate(range(t_start, t_end)):
        week = usage.setdefault(t, {})
        for res, qty in a.required_resources.items():
            demand = _lns_demand_at_offset(a, offset, res, qty)
            week[res] = week.get(res, 0) + demand


def _compute_lns_metrics(
    resource_usage: dict[int, dict[str, int]],
    pool: ResourcePool,
    makespan: int,
    deadline: int,
) -> ScheduleMetrics:
    """Compute real schedule metrics from resource_usage built during _ssgs().

    Mirrors SerialScheduler._compute_metrics() — leveling via CV, idle time,
    utilization average (NEP-046).
    """
    if not resource_usage or makespan == 0:
        return ScheduleMetrics(
            makespan=makespan,
            resource_leveling_score=1.0,
            idle_time=0,
            activity_fragmentation=0,
            critical_path_slack_min=float(max(0, deadline - makespan)),
            resource_utilization_avg=0.0,
        )

    total_capacity = sum(pool.resources.values()) or 1
    weekly_loads: list[float] = []
    for w in range(makespan):
        week_load = sum(resource_usage.get(w, {}).values())
        weekly_loads.append(week_load / total_capacity)

    avg = sum(weekly_loads) / len(weekly_loads)
    variance = sum((x - avg) ** 2 for x in weekly_loads) / len(weekly_loads)
    cv = variance**0.5 / max(avg, 1e-9)
    leveling_score = max(0.0, 1.0 - cv)
    idle_time = sum(1 for w in range(makespan) if not resource_usage.get(w))

    return ScheduleMetrics(
        makespan=makespan,
        resource_leveling_score=round(leveling_score, 4),
        idle_time=idle_time,
        activity_fragmentation=0,
        critical_path_slack_min=float(max(0, deadline - makespan)),
        resource_utilization_avg=round(avg, 4),
    )
