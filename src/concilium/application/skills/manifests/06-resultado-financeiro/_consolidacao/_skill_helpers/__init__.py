"""Skill 06 (_consolidacao) — Consolidação Financeira — helpers.

Só a resolução da tabela de BDI efetiva continua aqui. Os custos por atividade em ponto
flutuante (``custos_atividades``) e a decomposição categorial legada foram removidos
(P23 N33, #234): o custo por atividade é o exato do N20.
"""

from ._bdi_resolucao import (  # ty: ignore[import-not-found]
    _classificar_margem,
    _get_bdi_value,
    _resolve_bdi_full,
    _resolve_bdi_rates,
)

__all__ = [
    "_classificar_margem",
    "_get_bdi_value",
    "_resolve_bdi_full",
    "_resolve_bdi_rates",
]
