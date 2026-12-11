"""Exact per-item break-even view, derived on demand (P23 N23.1, N24, #257).

gap_i = C_i - C^cat_i over the exact per-activity cost (N20, summed per EAP item) and
the persisted per-item catalog envelope (N22); R_i = C_i / C^cat_i with the N5
thresholds. The gap decomposition (N23.3) is N25 (#258), attached by the builder. Never
persisted; no number unless both exact views are evaluated and link coherently.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import Any

from concilium.application.scheduling.exact_activity_cost import build_exact_activity_costs
from concilium.application.scheduling.exact_catalog_envelope import read_catalog_envelope

SCHEMA = "concilium.exact-break-even.v1"
AVALIADO = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
DECOMPOSICAO_PENDENTE = {
    "code": "DECOMPOSICAO_PENDENTE",
    "message": "A decomposição do gap (N23.3) é reconstruída no #258.",
    "detail": None,
}
LIMITE_AVISO = Fraction(5, 4)
LIMITE_ERRO = Fraction(3, 2)


def _read(source: Any, key: str) -> Any:
    if isinstance(source, Mapping):
        return source.get(key)
    return getattr(source, key, None)


def _incoherent(detail: str) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": [{
        "code": "PE_INCOERENTE",
        "message": "O custo por atividade não se liga aos itens do envelope de catálogo (N24.2).",
        "detail": detail,
    }]}


def estado(razao: Fraction) -> str:
    """N23.1 / N5: OK if R <= 5/4, AVISO if R <= 3/2, otherwise ERRO."""
    if razao <= LIMITE_AVISO:
        return "OK"
    return "AVISO" if razao <= LIMITE_ERRO else "ERRO"


def break_even_from(
    custo: Mapping[str, Any],
    envelope: Mapping[str, Any],
    eap: Sequence[Mapping[str, str]],
    atividades: Sequence[Mapping[str, str]],
) -> dict[str, Any]:
    """N24 over already-built views: ``eap`` is ``[{item, Q}]``, ``atividades`` ``[{atividade, eap_item_id}]``."""
    if custo.get("status") != AVALIADO or envelope.get("status") != AVALIADO:
        motivos: list[dict[str, Any]] = []
        for view in (custo, envelope):
            if view.get("status") != AVALIADO:
                motivos += [dict(m) for m in view.get("motivos") or [] if dict(m) not in motivos]
        return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": motivos}
    eap_ids = {e["item"] for e in eap}
    parent = {a["atividade"]: a["eap_item_id"] for a in atividades}
    itens = [str(i["item"]) for i in envelope["itens"]]
    custo_item: dict[str, Fraction] = {}
    alocacao: dict[str, Fraction] = {}
    for row in custo["atividades"]:
        aid = row["atividade"]
        item = aid if aid in eap_ids else parent.get(aid)
        if item is None:
            return _incoherent(f"{aid}: activity without item")
        if item not in itens:
            return _incoherent(f"{aid}: item {item} outside the catalog envelope")
        custo_item[item] = custo_item.get(item, Fraction(0)) + Fraction(str(row["total"]))
        alocacao[item] = alocacao.get(item, Fraction(0)) + Fraction(str(row["standby_mobilizacao"]))
    quantidade = {e["item"]: Fraction(e["Q"]) for e in eap}
    linhas: list[dict[str, str]] = []
    for env in envelope["itens"]:
        item, cat = str(env["item"]), Fraction(str(env["total"]))
        if item not in custo_item:
            return _incoherent(f"{item}: item without activities")
        if cat == 0:
            return _incoherent(f"{item}: zero catalog envelope")
        q = quantidade.get(item, Fraction(0))
        if q <= 0:
            return _incoherent(f"{item}: non-positive quantity")
        c = custo_item[item]
        linhas.append({
            "item": item,
            "quantidade": str(q),
            "custo": str(c),
            "catalogo": str(cat),
            "gap": str(c - cat),
            "razao": str(c / cat),
            "estado": estado(c / cat),
            "alocacao": str(alocacao[item]),
            "pu_catalogo": str(cat / q),
            "pu_operacional": str(c / q),
        })
    total_custo = sum((Fraction(r["custo"]) for r in linhas), Fraction(0))
    total_cat = sum((Fraction(r["catalogo"]) for r in linhas), Fraction(0))
    return {
        "schema": SCHEMA,
        "status": AVALIADO,
        "itens": linhas,
        "totais": {
            "custo": str(total_custo),
            "catalogo": str(total_cat),
            "gap": str(total_custo - total_cat),
            "alocacao": str(sum((Fraction(r["alocacao"]) for r in linhas), Fraction(0))),
            "razao": str(total_custo / total_cat),
            "estado": estado(total_custo / total_cat),
        },
        "decomposicao": {"status": NOT_EVALUATED, "motivos": [dict(DECOMPOSICAO_PENDENTE)]},
    }


def build_exact_break_even(canonical: Any) -> dict[str, Any]:
    """The exact per-item break-even of ``canonical`` (model or JSON mapping), N24."""
    eap = [
        {"item": str(_read(e, "item_id")), "Q": str(_read(e, "quantitativo"))}
        for e in _read(canonical, "eap") or []
    ]
    atividades = [
        {"atividade": str(_read(a, "atividade_id")), "eap_item_id": str(_read(a, "eap_item_id"))}
        for a in _read(canonical, "atividades") or []
    ]
    custo = build_exact_activity_costs(canonical)
    pe = break_even_from(custo, read_catalog_envelope(canonical), eap, atividades)
    if pe.get("status") == AVALIADO:
        from concilium.application.scheduling.exact_break_even_decomposition import (
            build_exact_break_even_decomposition,
        )

        pe["decomposicao"] = build_exact_break_even_decomposition(canonical, pe, custo)  # N25 (#258)
        from concilium.application.scheduling.exact_break_even_backtracking import (
            build_exact_break_even_backtracking,
        )

        pe["backtracking"] = build_exact_break_even_backtracking(canonical, pe, custo)  # N26 (#259)
        from concilium.application.scheduling.exact_bridge import bridge_from

        pe["ponte"] = bridge_from(pe)  # N28 (#226)
    return pe
