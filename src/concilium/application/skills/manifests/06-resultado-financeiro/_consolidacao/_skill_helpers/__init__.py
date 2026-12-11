"""Skill 06 (_consolidacao) — Consolidação Financeira — helpers consolidados.

Dividido em submódulos por área funcional; este __init__ agrega o namespace
completo para compatibilidade retroativa (imports diretos e testes que fazem
introspecção via importlib).
"""

from ._bdi_resolucao import (  # ty: ignore[import-not-found]
    _classificar_margem,
    _get_bdi_value,
    _resolve_bdi_full,
    _resolve_bdi_rates,
)
from ._categorial import (  # ty: ignore[import-not-found]
    _build_custo_categorial_bottom_up,
    _cat_accumulate_equipe_heuristica,
    _cat_accumulate_equipe_inst,
    _cat_accumulate_equipes_sem_particao,
    _cat_accumulate_particao,
    _cat_find_part_by_item,
    _resolve_custo_deficit_estoque_externo,
    _resolve_custo_equipe_agregado,
)
from ._resultado import (  # ty: ignore[import-not-found]
    _build_diagnostico_lesao,
    _lesao_aggregates,
    _lesao_from_sched,
)
from ._venda_custo import (  # ty: ignore[import-not-found]
    _build_activity_direct_cost,
    _build_custos_atividades,
    _catv_from_equipes,
    _catv_from_scheduled,
    _cpu_familia,
    _validate_ac_adm_sobreposicao,
)

__all__ = [
    "_classificar_margem",
    "_get_bdi_value",
    "_resolve_bdi_full",
    "_resolve_bdi_rates",
    "_resolve_custo_deficit_estoque_externo",
    "_resolve_custo_equipe_agregado",
    "_build_activity_direct_cost",
    "_build_custo_categorial_bottom_up",
    "_build_custos_atividades",
    "_build_diagnostico_lesao",
    "_cat_accumulate_equipe_heuristica",
    "_cat_accumulate_equipe_inst",
    "_cat_accumulate_equipes_sem_particao",
    "_cat_accumulate_particao",
    "_cat_find_part_by_item",
    "_catv_from_equipes",
    "_catv_from_scheduled",
    "_cpu_familia",
    "_lesao_aggregates",
    "_lesao_from_sched",
    "_validate_ac_adm_sobreposicao",
]
