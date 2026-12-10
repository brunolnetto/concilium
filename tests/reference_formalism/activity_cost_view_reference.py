"""Independent oracle: the exact per-activity cost view (N20, #256).

Written from the N20 text of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production
code. Stdlib only; exact rationals as canonical strings.
"""

from __future__ import annotations

from fractions import Fraction as F
from typing import Any

VERSION = "formalism-activity-cost-view/1"
SCHEMA = "concilium.exact-activity-cost.v1"
CONSUMABLES = ("MAT", "COMB")


def _ne(code: str, detail: Any = None) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": [{"code": code, "detail": detail}]}


def _bad(detail: str) -> dict[str, Any]:
    return _ne("CUSTO_ATIVIDADE_INCOERENTE", detail)


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    fin = case["financeiro"]
    if fin.get("status") != "AVALIADO":
        return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": list(fin.get("motivos") or [])}
    p17 = case.get("p17") or {}
    if p17.get("status") != "RECONCILED" or not isinstance(p17.get("activity_costs"), list):
        return _ne("P17_NAO_RECONCILIADO", p17.get("reasons") or None)

    k: dict[str, tuple[F, F]] = {}
    for row in p17["activity_costs"]:
        aid = row["activity_id"]
        if aid in k:
            return _bad(f"duplicate {aid}")
        active, allocated = F(row["exact_p16_active_k"]), F(row["allocated_p16_standby_and_mobility"])
        if active < 0 or allocated < 0:
            return _bad("negative")
        k[aid] = (active, allocated)

    events = case["event_attribution"]
    consumables: dict[str, dict[str, F]] = {}
    instance_total = F(0)
    outside = F(0)
    for e in events:
        amount = F(e["amount"])
        if amount < 0:
            return _bad("negative")
        if e["owner_scope"] == "ACTIVITY":
            if e["category"] not in CONSUMABLES:
                return _bad("activity event outside MAT/COMB")
            by_cat = consumables.setdefault(e["activity_id"], {})
            by_cat[e["category"]] = by_cat.get(e["category"], F(0)) + amount
        elif e["owner_scope"] == "INSTANCE":
            instance_total += amount
        else:
            outside += amount
    if sum((a + b for a, b in k.values()), F(0)) != instance_total:
        return _bad("P17 allocation does not close to the INSTANCE events")

    rows = []
    for aid in sorted(set(k) | set(consumables)):
        active, allocated = k.get(aid, (F(0), F(0)))
        cons = consumables.get(aid, {})
        total = active + allocated + sum(cons.values(), F(0))
        rows.append({
            "atividade": aid,
            "contratual_ativo": str(active),
            "standby_mobilizacao": str(allocated),
            "consumiveis": {c: str(cons[c]) for c in CONSUMABLES if c in cons},
            "total": str(total),
        })
    total_activities = sum((F(r["total"]) for r in rows), F(0))
    if total_activities + outside != F(case["p20_total"]):
        return _bad("activities + outside != P20 total")
    if total_activities == 0:
        return _ne("CUSTO_ATIVIDADES_ZERO")
    for r in rows:
        r["participacao"] = str(F(r["total"]) / total_activities)
    return {
        "schema": SCHEMA,
        "status": "AVALIADO",
        "total_atividades": str(total_activities),
        "fora_de_atividades": str(outside),
        "total": str(total_activities + outside),
        "n_atividades": len(rows),
        "atividades": rows,
    }
