"""ADR-173 D10 — critério de cobertura de uma função pelo roster real de MO.

A substituição do custo de MO do contrato de pool pelo roster (ADR-156/173 F6) foi
removida em #234 (W5, P23 N42): ela só regravava taxas em float do contrato. Fica o
critério de cobertura, usado pelos indiretos da Skill 06.
"""

from __future__ import annotations

from concilium.domain.models.canonical import MembroEquipeReal


def cobertura_funcao_suficiente(roster: list[MembroEquipeReal], funcao_id: str, necessario: int) -> bool:
    """ADR-173 D10: número de indivíduos distintos no roster com aquele `funcao_id`
    >= `necessario`."""
    distintos = {m.individuo_id for m in roster if m.funcao_id == funcao_id}
    return len(distintos) >= necessario
