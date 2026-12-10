"""Independent oracle: the exact cost S-curve (N16, #231).

Written from the N16 text of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production
code. Stdlib only; exact rationals as canonical strings.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from fractions import Fraction as F
from typing import Any

VERSION = "formalism-s-curve/1"
SCHEMA = "concilium.exact-s-curve.v1"
WEEK = re.compile(r"^(\d{4})-W(\d{2})$")
GRANULARITIES = ("semana", "mes", "bimestre", "trimestre", "semestre", "ano")


class SCurveError(ValueError):
    """Input outside the N16 contract."""


def _monday(week: str) -> date | None:
    m = WEEK.match(week)
    if not m:
        return None
    try:
        return date.fromisocalendar(int(m.group(1)), int(m.group(2)), 1)
    except ValueError:
        return None


def _label(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y:04d}-W{w:02d}"


def period(week: str, granularity: str) -> str:
    """N16.4: the period containing the ISO Monday of ``week``."""
    if granularity == "semana":
        return week
    d = _monday(week)
    assert d is not None
    if granularity == "mes":
        return f"{d.year:04d}-{d.month:02d}"
    if granularity == "bimestre":
        return f"{d.year:04d}-B{(d.month - 1) // 2 + 1}"
    if granularity == "trimestre":
        return f"{d.year:04d}-T{(d.month - 1) // 3 + 1}"
    if granularity == "semestre":
        return f"{d.year:04d}-S{(d.month - 1) // 6 + 1}"
    if granularity == "ano":
        return f"{d.year:04d}"
    raise SCurveError("invalid granularity")


def _ne(code: str, detail: Any = None) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": [{"code": code, "detail": detail}]}


def curve(case: dict[str, Any]) -> dict[str, Any]:
    fin = case["financeiro"]
    if fin.get("status") != "AVALIADO":
        return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": list(fin.get("motivos") or [])}
    balances = case.get("weekly_balances")
    if not isinstance(balances, list):
        return _ne("SALDOS_SEMANAIS_AUSENTES")
    weeks: dict[date, dict[str, F]] = {}
    for b in balances:
        d = _monday(str(b["week"]))
        if d is None or d in weeks:
            return _ne("CURVA_S_INCOERENTE", f"week {b['week']}")
        weeks[d] = {"direto": F(b["contractual_k"]) + F(b["consumable_v"]), "indireto": F(b["indirect"])}
    cats: dict[date, dict[str, F]] = {}
    for c in case.get("weekly_category_balances") or []:
        d = _monday(str(c["week"]))
        if d is None or d not in weeks:
            return _ne("CURVA_S_INCOERENTE", f"category week {c['week']}")
        cats.setdefault(d, {})
        cats[d][c["category"]] = cats[d].get(c["category"], F(0)) + F(c["amount"])
    for d, w in weeks.items():
        if sum(cats.get(d, {}).values(), F(0)) != w["direto"] + w["indireto"]:
            return _ne("CURVA_S_INCOERENTE", f"categories of {_label(d)}")
    direct = sum((w["direto"] for w in weeks.values()), F(0))
    total = sum((w["direto"] + w["indireto"] for w in weeks.values()), F(0))
    if direct != F(str(case["direct_cost"])) or total != F(str(case["total_cost"])):
        return _ne("CURVA_S_INCOERENTE", "totals")
    if total == 0:
        return _ne("CUSTO_TOTAL_ZERO")
    rows: list[dict[str, Any]] = []
    cumulative = F(0)
    d, last = min(weeks), max(weeks)
    while d <= last:
        w = weeks.get(d, {"direto": F(0), "indireto": F(0)})
        cost = w["direto"] + w["indireto"]
        cumulative += cost
        rows.append({
            "semana": _label(d),
            "direto": str(w["direto"]),
            "indireto": str(w["indireto"]),
            "custo": str(cost),
            "por_categoria": {k: str(v) for k, v in sorted(cats.get(d, {}).items())},
            "acumulado": str(cumulative),
            "pct_acumulado": str(cumulative / total),
        })
        d += timedelta(days=7)
    return {
        "schema": SCHEMA,
        "status": "AVALIADO",
        "total_direto": str(direct),
        "total_indireto": str(total - direct),
        "total": str(total),
        "n_semanas": len(rows),
        "semanas": rows,
    }


def face(out: dict[str, Any], granularity: str, top_n: int) -> list[dict[str, Any]]:
    """N16.4: weekly rows grouped into periods."""
    if granularity not in GRANULARITIES:
        raise SCurveError("invalid granularity")
    if out["status"] != "AVALIADO":
        return []
    grouped: dict[str, dict[str, Any]] = {}
    for row in out["semanas"]:
        key = period(row["semana"], granularity)
        g = grouped.setdefault(key, {"periodo": key, "custo": F(0)})
        g["custo"] += F(row["custo"])
        g["acumulado"] = row["acumulado"]
        g["pct_acumulado"] = row["pct_acumulado"]
    return [{**g, "custo": str(g["custo"])} for g in grouped.values()][:top_n]


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    out = curve(case)
    if "granularidade" in case:
        return {"curva": out, "face": face(out, case["granularidade"], case.get("top_n", 300))}
    return out
