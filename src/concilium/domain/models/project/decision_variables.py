from __future__ import annotations

from pydantic import BaseModel


class DecisionVariables(BaseModel):
    dv1_crew_template: dict[str, str] | None = None  # {atividade_id: template_id}
    dv2_num_equipes: dict[str, dict[str, int]] | None = None  # {atividade_id: {periodo: count}}
    dv3_start_offset: dict[str, int] | None = None  # {atividade_id: offset_days}
    # dv4_indirect_policy (lean/standard/robust) scaled the float indirects; removed in #234 (P23 N43).


__all__ = ["DecisionVariables"]
