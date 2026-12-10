"""Exact per-activity cost, derived on demand from P17 and the attributed P20 events (P23 N20, #256).

For each activity: the chain-owned contractual cost of P17 (active K and the allocated
standby/mobility, N4) plus the consumables the activity owns in the P20 event
attribution. Never persisted; no number unless the exact result is evaluated, P17 is
reconciled and the view closes exactly with the P20 totals.
"""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from typing import Any

from concilium.application.scheduling.exact_financial_view import AVALIADO, build_exact_financial_view

SCHEMA = "concilium.exact-activity-cost.v1"
EVALUATED = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
CONSUMABLES = ("MAT", "COMB")


def _map(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _read(source: Any, key: str) -> Any:
    if isinstance(source, Mapping):
        return source.get(key)
    return getattr(source, key, None)


def _q(value: Any) -> Fraction:
    return Fraction(str(value))


def _reason(code: str, message: str, detail: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "detail": detail}


def _not_evaluated(reasons: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": reasons}


def _incoherent(detail: str) -> dict[str, Any]:
    return _not_evaluated([
        _reason(
            "CUSTO_ATIVIDADE_INCOERENTE",
            "O custo por atividade não fecha com o P17 e os eventos do P20 (N20.3).",
            detail,
        )
    ])


def build_exact_activity_costs(canonical: Any) -> dict[str, Any]:
    """The exact per-activity cost view of ``canonical`` (model or JSON mapping), N20."""
    view = build_exact_financial_view(canonical)
    if view.get("status") != AVALIADO:
        return _not_evaluated([dict(r) for r in view.get("reasons") or []])
    p17 = _map(_read(canonical, "p17_cost_reconciliation"))
    activity_costs = p17.get("activity_costs")
    if p17.get("status") != "RECONCILED" or not isinstance(activity_costs, list):
        return _not_evaluated([
            _reason(
                "P17_NAO_RECONCILIADO",
                "A reconciliação P17 do custo contratual por atividade não está registrada como RECONCILED (N20.1).",
                list(p17.get("reasons") or []) or None,
            )
        ])
    p20 = _map(_read(_read(canonical, "resultado"), "p20_financial_reconciliation"))
    try:
        contractual: dict[str, tuple[Fraction, Fraction]] = {}
        for raw in activity_costs:
            row = _map(raw)
            activity = str(row["activity_id"])
            if activity in contractual:
                return _incoherent(f"atividade {activity} repetida no P17")
            active = _q(row["exact_p16_active_k"])
            allocated = _q(row["allocated_p16_standby_and_mobility"])
            if active < 0 or allocated < 0:
                return _incoherent(f"valor negativo no P17 para {activity}")
            contractual[activity] = (active, allocated)

        consumables: dict[str, dict[str, Fraction]] = {}
        instance_total = Fraction(0)
        outside = Fraction(0)
        for raw in p20.get("event_attribution") or []:
            event = _map(raw)
            amount = _q(event["amount"])
            if amount < 0:
                return _incoherent("evento com valor negativo")
            scope = event.get("owner_scope")
            if scope == "ACTIVITY":
                category = str(event["category"])
                if category not in CONSUMABLES:
                    return _incoherent(f"evento de atividade com categoria {category}")
                by_category = consumables.setdefault(str(event["activity_id"]), {})
                by_category[category] = by_category.get(category, Fraction(0)) + amount
            elif scope == "INSTANCE":
                instance_total += amount
            else:
                outside += amount
        if sum((a + b for a, b in contractual.values()), Fraction(0)) != instance_total:
            return _incoherent("a alocação do P17 não fecha com os eventos de instância")

        rows: list[dict[str, Any]] = []
        totals: list[Fraction] = []
        for activity in sorted(set(contractual) | set(consumables)):
            active, allocated = contractual.get(activity, (Fraction(0), Fraction(0)))
            owned = consumables.get(activity, {})
            total = active + allocated + sum(owned.values(), Fraction(0))
            totals.append(total)
            rows.append({
                "atividade": activity,
                "contratual_ativo": str(active),
                "standby_mobilizacao": str(allocated),
                "consumiveis": {c: str(owned[c]) for c in CONSUMABLES if c in owned},
                "total": str(total),
            })
        total_activities = sum(totals, Fraction(0))
        if total_activities + outside != _q(_map(p20.get("totals"))["total"]):
            return _incoherent("atividades + fora de atividades ≠ total do P20")
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return _incoherent(f"entrada inválida: {exc}")
    if total_activities == 0:
        return _not_evaluated([
            _reason("CUSTO_ATIVIDADES_ZERO", "O custo exato somado das atividades é zero (N20.3).")
        ])
    for row, total in zip(rows, totals, strict=True):
        row["participacao"] = str(total / total_activities)
    return {
        "schema": SCHEMA,
        "status": EVALUATED,
        "total_atividades": str(total_activities),
        "fora_de_atividades": str(outside),
        "total": str(total_activities + outside),
        "n_atividades": len(rows),
        "atividades": rows,
    }
