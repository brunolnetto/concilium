"""Consumo físico de diesel por (atividade, semana), em litros (#234, W5).

Grandeza física pura: ``consumo_litros_hora × num_unidades`` dos equipamentos da equipe,
vezes as horas semanais do regime de trabalho do projeto, o número de equipes e a
eficiência de cada semana do cronograma. Não lê custo nem preço. Sem regime de trabalho
declarado (horas/semana nulas) não há consumo calculável e o resultado é vazio.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any


def horas_semana_regime(canonical: Any) -> float:
    """Horas por semana do regime de trabalho declarado no projeto (0 se ausente)."""
    regime = getattr(getattr(canonical, "projeto", None), "regime_trabalho", None)
    return float((getattr(regime, "horas_dia", 0) or 0) * (getattr(regime, "dias_semana", 0) or 0))


def _litros_hora_equipe(equipe: Any) -> float:
    return sum(
        float(getattr(eq, "consumo_litros_hora", 0.0) or 0.0) * float(getattr(eq, "num_unidades", 0) or 0)
        for eq in getattr(equipe, "equipamentos", None) or []
    )


def litros_diesel_por_atividade_semana(canonical: Any) -> dict[tuple[str, str], float]:
    """Litros de diesel por (atividade, semana ISO), a partir de equipes × cronograma × regime."""
    cronograma = getattr(canonical, "cronograma", None)
    atividades = getattr(cronograma, "scheduled_activities", None) or []
    horas_semana = horas_semana_regime(canonical)
    if not atividades or horas_semana <= 0:
        return {}
    equipes = {e.item_id: e for e in getattr(canonical, "equipes_diretas", None) or []}
    litros: dict[tuple[str, str], float] = defaultdict(float)
    for sa in atividades:
        equipe = equipes.get(sa.activity_id)
        if equipe is None:
            continue
        litros_hora = _litros_hora_equipe(equipe)
        if litros_hora <= 0:
            continue
        for semana_iso, dist in (getattr(sa, "distribuicao_semanal", None) or {}).items():
            n_equipes = float(getattr(dist, "num_equipes", 0) or 0)
            if n_equipes <= 0:
                continue
            eficiencia = float(getattr(dist, "eficiencia", 1.0) or 1.0)
            litros[(str(sa.activity_id), str(semana_iso))] += litros_hora * horas_semana * n_equipes * eficiencia
    return dict(litros)


def litros_diesel_por_semana(canonical: Any) -> dict[str, float]:
    """Litros de diesel por semana ISO (soma sobre as atividades)."""
    por_semana: dict[str, float] = defaultdict(float)
    for (_atividade, semana_iso), litros in litros_diesel_por_atividade_semana(canonical).items():
        por_semana[semana_iso] += litros
    return dict(por_semana)
