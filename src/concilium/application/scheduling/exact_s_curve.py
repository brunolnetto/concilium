"""Exact cost S-curve, derived on demand from the exact P20 weekly balances (P23 N16, #231).

Each ISO week from the first to the last recorded balance carries its exact direct
(contractual + consumable) and indirect cost, its per-category detail and the exact
cumulative cost and share. The curve is never persisted and shows no number unless
the exact result is evaluated and the weekly balances reproduce the recorded direct
and total cost.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, timedelta
from fractions import Fraction
from typing import TYPE_CHECKING, Any

from concilium.application.scheduling.exact_financial_view import AVALIADO, build_exact_financial_view

if TYPE_CHECKING:
    from concilium.application.services.analytics.cube_projection_views import FaceGranularity

SCHEMA = "concilium.exact-s-curve.v1"
EVALUATED = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
_WEEK = re.compile(r"^(\d{4})-W(\d{2})$")


def _map(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _read(source: Any, key: str) -> Any:
    if isinstance(source, Mapping):
        return source.get(key)
    return getattr(source, key, None)


def _reason(code: str, message: str, detail: str | None = None) -> dict[str, Any]:
    return {"code": code, "message": message, "detail": detail}


def _not_evaluated(reasons: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": reasons}


def _incoherent(detail: str) -> dict[str, Any]:
    return _not_evaluated([
        _reason("CURVA_S_INCOERENTE", "Os saldos semanais do P20 não reproduzem o custo registrado (N16.2).", detail)
    ])


def _iso_monday(week: Any) -> date | None:
    match = _WEEK.match(str(week))
    if match is None:
        return None
    try:
        return date.fromisocalendar(int(match.group(1)), int(match.group(2)), 1)
    except ValueError:
        return None


def _week_label(monday: date) -> str:
    year, week, _ = monday.isocalendar()
    return f"{year:04d}-W{week:02d}"


def _q(value: Any) -> Fraction:
    return Fraction(str(value))


def build_exact_s_curve(canonical: Any) -> dict[str, Any]:
    """The exact cost S-curve of ``canonical`` (model or JSON mapping), N16."""
    view = build_exact_financial_view(canonical)
    if view.get("status") != AVALIADO:
        return _not_evaluated([dict(r) for r in view.get("reasons") or []])
    resultado = _read(canonical, "resultado")
    p20 = _map(_read(resultado, "p20_financial_reconciliation"))
    balances = p20.get("weekly_balances")
    if not isinstance(balances, list):
        return _not_evaluated([
            _reason("SALDOS_SEMANAIS_AUSENTES", "O resultado exato não registra os saldos semanais do P20 (N16.1).")
        ])
    try:
        weeks: dict[date, tuple[Fraction, Fraction]] = {}
        for raw in balances:
            b = _map(raw)
            monday = _iso_monday(b.get("week"))
            if monday is None or monday in weeks:
                return _incoherent(f"semana inválida ou repetida: {b.get('week')}")
            weeks[monday] = (_q(b["contractual_k"]) + _q(b["consumable_v"]), _q(b["indirect"]))
        categories: dict[date, dict[str, Fraction]] = {}
        for raw in p20.get("weekly_category_balances") or []:
            c = _map(raw)
            monday = _iso_monday(c.get("week"))
            if monday is None or monday not in weeks:
                return _incoherent(f"categoria em semana sem saldo: {c.get('week')}")
            per_week = categories.setdefault(monday, {})
            per_week[str(c["category"])] = per_week.get(str(c["category"]), Fraction(0)) + _q(c["amount"])
        diagnostics = _map(_read(resultado, "pricing_diagnostics"))
        direct_cost, total_cost = _q(diagnostics["direct_cost"]), _q(diagnostics["total_cost"])
    except (KeyError, ValueError, TypeError, ZeroDivisionError) as exc:
        return _incoherent(f"saldo ilegível: {exc}")
    for monday, (direct, indirect) in weeks.items():
        if sum(categories.get(monday, {}).values(), Fraction(0)) != direct + indirect:
            return _incoherent(f"categorias de {_week_label(monday)} não somam o custo da semana")
    total_direct = sum((d for d, _ in weeks.values()), Fraction(0))
    total = sum((d + i for d, i in weeks.values()), Fraction(0))
    if total_direct != direct_cost or total != total_cost:
        return _incoherent(f"direto {total_direct} vs {direct_cost}; total {total} vs {total_cost}")
    if total == 0:
        return _not_evaluated([_reason("CUSTO_TOTAL_ZERO", "Custo total zero: não há curva S (N16.1).")])
    rows: list[dict[str, Any]] = []
    cumulative = Fraction(0)
    monday, last = min(weeks), max(weeks)
    while monday <= last:
        direct, indirect = weeks.get(monday, (Fraction(0), Fraction(0)))
        cumulative += direct + indirect
        rows.append({
            "semana": _week_label(monday),
            "direto": str(direct),
            "indireto": str(indirect),
            "custo": str(direct + indirect),
            "por_categoria": {k: str(v) for k, v in sorted(categories.get(monday, {}).items())},
            "acumulado": str(cumulative),
            "pct_acumulado": str(cumulative / total),
        })
        monday += timedelta(days=7)
    return {
        "schema": SCHEMA,
        "status": EVALUATED,
        "total_direto": str(total_direct),
        "total_indireto": str(total - total_direct),
        "total": str(total),
        "n_semanas": len(rows),
        "semanas": rows,
    }


def group_s_curve(curve: Mapping[str, Any], granularidade: FaceGranularity, top_n: int) -> list[dict[str, Any]]:
    """N16.4: weekly rows of an evaluated curve grouped into periods (first ``top_n``)."""
    from concilium.application.services.analytics.cube_projection_views import bucket_from_week_iso

    if curve.get("status") != EVALUATED:
        return []
    grouped: dict[str, dict[str, Any]] = {}
    for row in curve["semanas"]:
        key = bucket_from_week_iso(row["semana"], granularidade)
        g = grouped.setdefault(key, {"periodo": key, "custo": Fraction(0)})
        g["custo"] += Fraction(row["custo"])
        g["acumulado"] = row["acumulado"]
        g["pct_acumulado"] = row["pct_acumulado"]
    return [{**g, "custo": str(g["custo"])} for g in grouped.values()][:top_n]


__all__ = ["SCHEMA", "build_exact_s_curve", "group_s_curve"]
