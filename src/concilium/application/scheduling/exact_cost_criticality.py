"""Exact cost criticality of the activities (P23 N21, #228).

Classifies the activities A+/A/B/C from the exact per-activity cost share (N20) and the
physical duration and resource dimensions of the schedule, with the renormalized weights
5/9, 5/18, 1/6 (the margin-sensitivity dimension was removed: no exact labour share per
activity). No legacy team cost is read; without the exact cost view nothing is classified.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from fractions import Fraction
from typing import Any

from concilium.domain.models.canonical import EXACT_COST_CRITICALITY_SCHEMA as SCHEMA

EVALUATED = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
WEIGHTS: dict[str, Fraction] = {"custo": Fraction(5, 9), "duracao": Fraction(5, 18), "recurso": Fraction(1, 6)}


def _ceil_div(numerator: int, denominator: int) -> int:
    return -(-numerator // denominator)


def classify(rank: int, n: int) -> str:
    """N21.3: class of the lexicographic rank ``rank`` among ``n`` activities (exact integers)."""
    if rank <= _ceil_div(n, 5):
        return "A+"
    if rank <= _ceil_div(2 * n, 5):
        return "A"
    if rank <= _ceil_div(7 * n, 10):
        return "B"
    return "C"


def _dimension(values: list[Fraction]) -> list[dict[str, Any]]:
    n = len(values)
    ascending = sorted(values)
    order = sorted(range(n), key=lambda i: (-values[i], i))
    rank = {idx: pos + 1 for pos, idx in enumerate(order)}
    return [
        {"valor": str(v), "rank": rank[i], "percentil": str(Fraction(ascending.index(v), max(n - 1, 1)))}
        for i, v in enumerate(values)
    ]


def build_exact_cost_criticality(
    activity_costs: Mapping[str, Any],
    durations: Mapping[str, int],
    total_periods: int,
    constrained: Collection[str],
) -> dict[str, Any]:
    """N21 from the N20 view, the activity durations in periods, the project duration and the
    activities whose allocation is ``CONSTRANGIDO``."""
    if activity_costs.get("status") != EVALUATED:
        return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": list(activity_costs.get("motivos") or [])}
    rows_in = sorted(activity_costs["atividades"], key=lambda row: str(row["atividade"]))
    ids = [str(row["atividade"]) for row in rows_in]
    dims: dict[str, list[Fraction]] = {
        "custo": [Fraction(str(row["participacao"])) for row in rows_in],
        "duracao": [
            Fraction(int(durations.get(i, 0)), total_periods) if total_periods > 0 else Fraction(0) for i in ids
        ],
        "recurso": [Fraction(1) if i in constrained else Fraction(0) for i in ids],
    }
    n = len(ids)
    scores = [sum((WEIGHTS[d] * dims[d][k] for d in WEIGHTS), Fraction(0)) for k in range(n)]
    lex_order = sorted(range(n), key=lambda k: (-scores[k], ids[k]))
    lex_rank = {k: pos + 1 for pos, k in enumerate(lex_order)}
    per_dimension = {d: _dimension(values) for d, values in dims.items()}
    rows: list[dict[str, Any]] = []
    for k, activity in enumerate(ids):
        rank = lex_rank[k]
        rows.append({
            "atividade": activity,
            **{d: per_dimension[d][k] for d in WEIGHTS},
            "escore": str(scores[k]),
            "rank_lexicografico": rank,
            "classe": classify(rank, n),
            "pareto_frontier": rank <= _ceil_div(n, 5),
        })
    return {
        "schema": SCHEMA,
        "status": EVALUATED,
        "n_atividades": n,
        "n_pareto_frontier": sum(1 for row in rows if row["pareto_frontier"]),
        "atividades": rows,
    }
