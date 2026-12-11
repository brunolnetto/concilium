"""Exact break-even backtracking, derived on demand (P23 N26, #259, #281).

For every item in deficit (gap_i > 0 in the N24 view), one closed-form plan inverse closes the
exact gap with an exact roundtrip: W* — the most active front-weeks, at the item's effective
tariff, with which the item would fit the catalog. There is no productivity inverse (rho*):
the catalog is immutable in plan analytics (N26.2, N27). No legacy price-side inverse exists.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import Any

AVALIADO = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
_MENSAGENS = {
    "FRENTES_AUSENTES": "O item deficitário não tem frente-semanas ou custo contratual ativo no cronograma (N26.1).",
}


def _q(value: Any) -> Fraction:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"not an exact number: {value!r}")
    return Fraction(str(value))


def _motivo(code: str, item: str) -> dict[str, Any]:
    return {"code": code, "message": _MENSAGENS[code], "detail": item}


def backtracking_from(
    pe: Mapping[str, Any],
    custo: Mapping[str, Any],
    cronograma: Sequence[Mapping[str, Any]],
    eap: Sequence[Mapping[str, str]],
    atividades: Sequence[Mapping[str, str]],
) -> dict[str, Any]:
    """N26 over plain data: ``cronograma`` is ``[{atividade, semanas: [{semana, m}]}]``, ``eap`` ``[{item}]``."""
    if pe.get("status") != AVALIADO:
        return {"status": NOT_EVALUATED, "motivos": [dict(m) for m in pe.get("motivos") or []]}
    eap_ids = {e["item"] for e in eap}
    parent = {a["atividade"]: a["eap_item_id"] for a in atividades}
    rows_by_item: dict[str, list[Mapping[str, Any]]] = {}
    for row in custo["atividades"]:
        aid = row["atividade"]
        rows_by_item.setdefault(aid if aid in eap_ids else parent[aid], []).append(row)
    fronts = {
        str(a["atividade"]): sum((int(s["m"]) for s in a.get("semanas") or []), 0) for a in cronograma
    }

    itens: list[dict[str, Any]] = []
    sem_deficit: list[str] = []
    motivos: list[dict[str, Any]] = []
    for linha in pe["itens"]:
        ident = str(linha["item"])
        gap = _q(linha["gap"])
        if gap <= 0:
            sem_deficit.append(ident)
            continue
        rows = rows_by_item[ident]
        if any(str(r["atividade"]) not in fronts for r in rows):
            motivos.append(_motivo("FRENTES_AUSENTES", ident))
            continue
        w = Fraction(sum(fronts[str(r["atividade"])] for r in rows))
        ativo = sum((_q(r["contratual_ativo"]) for r in rows), Fraction(0))
        if w <= 0 or ativo <= 0:
            motivos.append(_motivo("FRENTES_AUSENTES", ident))
            continue
        cat_i = _q(linha["catalogo"])
        alocacao = sum((_q(r["standby_mobilizacao"]) for r in rows), Fraction(0))
        consumiveis = sum((_q(v) for r in rows for v in (r.get("consumiveis") or {}).values()), Fraction(0))
        tarifa = ativo / w  # N26.3
        w_estrela = (cat_i - alocacao - consumiveis) / tarifa
        if alocacao + tarifa * w_estrela + consumiveis - cat_i != 0:
            raise AssertionError(f"{ident}: W* roundtrip")
        viavel = w_estrela >= 0
        itens.append({
            "item": ident,
            "gap": str(gap),
            "frente_semanas": str(w),
            "frente_semanas_estrela": str(w_estrela) if viavel else None,
            "tarifa_efetiva": str(tarifa),
            "viavel": viavel,
        })
    if motivos:
        return {"status": NOT_EVALUATED, "motivos": motivos}
    return {"status": AVALIADO, "itens": itens, "sem_deficit": sem_deficit}


CABECALHO = ("Item", "Gap (R$)", "Tarifa efetiva (R$/frente-semana)", "Frente-semanas", "W* (máximo)")


def linhas_exibicao(backtracking: Mapping[str, Any]) -> list[tuple[str, ...]]:
    """Display rows (pt-BR, 4 decimals) of an evaluated backtracking, in CABECALHO order."""

    from concilium.application.scheduling.exact_financial_view import format_money as money

    def num(value: str | None) -> str:
        return "inviável" if value is None else f"{float(Fraction(value)):.4f}".replace(".", ",")

    return [
        (r["item"], money(r["gap"]), money(r["tarifa_efetiva"]), num(r["frente_semanas"]),
         num(r["frente_semanas_estrela"]))
        for r in backtracking.get("itens") or []
    ]


def build_exact_break_even_backtracking(
    canonical: Any, pe: Mapping[str, Any], custo: Mapping[str, Any]
) -> dict[str, Any]:
    """N26 for ``canonical`` given its N24 view ``pe`` and the N20 view ``custo`` it was built from."""
    from concilium.application.scheduling.exact_break_even_decomposition import _read, schedule_witness

    if pe.get("status") != AVALIADO:
        return backtracking_from(pe, {}, [], [], [])
    return backtracking_from(
        pe,
        custo,
        schedule_witness(canonical),
        [{"item": str(_read(e, "item_id"))} for e in _read(canonical, "eap") or []],
        [
            {"atividade": str(_read(a, "atividade_id")), "eap_item_id": str(_read(a, "eap_item_id"))}
            for a in _read(canonical, "atividades") or []
        ],
    )
