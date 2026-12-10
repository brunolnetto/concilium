"""Independent oracle: the exact analytics cube (N18, #232).

Written from the N18 text of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production
code. Stdlib only; exact rationals as canonical strings.
"""

from __future__ import annotations

from collections import Counter
from fractions import Fraction as F
from typing import Any

from tests.reference_formalism.s_curve_reference import period

VERSION = "formalism-cube/1"
SCHEMA = "concilium.exact-cube.v1"
CATEGORY_ORDER = ("MO", "EQ", "MAT", "COMB", "IND")
LAYERS = (("overhead_ac", "overhead_ac"), ("overhead_rsg", "overhead_rsg"), ("overhead_df", "overhead_df"),
          ("lucro", "profit"))
FACES = ("tempo_natureza", "tempo_componente", "categoria_componente", "atividade_componente",
         "direto_temporal_categoria", "indireto_temporal_categoria", "direto_atividade_temporal")


class CubeError(ValueError):
    """Input outside the N18 contract."""


def _ne(code: str, detail: Any = None) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": [{"code": code, "detail": detail}]}


def _key(e: dict[str, Any]) -> tuple:
    return (repr(e["event_id"]), e["category"], F(e["amount"]), e["week"])


def component_order(name: str) -> tuple:
    fixed = ["custo", "overhead_ac", "overhead_rsg", "overhead_df", "lucro"]
    return (fixed.index(name), "") if name in fixed else (len(fixed), name)


def cells(case: dict[str, Any]) -> dict[str, Any]:
    fin = case["financeiro"]
    if fin.get("status") != "AVALIADO":
        return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": list(fin.get("motivos") or [])}
    events, layers = case.get("event_attribution"), case.get("by_category")
    if not isinstance(events, list) or not isinstance(layers, dict):
        return _ne("CELULAS_AUSENTES")
    if Counter(_key(e) for e in events) != Counter(_key(p) for p in case["postings"]):
        return _ne("CUBO_INCOERENTE", "attribution != postings")
    out: list[dict[str, Any]] = []
    for e in events:
        c = e["category"]
        lay = layers.get(c)
        if lay is None:
            return _ne("CUBO_INCOERENTE", f"no layers for {c}")
        cost_c = F(lay["cost"])
        comps: dict[str, F] = {"custo": F(e["amount"])}
        parts = [(name, F(lay[key])) for name, key in LAYERS]
        parts += [(f"tributo:{t}", F(v)) for t, v in sorted((lay.get("taxes") or {}).items())]
        for name, total in parts:
            if cost_c == 0:
                if total != 0:
                    return _ne("CUBO_INCOERENTE", f"{c} layer without cost")
                comps[name] = F(0)
            else:
                comps[name] = F(e["amount"]) * total / cost_c
        out.append({
            "semana": e["week"],
            "categoria": c,
            "natureza": "indireto" if c == "IND" else "direto",
            "escopo": e["owner_scope"],
            "atividade": e["activity_id"] if e["owner_scope"] == "ACTIVITY" else None,
            "source": e["source"],
            "natureza_evento": e["nature"],
            "componentes": comps,
        })
    for c, lay in layers.items():
        layer_values = [F(lay[key]) for _, key in LAYERS] + [F(v) for v in (lay.get("taxes") or {}).values()]
        if F(lay["cost"]) == 0 and any(v != 0 for v in layer_values):
            return _ne("CUBO_INCOERENTE", f"{c} layer without cost")
        if sum((x["componentes"]["custo"] for x in out if x["categoria"] == c), F(0)) != F(lay["cost"]):
            return _ne("CUBO_INCOERENTE", f"cost of {c}")
    total_cost = sum((x["componentes"]["custo"] for x in out), F(0))
    total_price = sum((sum(x["componentes"].values(), F(0)) for x in out), F(0))
    if total_price != F(str(case["price"])) or total_cost != F(str(case["total_cost"])):
        return _ne("CUBO_INCOERENTE", "totals")
    for x in out:
        x["preco"] = str(sum(x["componentes"].values(), F(0)))
        x["componentes"] = {k: str(v) for k, v in x["componentes"].items()}
    return {"schema": SCHEMA, "status": "AVALIADO", "total_custo": str(total_cost), "total_preco": str(total_price),
            "n_celulas": len(out), "celulas": out}


def face(cube: dict[str, Any], name: str, granularity: str = "mes", top_n: int = 300,
         categoria: str | None = None, componente: str | None = None, atividade: str | None = None) -> list[dict]:
    if name not in FACES:
        raise CubeError("unsupported face")
    if cube["status"] != "AVALIADO":
        return []
    sums: dict[tuple, F] = {}
    for x in cube["celulas"]:
        if categoria is not None and x["categoria"] != categoria:
            continue
        if atividade is not None and x["atividade"] != atividade:
            continue
        act = x["atividade"] if x["atividade"] is not None else f"SEM_ATIVIDADE:{x['escopo']}"
        for comp, value in x["componentes"].items():
            if componente is not None and comp != componente:
                continue
            per = period(x["semana"], granularity)
            if name in ("tempo_natureza", "direto_temporal_categoria", "indireto_temporal_categoria",
                        "direto_atividade_temporal") and comp != "custo":
                continue
            if name == "tempo_natureza":
                key = (per, x["natureza"])
            elif name == "direto_temporal_categoria":
                if x["natureza"] != "direto":
                    continue
                key = (per, x["categoria"])
            elif name == "indireto_temporal_categoria":
                if x["natureza"] != "indireto":
                    continue
                key = (per, x["natureza_evento"])
            elif name == "direto_atividade_temporal":
                if x["natureza"] != "direto":
                    continue
                key = (per, act)
            elif name == "tempo_componente":
                key = (period(x["semana"], granularity), comp)
            elif name == "categoria_componente":
                key = (x["categoria"], comp)
            else:
                key = (act, comp)
            sums[key] = sums.get(key, F(0)) + F(value)

    def order(k: tuple) -> tuple:
        if name in ("tempo_natureza", "indireto_temporal_categoria"):
            return (k[0], k[1])
        if name == "direto_temporal_categoria":
            return (k[0], CATEGORY_ORDER.index(k[1]))
        if name == "direto_atividade_temporal":
            return (k[0], k[1].startswith("SEM_ATIVIDADE:"), k[1])
        if name == "tempo_componente":
            return (k[0], component_order(k[1]))
        if name == "categoria_componente":
            return (CATEGORY_ORDER.index(k[0]), component_order(k[1]))
        return (k[0].startswith("SEM_ATIVIDADE:"), k[0], component_order(k[1]))

    labels = {"tempo_natureza": ("periodo", "natureza"), "tempo_componente": ("periodo", "componente"),
              "categoria_componente": ("categoria", "componente"), "atividade_componente": ("atividade", "componente"),
              "direto_temporal_categoria": ("periodo", "categoria"),
              "indireto_temporal_categoria": ("periodo", "natureza_evento"),
              "direto_atividade_temporal": ("periodo", "atividade")}
    a, b = labels[name]
    rows = [{a: k[0], b: k[1], "valor": str(v)} for k, v in sorted(sums.items(), key=lambda kv: order(kv[0])) if v != 0]
    return rows[:top_n]


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    cube = cells(case)
    if "face" in case:
        f = case["face"]
        return {"cubo": cube, "linhas": face(cube, f["nome"], f.get("granularidade", "mes"), f.get("top_n", 300),
                                             f.get("categoria"), f.get("componente"), f.get("atividade"))}
    return cube
