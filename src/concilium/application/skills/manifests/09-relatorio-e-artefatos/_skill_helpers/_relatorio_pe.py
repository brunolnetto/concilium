"""Skill 09 — lookup de criticidade por atividade.

#222: o diagnóstico de ponto de equilíbrio por item (margens atribuídas, gaps) lia os
campos financeiros legados e saiu do relatório; a versão exata (P23 N24–N26) é a seção de
viabilidade e a `analise_composicional` (#257–#259).
"""

from concilium.domain.models.canonical import CanonicalModel


def _rra_build_criticidade_lookup(canonical_in: CanonicalModel) -> dict[str, str]:
    """Builds criticidade_lookup from cost_criticality_report."""
    lookup: dict[str, str] = {}
    if canonical_in.cost_criticality_report is not None:
        for prof in canonical_in.cost_criticality_report.atividades:
            lookup[prof.atividade_id] = prof.classe
    return lookup
