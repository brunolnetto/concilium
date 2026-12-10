"""Independent oracle: the exact pool decomposition (N19, #232).

Written from the N19 text of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production
code. Stdlib only; exact rationals as canonical strings.
"""

from __future__ import annotations

from fractions import Fraction as F
from typing import Any

from tests.reference_formalism.cube_reference import cells

VERSION = "formalism-pool/1"
SCHEMA = "concilium.exact-pool.v1"
STATES = {
    "CONTRACTUAL_ACTIVE": "ativo",
    "CONTRACTUAL_IDLE": "ocioso",
    "MOBILIZATION_EVENT": "mobilizacao",
    "DEMOBILIZATION_EVENT": "desmobilizacao",
}
STATE_ORDER = ("ativo", "ocioso", "mobilizacao", "desmobilizacao")
CATEGORY_ORDER = ("MO", "EQ", "MAT", "COMB", "IND")


def _ne(code: str, detail: Any = None) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": [{"code": code, "detail": detail}]}


def _owner_sort(owner: tuple[str, ...]) -> tuple:
    return tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in owner)


def _state_cat(acc: dict[tuple[str, str], F]) -> list[dict[str, str]]:
    return [{"estado": s, "categoria": c, "valor": str(acc[(s, c)])}
            for s in STATE_ORDER for c in CATEGORY_ORDER if acc.get((s, c), F(0)) != 0]


def decompose(case: dict[str, Any]) -> dict[str, Any]:
    cube = cells(case)
    if cube["status"] != "AVALIADO":
        return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": cube["motivos"]}
    events = case["event_attribution"]
    pool = [e for e in events if e["owner_scope"] == "INSTANCE"]
    if not pool:
        return _ne("POOL_AUSENTE")
    for e in events:
        if e["owner_scope"] != "INSTANCE" and e["nature"] in ("CONTRACTUAL_ACTIVE", "CONTRACTUAL_IDLE"):
            return _ne("POOL_INCOERENTE", "contractual event outside INSTANCE")
    instances: dict[tuple[str, ...], dict[str, Any]] = {}
    seen_weeks: set[tuple] = set()
    for e in pool:
        if e["nature"] not in STATES:
            return _ne("POOL_INCOERENTE", f"nature {e['nature']}")
        owner = tuple(str(p) for p in (e["owner_id"] or ()))
        if not owner or owner[0] != e["source"]:
            return _ne("POOL_INCOERENTE", "owner/source")
        state = STATES[e["nature"]]
        if state in ("ativo", "ocioso"):
            if (owner, e["week"]) in seen_weeks:
                return _ne("POOL_INCOERENTE", "two contractual events in one week")
            seen_weeks.add((owner, e["week"]))
        inst = instances.setdefault(owner, {"states": {}, "sc": {}, "weeks": [], "n": {"ativo": 0, "ocioso": 0}})
        amount = F(e["amount"])
        inst["states"][state] = inst["states"].get(state, F(0)) + amount
        inst["sc"][(state, e["category"])] = inst["sc"].get((state, e["category"]), F(0)) + amount
        inst["weeks"].append(e["week"])
        if state in inst["n"]:
            inst["n"][state] += 1
    rows = []
    by_state: dict[str, F] = {}
    by_state_cat: dict[tuple[str, str], F] = {}
    for owner in sorted(instances, key=_owner_sort):
        inst = instances[owner]
        for s, v in inst["states"].items():
            by_state[s] = by_state.get(s, F(0)) + v
        rows.append({
            "instancia": ":".join(owner),
            "recurso": owner[0],
            "primeira_semana": min(inst["weeks"]),
            "ultima_semana": max(inst["weeks"]),
            "semanas_ativas": inst["n"]["ativo"],
            "semanas_ociosas": inst["n"]["ocioso"],
            "por_estado": {s: str(inst["states"].get(s, F(0))) for s in STATE_ORDER},
            "por_estado_categoria": _state_cat(inst["sc"]),
            "total": str(sum(inst["states"].values(), F(0))),
        })
        for k, v in inst["sc"].items():
            by_state_cat[k] = by_state_cat.get(k, F(0)) + v
    return {
        "schema": SCHEMA,
        "status": "AVALIADO",
        "total_pool": str(sum(by_state.values(), F(0))),
        "por_estado": {s: str(by_state.get(s, F(0))) for s in STATE_ORDER},
        "por_estado_categoria": _state_cat(by_state_cat),
        "n_instancias": len(rows),
        "instancias": rows,
    }


def face(pool: dict[str, Any], name: str, top_n: int = 300, instancia: str | None = None,
         recurso: str | None = None) -> list[dict[str, Any]]:
    if pool["status"] != "AVALIADO":
        return []
    insts = [i for i in pool["instancias"]
             if (instancia is None or i["instancia"] == instancia) and (recurso is None or i["recurso"] == recurso)]
    if name == "instancia_ciclo_vida":
        return insts[:top_n]
    if name == "custo_estado_componente":
        acc: dict[tuple[str, str], F] = {}
        for i in insts:
            for row in i["por_estado_categoria"]:
                k = (row["estado"], row["categoria"])
                acc[k] = acc.get(k, F(0)) + F(row["valor"])
        return _state_cat(acc)[:top_n]
    raise ValueError(name)


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    pool = decompose(case)
    if "face" not in case:
        return pool
    f = case["face"]
    return {"pool": pool, "linhas": face(pool, f["nome"], f.get("top_n", 300), f.get("instancia"), f.get("recurso"))}
