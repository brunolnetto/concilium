"""Independent oracle for P23 N55 (#314): the LNS as one λ₀-prioritised SSGS pass, no money.

Written from the clause text only; stdlib only, nothing imported from ``concilium``.
"""

from __future__ import annotations

from fractions import Fraction
from math import ceil, floor
from typing import Any

VERSION = "formalism-lns-schedule/1"


class LnsScheduleError(ValueError):
    """Input outside the N55 contract."""


def _topological(ids: list[str], edges: list[tuple[str, str]]) -> list[str]:
    indeg = {i: 0 for i in ids}
    for _, s in edges:
        indeg[s] += 1
    queue = [i for i in ids if indeg[i] == 0]
    order: list[str] = []
    while queue:
        node = queue.pop(0)
        order.append(node)
        for p, s in edges:
            if p == node:
                indeg[s] -= 1
                if indeg[s] == 0:
                    queue.append(s)
    if len(order) != len(ids):
        raise LnsScheduleError("cycle")
    return order


def schedule(case: dict[str, Any]) -> dict[str, Any]:
    acts = {a["id"]: a for a in case["activities"]}
    ids = [a["id"] for a in case["activities"]]
    if not ids:
        return {"feasible": False, "makespan": 0, "starts": {}}
    edges = [(e["from"], e["to"]) for e in case.get("precedence", [])]
    theta = {(e["from"], e["to"]): Fraction(e.get("threshold", "1")) for e in case.get("precedence", [])}
    lag = {k: ceil(v * acts[k[0]]["duration"]) for k, v in theta.items()}
    topo = _topological(ids, edges)
    penalty: dict[str, Fraction] = {}
    for key, value in case.get("lambdas", []):
        penalty[key[1]] = penalty.get(key[1], Fraction(0)) + Fraction(value)
    order = sorted(topo, key=lambda i: penalty.get(i, Fraction(0)))
    es: dict[str, int] = {}
    for i in topo:
        preds = [p for p, s in edges if s == i]
        es[i] = max((es[p] + lag[(p, i)] for p in preds), default=0)
    deadline = floor(Fraction(case.get("deadline_multiplier", "3")) * sum(a["duration"] for a in acts.values())) + 1
    capacity = case["capacity"]
    usage: dict[int, dict[str, int]] = {}
    starts: dict[str, int] = {}

    def demand(a: dict[str, Any], k: int, q: int) -> int:
        ramp = a.get("ramp")
        return q if not ramp or k >= len(ramp) else max(0, round(q * ramp[k]))

    for i in order:
        a = acts[i]
        t = max([es[i]] + [starts[p] + lag[(p, i)] for p, s in edges if s == i and p in starts])
        while True:
            if t + a["duration"] > deadline:
                return {"feasible": False, "makespan": 0, "starts": {}}
            if all(usage.get(t + k, {}).get(r, 0) + demand(a, k, q) <= capacity.get(r, 0)
                   for r, q in a["demand"].items() for k in range(a["duration"])):
                break
            t += 1
        starts[i] = t
        for k in range(a["duration"]):
            week = usage.setdefault(t + k, {})
            for r, q in a["demand"].items():
                week[r] = week.get(r, 0) + demand(a, k, q)
    makespan = max(starts[i] + acts[i]["duration"] for i in ids)
    return {"feasible": True, "makespan": makespan, "starts": starts}


def evaluate(case: dict[str, Any]) -> Any:
    if case.get("kind") != "lns_schedule":
        raise LnsScheduleError(f"unknown case kind {case.get('kind')!r}")
    return schedule(case)
