"""Exact N1→N4 bridge, derived on demand (P23 N28, #226).

The project-level waterfall of the N25.5 blocks, from the catalog cost (N1) through the
structural (N2) and circumstantial (N3) blocks to the exact cost (N4 = N3 + allocation).
It reads only the N24 view and its N25 decomposition; the catalog is the immutable
starting reference (N27). Without an evaluated decomposition it is NOT_EVALUATED with the
reasons of the view that failed.
"""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from typing import Any

from concilium.application.scheduling.exact_break_even_decomposition import BLOCOS, ROTULOS, ROTULOS_BLOCOS

AVALIADO = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
NIVEIS = ("N1", "N2", "N3", "N4")
ROTULOS_NIVEIS = {
    "N1": "N1 — catálogo",
    "N2": "N2 — + estrutural (contratos e insumos)",
    "N3": "N3 — + circunstancial (jornada, calendário, clima, fechamento)",
    "N4": "N4 — + alocação = custo exato",
}
_DEGRAU_DO_NIVEL = {"N2": "estrutural", "N3": "circunstancial", "N4": "alocacao"}


def bridge_from(pe: Mapping[str, Any]) -> dict[str, Any]:
    """N28 over the N24 view ``pe`` carrying its N25 ``decomposicao``."""
    from concilium.application.scheduling.exact_break_even import estado

    if pe.get("status") != AVALIADO:
        return {"status": NOT_EVALUATED, "motivos": [dict(m) for m in pe.get("motivos") or []]}
    decomposicao = pe.get("decomposicao") or {}
    if decomposicao.get("status") != AVALIADO:
        return {"status": NOT_EVALUATED, "motivos": [dict(m) for m in decomposicao.get("motivos") or []]}
    totais = pe["totais"]
    blocos = {b: Fraction(v) for b, v in decomposicao["totais_blocos"].items()}
    n1 = Fraction(totais["catalogo"])
    niveis = {"N1": n1}
    for anterior, nivel in zip(NIVEIS, NIVEIS[1:], strict=False):
        niveis[nivel] = niveis[anterior] + blocos[_DEGRAU_DO_NIVEL[nivel]]
    if niveis["N4"] != Fraction(totais["custo"]):  # N28.2
        raise AssertionError("bridge: N4 is not the exact cost")
    colunas = decomposicao["totais"]
    return {
        "status": AVALIADO,
        "niveis": {k: str(v) for k, v in niveis.items()},
        "degraus": [
            {"bloco": b, "valor": str(blocos[b]), "colunas": {c: colunas[c] for c in BLOCOS[b]}}
            for b in ("estrutural", "circunstancial", "alocacao")
        ],
        "razao": str(niveis["N4"] / n1),
        "estado": estado(niveis["N4"] / n1),
    }


def linhas_exibicao(ponte: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """Display rows (label, step, level) of an evaluated bridge, pt-BR money."""
    from concilium.application.scheduling.exact_financial_view import format_money

    degraus = {d["bloco"]: d for d in ponte.get("degraus") or []}
    linhas = []
    for nivel in NIVEIS:
        bloco = _DEGRAU_DO_NIVEL.get(nivel)
        passo = "" if bloco is None else format_money(degraus[bloco]["valor"])
        linhas.append((ROTULOS_NIVEIS[nivel], passo, format_money(ponte["niveis"][nivel])))
    return linhas


def composicao_degrau(degrau: Mapping[str, Any]) -> str:
    """'Tarifa contratual R$ x; Consumíveis R$ y' for one step (display)."""
    from concilium.application.scheduling.exact_financial_view import format_money

    return f"{ROTULOS_BLOCOS[degrau['bloco']]}: " + "; ".join(
        f"{ROTULOS[c]} {format_money(v)}" for c, v in degrau["colunas"].items()
    )
