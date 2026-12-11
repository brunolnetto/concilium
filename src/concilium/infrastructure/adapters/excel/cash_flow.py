from __future__ import annotations

from concilium.domain.models.canonical import CanonicalModel

from .helpers import _week_to_month


def _next_month(ym: tuple[int, int]) -> tuple[int, int]:
    """Retorna o mês seguinte ao dado."""
    year, month = ym
    return (year + 1, 1) if month == 12 else (year, month + 1)




def _monthly_qty_by_item(
    canonical: CanonicalModel,
    project_months: list[tuple[int, int]],
) -> dict[str, dict[tuple[int, int], float]]:
    """Para cada activity_id, qtd executada por mês."""
    result: dict[str, dict[tuple[int, int], float]] = {}
    if not canonical.cronograma:
        return result
    for act in canonical.cronograma.scheduled_activities:
        per_month: dict[tuple[int, int], float] = {ym: 0.0 for ym in project_months}
        for week_key, dist in act.distribuicao_semanal.items():
            ym = _week_to_month(week_key)
            if ym in per_month:
                per_month[ym] += getattr(dist, "qtd_executada", 0.0)
        result[act.activity_id] = per_month
    return result
