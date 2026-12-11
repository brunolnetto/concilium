"""Skill 05 — resumo de utilização alinhado à testemunha exata P16.

O custo MO/EQ por atividade não é mais gravado na equipe (``custo_inst_*`` removido,
#234): o custo exato por atividade é derivado sob demanda das testemunhas P16 (N20).
"""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction

from concilium.domain.models.canonical import ResumoUtilizacaoContrato


def resumo_alinhado_a_testemunha_p16(
    resumo: ResumoUtilizacaoContrato, witness: Mapping[str, object]
) -> ResumoUtilizacaoContrato:
    """Utilization summary consistent with the exact P16 witness (audited by V3).

    The legacy summary assumes every contracted unit is present for the whole
    contract; P16 brings units in only when demand needs them. Active and
    standby machine-weeks and the standby cost come from the witness; the rate
    and status are recomputed from them. Instance-level legacy detail is kept.
    """
    demand, standby = witness.get("demand"), witness.get("standby")
    costs = witness.get("costs")
    if not isinstance(demand, list) or not isinstance(standby, list) or not isinstance(costs, Mapping):
        raise ValueError(f"{resumo.contrato_id}: P16 witness lacks demand/standby/costs")
    used, idle = sum(demand), sum(standby)
    available = resumo.machine_weeks_disponiveis
    rate = round(used / available * 100, 1) if available > 0 else 100.0
    status = "OK" if rate >= 65.0 else "AVISO" if rate >= 35.0 else "CRITICO"
    return resumo.model_copy(update={
        "machine_weeks_usados": used,
        "machine_weeks_standby": idle,
        "custo_standby_total": round(float(Fraction(str(costs.get("standby")))), 2),
        "taxa_utilizacao_pct": rate,
        "status_utilizacao": status,
    })
