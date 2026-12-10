"""Exact cash flow, derived on demand from the exact S-curve and the certified price (P23 N17, #231).

Revenue rule (owner decision, 2026-12-10): equal monthly installments of the exact
certified price ``M`` with a one-month lag — nothing in the first execution month and
``M / n`` in each of the following ``n`` months, where ``n`` is the number of execution
months. Expense is the exact S-curve cost of each month. Never persisted; no number
unless the S-curve is evaluated and the price is recorded.
"""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from typing import Any

from concilium.application.scheduling.exact_s_curve import build_exact_s_curve

SCHEMA = "concilium.exact-cash-flow.v1"
EVALUATED = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"


def _read(source: Any, key: str) -> Any:
    if isinstance(source, Mapping):
        return source.get(key)
    return getattr(source, key, None)


def _month_after(month: str) -> str:
    year, mon = int(month[:4]), int(month[5:])
    return f"{year + 1:04d}-01" if mon == 12 else f"{year:04d}-{mon + 1:02d}"


def build_exact_cash_flow(canonical: Any) -> dict[str, Any]:
    """The exact cash flow of ``canonical`` (model or JSON mapping), N17."""
    from concilium.application.services.analytics.cube_projection_views import bucket_from_week_iso

    curva = build_exact_s_curve(canonical)
    if curva["status"] != EVALUATED:
        return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": list(curva["motivos"])}
    diagnostics = _read(_read(canonical, "resultado"), "pricing_diagnostics")
    raw_price = diagnostics.get("operational_price") if isinstance(diagnostics, Mapping) else None
    try:
        price = Fraction(str(raw_price)) if raw_price is not None else None
    except (ValueError, ZeroDivisionError):
        price = None
    if price is None or price <= 0:
        return {
            "schema": SCHEMA,
            "status": NOT_EVALUATED,
            "motivos": [
                {
                    "code": "PRECO_AUSENTE",
                    "message": "O resultado exato não registra um preço positivo (N17.1).",
                    "detail": None if raw_price is None else str(raw_price),
                }
            ],
        }
    expense: dict[str, Fraction] = {}
    for semana in curva["semanas"]:
        mes = bucket_from_week_iso(semana["semana"], "mes")
        expense[mes] = expense.get(mes, Fraction(0)) + Fraction(semana["custo"])
    months = [min(expense)]
    while months[-1] != max(expense):
        months.append(_month_after(months[-1]))
    n = len(months)
    installment = price / n
    rows: list[dict[str, Any]] = []
    received = spent = Fraction(0)
    for position, month in enumerate([*months, _month_after(months[-1])], start=1):
        revenue = Fraction(0) if position == 1 else installment
        cost = expense.get(month, Fraction(0)) if position <= n else Fraction(0)
        received += revenue
        spent += cost
        rows.append({
            "mes": month,
            "receita": str(revenue),
            "despesa": str(cost),
            "saldo": str(revenue - cost),
            "receita_acumulada": str(received),
            "despesa_acumulada": str(spent),
            "saldo_acumulado": str(received - spent),
            "exposicao": str(spent - received),
        })
    peak = max(Fraction(r["exposicao"]) for r in rows)
    peak_month = next(r["mes"] for r in rows if Fraction(r["exposicao"]) == peak) if peak > 0 else None
    return {
        "schema": SCHEMA,
        "status": EVALUATED,
        "preco": str(price),
        "custo_total": curva["total"],
        "n_meses_execucao": n,
        "parcela": str(installment),
        "exposicao_maxima": str(max(peak, Fraction(0))),
        "mes_exposicao_maxima": peak_month,
        "saldo_final": str(price - Fraction(curva["total"])),
        "meses": rows,
    }


__all__ = ["SCHEMA", "build_exact_cash_flow"]
