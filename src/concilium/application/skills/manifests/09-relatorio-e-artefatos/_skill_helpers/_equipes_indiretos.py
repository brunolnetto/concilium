"""Skill 10 — Adapter de Saída (gera JSON + Excel .xlsm) — linhas de EQUIPE.

As linhas INDIRETOS (custo em float do estágio de indiretos) saíram em #234 (P23 N43);
o custo indireto exato está em RESULTADO (ledger P20, N10).
"""

from typing import Any

from concilium.domain.models.canonical import CanonicalModel


def _build_equipe_row(eq: Any) -> dict:
    """Linha EQUIPE: identificação e permanência da equipe (#223, #234).

    ``delta_pct``, ``status_pe`` e ``custo_venda_cpu`` vinham do ponto de equilíbrio legado
    e saíram; ``custo_fixo_total`` e ``custo_total`` eram o custo em float da equipe (#234,
    W5). O custo exato por atividade e a composição do gap estão nas análises exatas
    (P23 N20, N25).
    """
    return {
        "equipe_id": eq.equipe_id,
        "item_id": eq.item_id,
        "cpu_id": eq.cpu_id,
        "permanencia_meses": eq.permanencia_meses,
    }


def _build_equipe_rows(canonical_in: CanonicalModel) -> list[dict]:
    """Linhas EQUIPE. A análise composicional é a decomposição exata do PE (N25), no relatório."""
    return [_build_equipe_row(eq) for eq in canonical_in.equipes_diretas]
