"""Legacy float gap bound of the Skill 05 contract (ADR-079).

The ADR-078/133 sharing-opportunity report was removed in #234 (W5); only the gap bound
read by the contract construction is left, and it goes with the contract float rates.
"""

from __future__ import annotations

from fractions import Fraction

_UNIDADE_SEM_IDLE: frozenset[str] = frozenset({"hora_prod"})


_GAP_MAX_INFINITO: int = 9999


def _gap_max_economico(
    custo_mob: float,
    custo_demob: float,
    custo_idle_semanal: float,
    unidade_faturamento: str,
) -> int:
    """Retorna o gap máximo (semanas) em que a perpetuação ainda é viável.

    Condição de viabilidade: g × c_idle <= (c_mob + c_demob)
    → g_max = floor((c_mob+c_demob) / c_idle), inclusive on exact ties.

    Tie-breaking keeps the same physical instances contracted and avoids
    unnecessary movements. This must match the Skill 05 chain builder.

    Para `hora_prod` ou c_idle == 0, retorna _GAP_MAX_INFINITO (9999).

    Args:
        custo_mob: custo de mobilização por unidade de recurso (R$)
        custo_demob: custo de desmobilização por unidade (R$)
        custo_idle_semanal: custo semanal por unidade em standby (R$)
        unidade_faturamento: "hora_prod" | "dia_cal" | "mes"

    Returns:
        Número inteiro de semanas (gap_r^max).
    """
    if unidade_faturamento in _UNIDADE_SEM_IDLE or custo_idle_semanal <= 0.0:
        return _GAP_MAX_INFINITO

    budget = custo_mob + custo_demob
    if budget <= 0.0:
        return 0

    # Same exact inclusive tariff boundary as _resolve_gap_max_e_idle_efetivo.
    # Avoid float rounding at an integral gap (notably decimal 0.1+0.2).
    exact_budget = Fraction(str(custo_mob)) + Fraction(str(custo_demob))
    return max(0, int(exact_budget // Fraction(str(custo_idle_semanal))))
