"""Skill 10 — Adapter de Saída (gera JSON + Excel .xlsm).

Skill 10 produz o output principal:
1. JSON estruturado (para validação, logs, API)
2. Excel .xlsm auditável (para stakeholders, relatórios)

Estrutura Excel gerada:
  - RESUMO: metadados do projeto + indicadores financeiros
  - PLANEJAMENTO: itens da EAP com preços, BDI, subtotais
  - EQUIPES: composição, custos e ponto de equilíbrio
  - INDIRETOS: custos indiretos por categoria
  - RESULTADO: resultado financeiro consolidado
"""

from ._artefatos_bytes import (  # ty: ignore[import-not-found]
    _gerar_excel_bytes,
    _gerar_live_model,
    _gerar_memorial_json_bytes,
)
from ._cash_flow import _fmt_mes, _next_month, _week_to_month  # ty: ignore[import-not-found]
from ._compressao_cronograma import (  # ty: ignore[import-not-found]
    _rcc_add_predecessor,
    _rcc_build_contratos_dict,
    _rcc_build_dag,
    _rcc_build_pool,
    _rcc_build_precedencias,
    _rcc_build_schedule_output,
    _rcc_build_scheduled_activities,
    _rcc_compute_preco_venda,
    _rcc_prepare_context,
    _rcc_serialize_itens,
    _rcc_serialize_relatorio,
    _rra_build_compressao_cronograma,
    _rra_build_decomposicao_pool,
)
from ._equipes_indiretos import (  # ty: ignore[import-not-found]
    _build_equipe_rows,
    _build_indireto_rows,
)
from ._executivo import build_relatorio_executivo  # ty: ignore[import-not-found]
from ._graficos import (  # ty: ignore[import-not-found]
    _bgs_accumulate_equip_by_id,
    _bgs_accumulate_mo_by_funcao,
    _bgs_accumulate_week,
    _bgs_build_graficos_dict,
    _bgs_gantt_task,
    _bgs_get_equipe,
    _bgs_min_units,
    _bgs_normalize_funcao_label,
    _bgs_series_section,
    _build_graficos_section,
)
from ._planejamento import (  # ty: ignore[import-not-found]
    _MESES_PT,
    _add_criticidade_validacoes,
    _build_planejamento_row,
    _build_planejamento_rows,
)
from ._relatorio_pe import (  # ty: ignore[import-not-found]
    _rra_build_criticidade_lookup,
)
from ._relatorio_resultado import (  # ty: ignore[import-not-found]
    _rra_build_actionable_insights,
    _rra_build_relatorio,
    _rra_build_resultado_section,
)

__all__ = [
    "_MESES_PT",
    "_add_criticidade_validacoes",
    "_bgs_accumulate_equip_by_id",
    "_bgs_accumulate_mo_by_funcao",
    "_bgs_accumulate_week",
    "_bgs_build_graficos_dict",
    "_bgs_gantt_task",
    "_bgs_get_equipe",
    "_bgs_min_units",
    "_bgs_normalize_funcao_label",
    "_bgs_series_section",
    "_build_equipe_rows",
    "_build_graficos_section",
    "_build_indireto_rows",
    "_build_planejamento_row",
    "_build_planejamento_rows",
    "_fmt_mes",
    "_gerar_excel_bytes",
    "_gerar_live_model",
    "_gerar_memorial_json_bytes",
    "_next_month",
    "_rcc_add_predecessor",
    "_rcc_build_contratos_dict",
    "_rcc_build_dag",
    "_rcc_build_pool",
    "_rcc_build_precedencias",
    "_rcc_build_schedule_output",
    "_rcc_build_scheduled_activities",
    "_rcc_compute_preco_venda",
    "_rcc_prepare_context",
    "_rcc_serialize_itens",
    "_rcc_serialize_relatorio",
    "_rra_build_actionable_insights",
    "_rra_build_compressao_cronograma",
    "_rra_build_criticidade_lookup",
    "_rra_build_decomposicao_pool",
    "_rra_build_relatorio",
    "_rra_build_resultado_section",
    "_week_to_month",
    "build_relatorio_executivo",
]
