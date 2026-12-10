"""Independent oracle for the exact per-item break-even view (P23 N23.1, N24, #257).

Input case: ``{custo, envelope, eap, atividades}`` — the per-activity cost view (N20),
the read per-item catalog envelope (N22), the EAP items ``[{item, Q}]`` (Q as the decimal
text of the quantity) and the activities ``[{atividade, eap_item_id}]``. Stdlib only,
written from the N23/N24 text; exact rationals; never GO.
"""

from __future__ import annotations

from fractions import Fraction as F
from typing import Any

VERSION = "formalism-break-even/1"
SCHEMA = "concilium.exact-break-even.v1"
PENDING = {
    "code": "DECOMPOSICAO_PENDENTE",
    "message": "A decomposição do gap (N23.3) é reconstruída no #258.",
    "detail": None,
}


def _ne(motivos: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": motivos}


def _bad(detail: str) -> dict[str, Any]:
    return _ne([{"code": "PE_INCOERENTE",
                 "message": "O custo por atividade não se liga aos itens do envelope de catálogo (N24.2).",
                 "detail": detail}])


def _state(ratio: F) -> str:
    if ratio <= F(5, 4):
        return "OK"
    return "AVISO" if ratio <= F(3, 2) else "ERRO"


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    custo, envelope = case["custo"], case["envelope"]
    if custo["status"] != "AVALIADO" or envelope["status"] != "AVALIADO":
        reasons: list[dict[str, Any]] = []
        for view in (custo, envelope):
            if view["status"] != "AVALIADO":
                reasons += [m for m in view["motivos"] if m not in reasons]
        return _ne(reasons)
    eap_ids = [e["item"] for e in case["eap"]]
    parent = {a["atividade"]: a["eap_item_id"] for a in case["atividades"]}
    items = [i["item"] for i in envelope["itens"]]
    cost: dict[str, F] = {}
    alloc: dict[str, F] = {}
    for a in custo["atividades"]:
        item = a["atividade"] if a["atividade"] in eap_ids else parent.get(a["atividade"])
        if item is None:
            return _bad(f"{a['atividade']}: activity without item")
        if item not in items:
            return _bad(f"{a['atividade']}: item {item} outside the catalog envelope")
        cost[item] = cost.get(item, F(0)) + F(a["total"])
        alloc[item] = alloc.get(item, F(0)) + F(a["standby_mobilizacao"])
    quantity = {e["item"]: F(e["Q"]) for e in case["eap"]}
    rows = []
    for env in envelope["itens"]:
        item, cat = env["item"], F(env["total"])
        if item not in cost:
            return _bad(f"{item}: item without activities")
        if cat == 0:
            return _bad(f"{item}: zero catalog envelope")
        if quantity.get(item, F(0)) <= 0:
            return _bad(f"{item}: non-positive quantity")
        c, q = cost[item], quantity[item]
        rows.append({
            "item": item, "quantidade": str(q), "custo": str(c), "catalogo": str(cat),
            "gap": str(c - cat), "razao": str(c / cat), "estado": _state(c / cat),
            "alocacao": str(alloc[item]), "pu_catalogo": str(cat / q), "pu_operacional": str(c / q),
        })
    tc = sum((F(r["custo"]) for r in rows), F(0))
    tk = sum((F(r["catalogo"]) for r in rows), F(0))
    return {
        "schema": SCHEMA, "status": "AVALIADO", "itens": rows,
        "totais": {"custo": str(tc), "catalogo": str(tk), "gap": str(tc - tk),
                   "alocacao": str(sum((F(r["alocacao"]) for r in rows), F(0))),
                   "razao": str(tc / tk), "estado": _state(tc / tk)},
        "decomposicao": {"status": "NOT_EVALUATED", "motivos": [PENDING]},
    }
