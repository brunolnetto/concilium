"""ADR-070 — Campaign service (parte extraída de campaign_service.py)."""

from __future__ import annotations

from fractions import Fraction

from concilium.domain.models.campaign.campaign import CenarioAvaliado


def _domina_O(a: CenarioAvaliado, b: CenarioAvaliado) -> bool:
    """a dominates b in O-space (minimizing prazo, fe_nec, gap_pool)."""
    va, vb = a.vetor_O, b.vetor_O
    dims = [
        (va.prazo_semanas, vb.prazo_semanas),
        (va.fe_nec_medio, vb.fe_nec_medio),
        (va.gap_pool_total, vb.gap_pool_total),
    ]
    dims = [(x, y) for x, y in dims if x is not None and y is not None]
    if not dims:
        return False
    no_worse = all(x <= y for x, y in dims)
    strictly_better = any(x < y for x, y in dims)
    return no_worse and strictly_better


def _elegivel_EF(c: CenarioAvaliado) -> bool:
    """Só cenários com financeiro exato avaliado e gates P21 PASS entram na fronteira EF (#221)."""
    v = c.vetor_EF
    return (
        v.financeiro_exato == "AVALIADO"
        and v.gates_p21 == "PASS"
        and v.exato.get("profit_layer_share") is not None
        and v.exato.get("price") is not None
    )


def _domina_EF(a: CenarioAvaliado, b: CenarioAvaliado) -> bool:
    """a domina b no espaço EF exato: maior camada de lucro e menor preço (racionais exatos)."""
    if not (_elegivel_EF(a) and _elegivel_EF(b)):
        return False
    share_a = Fraction(a.vetor_EF.exato["profit_layer_share"] or "0")
    share_b = Fraction(b.vetor_EF.exato["profit_layer_share"] or "0")
    price_a = Fraction(a.vetor_EF.exato["price"] or "0")
    price_b = Fraction(b.vetor_EF.exato["price"] or "0")
    return share_a >= share_b and price_a <= price_b and (share_a > share_b or price_a < price_b)


def calcular_pareto(cenarios: list[CenarioAvaliado], espaco: str) -> set[str]:
    """Returns set of cenario_ids on the Pareto frontier for espaco='O'|'EF'."""
    domina = _domina_O if espaco == "O" else _domina_EF
    if espaco != "O":
        cenarios = [c for c in cenarios if _elegivel_EF(c)]  # não avaliado nunca é fronteira
    pareto_ids = set()
    for c in cenarios:
        dominated = any(domina(other, c) for other in cenarios if other.cenario_id != c.cenario_id)
        if not dominated:
            pareto_ids.add(c.cenario_id)
    return pareto_ids
