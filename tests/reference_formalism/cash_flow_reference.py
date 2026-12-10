"""Independent oracle: the exact cash flow (N17, #231).

Written from the N17 text of P23_CERTIFICACAO_E_CUSTO_EXATO.md. Takes an N16 S-curve
(as produced by ``s_curve_reference.curve``) and the certified price. Stdlib only.
"""

from __future__ import annotations

from fractions import Fraction as F
from typing import Any

from tests.reference_formalism.s_curve_reference import period

VERSION = "formalism-cash-flow/1"
SCHEMA = "concilium.exact-cash-flow.v1"


def _next(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y + (m == 12):04d}-{1 if m == 12 else m + 1:02d}"


def flow(s_curve: dict[str, Any], price: Any) -> dict[str, Any]:
    if s_curve["status"] != "AVALIADO":
        return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": list(s_curve["motivos"])}
    if price is None or F(str(price)) <= 0:
        return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": [{"code": "PRECO_AUSENTE", "detail": price}]}
    m_total = F(str(price))
    expense: dict[str, F] = {}
    for week in s_curve["semanas"]:
        key = period(week["semana"], "mes")
        expense[key] = expense.get(key, F(0)) + F(week["custo"])
    months = [min(expense)]
    while months[-1] != max(expense):
        months.append(_next(months[-1]))
    n = len(months)
    installment = m_total / n
    months.append(_next(months[-1]))
    rows = []
    rec_acc = exp_acc = F(0)
    for k, month in enumerate(months, start=1):
        rec = F(0) if k == 1 else installment
        exp = expense.get(month, F(0)) if k <= n else F(0)
        rec_acc += rec
        exp_acc += exp
        rows.append({
            "mes": month,
            "receita": str(rec),
            "despesa": str(exp),
            "saldo": str(rec - exp),
            "receita_acumulada": str(rec_acc),
            "despesa_acumulada": str(exp_acc),
            "saldo_acumulado": str(rec_acc - exp_acc),
            "exposicao": str(exp_acc - rec_acc),
        })
    peak = max(F(r["exposicao"]) for r in rows)
    peak_month = next((r["mes"] for r in rows if F(r["exposicao"]) == peak), None) if peak > 0 else None
    return {
        "schema": SCHEMA,
        "status": "AVALIADO",
        "preco": str(m_total),
        "custo_total": s_curve["total"],
        "n_meses_execucao": n,
        "parcela": str(installment),
        "exposicao_maxima": str(max(peak, F(0))),
        "mes_exposicao_maxima": peak_month,
        "saldo_final": str(m_total - F(s_curve["total"])),
        "meses": rows,
    }


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    from tests.reference_formalism.s_curve_reference import curve

    return flow(curve(case), case.get("price"))
