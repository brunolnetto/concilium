"""Exact break-even backtracking, derived on demand (P23 N26, #259).

For every item in deficit (gap_i > 0 in the N24 view), two closed-form inverses close the
exact gap alone, with an exact roundtrip: rho* — the productivity the catalog would have to
declare to pay the real cost — and W* — the most active front-weeks, at the item's effective
tariff, with which the item would fit the catalog. No legacy price-side inverse exists.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import Any

AVALIADO = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
_MENSAGENS = {
    "TAXAS_AUSENTES": "O envelope de catálogo do item deficitário não persiste γ^K e ρ (N22.1).",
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
    envelope_itens: Sequence[Mapping[str, Any]],
    cronograma: Sequence[Mapping[str, Any]],
    eap: Sequence[Mapping[str, str]],
    atividades: Sequence[Mapping[str, str]],
) -> dict[str, Any]:
    """N26 over plain data: ``cronograma`` is ``[{atividade, semanas: [{semana, m}]}]``."""
    if pe.get("status") != AVALIADO:
        return {"status": NOT_EVALUATED, "motivos": [dict(m) for m in pe.get("motivos") or []]}
    eap_ids = {e["item"] for e in eap}
    parent = {a["atividade"]: a["eap_item_id"] for a in atividades}
    rows_by_item: dict[str, list[Mapping[str, Any]]] = {}
    for row in custo["atividades"]:
        aid = row["atividade"]
        rows_by_item.setdefault(aid if aid in eap_ids else parent[aid], []).append(row)
    env_by_item = {str(e["item"]): e for e in envelope_itens}
    fronts = {
        str(a["atividade"]): sum((int(s["m"]) for s in a.get("semanas") or []), 0) for a in cronograma
    }
    quantidade = {e["item"]: Fraction(e["Q"]) for e in eap}

    itens: list[dict[str, Any]] = []
    sem_deficit: list[str] = []
    motivos: list[dict[str, Any]] = []
    for linha in pe["itens"]:
        ident = str(linha["item"])
        gap = _q(linha["gap"])
        if gap <= 0:
            sem_deficit.append(ident)
            continue
        env = env_by_item.get(ident) or {}
        try:
            gamma, rho = _q(env["taxa_contratual_horaria"]), _q(env["produtividade_horaria"])
        except (KeyError, ValueError):
            motivos.append(_motivo("TAXAS_AUSENTES", ident))
            continue
        if gamma <= 0 or rho <= 0:
            motivos.append(_motivo("TAXAS_AUSENTES", ident))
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
        c_i, cat_i, cat_v = _q(linha["custo"]), _q(linha["catalogo"]), _q(env["consumivel"])
        alocacao = sum((_q(r["standby_mobilizacao"]) for r in rows), Fraction(0))
        consumiveis = sum((_q(v) for r in rows for v in (r.get("consumiveis") or {}).values()), Fraction(0))
        q = quantidade[ident]

        rho_estrela = q * gamma / (c_i - cat_v)  # N26.2
        if c_i - (q * gamma / rho_estrela + cat_v) != 0:
            raise AssertionError(f"{ident}: rho* roundtrip")
        tarifa = ativo / w  # N26.3
        w_estrela = (cat_i - alocacao - consumiveis) / tarifa
        if alocacao + tarifa * w_estrela + consumiveis - cat_i != 0:
            raise AssertionError(f"{ident}: W* roundtrip")
        viavel = w_estrela >= 0
        itens.append({
            "item": ident,
            "gap": str(gap),
            "rho": str(rho),
            "rho_estrela": str(rho_estrela),
            "fator_rho": str(rho_estrela / rho),
            "frente_semanas": str(w),
            "frente_semanas_estrela": str(w_estrela) if viavel else None,
            "tarifa_efetiva": str(tarifa),
            "viavel": viavel,
        })
    if motivos:
        return {"status": NOT_EVALUATED, "motivos": motivos}
    return {"status": AVALIADO, "itens": itens, "sem_deficit": sem_deficit}


CABECALHO = ("Item", "ρ catálogo", "ρ* (calibração)", "ρ*/ρ", "Frente-semanas", "W* (máximo)")


def linhas_exibicao(backtracking: Mapping[str, Any]) -> list[tuple[str, ...]]:
    """Display rows (pt-BR, 4 decimals) of an evaluated backtracking, in CABECALHO order."""

    def num(value: str | None) -> str:
        return "inviável" if value is None else f"{float(Fraction(value)):.4f}".replace(".", ",")

    return [
        (r["item"], num(r["rho"]), num(r["rho_estrela"]), num(r["fator_rho"]), num(r["frente_semanas"]),
         num(r["frente_semanas_estrela"]))
        for r in backtracking.get("itens") or []
    ]


def build_exact_break_even_backtracking(
    canonical: Any, pe: Mapping[str, Any], custo: Mapping[str, Any]
) -> dict[str, Any]:
    """N26 for ``canonical`` given its N24 view ``pe`` and the N20 view ``custo`` it was built from."""
    from concilium.application.scheduling.exact_break_even_decomposition import _read, schedule_witness

    if pe.get("status") != AVALIADO:
        return backtracking_from(pe, {}, [], [], [], [])
    envelope = _read(_read(canonical, "resultado"), "catalog_envelope") or {}
    return backtracking_from(
        pe,
        custo,
        list(_read(envelope, "itens") or []),
        schedule_witness(canonical),
        [{"item": str(_read(e, "item_id")), "Q": str(_read(e, "quantitativo"))} for e in _read(canonical, "eap") or []],
        [
            {"atividade": str(_read(a, "atividade_id")), "eap_item_id": str(_read(a, "eap_item_id"))}
            for a in _read(canonical, "atividades") or []
        ],
    )
