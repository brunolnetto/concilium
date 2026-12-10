"""Recursos ativos por semana — contagens físicas inteiras (ADR-058 D3, #121/#123).

Para cada semana ISO com atividade programada: equipes físicas totais e unidades de
equipamento ativas (``num_unidades × num_equipes``). Não há valores monetários aqui; a
curva S de custo é exata e vem dos saldos do P20 (P23 N16, #231).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from concilium.domain.models.analytics.analitica import AgregacaoSemanalEquipamentos


def build_recursos_ativos_semanais(canonical_in: Any) -> tuple[AgregacaoSemanalEquipamentos, ...]:
    """Agregação semanal física a partir do cronograma e das equipes diretas."""
    cronograma = getattr(canonical_in, "cronograma", None)
    atividades = list(getattr(cronograma, "scheduled_activities", None) or [])
    equipes = {e.item_id: e for e in (getattr(canonical_in, "equipes_diretas", None) or [])}
    equip_por_semana: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    n_equipes_por_semana: dict[str, int] = defaultdict(int)
    semanas: set[str] = set()
    for sa in atividades:
        semanas.update(sa.distribuicao_semanal.keys())
        equipe = equipes.get(sa.activity_id)
        if equipe is None:
            continue
        for semana_iso, dist in sa.distribuicao_semanal.items():
            n = dist.num_equipes
            if n <= 0:
                continue
            n_equipes_por_semana[semana_iso] += n
            for eq in equipe.equipamentos:
                if eq.equip_id:
                    equip_por_semana[semana_iso][eq.equip_id] += eq.num_unidades * n
    agregacoes = []
    for offset, semana_iso in enumerate(sorted(semanas)):
        equips = dict(equip_por_semana[semana_iso])
        agregacoes.append(
            AgregacaoSemanalEquipamentos(
                semana_iso=semana_iso,
                semana_offset=offset,
                equipamentos_ativos=equips,
                n_equipamentos_unicos=len([k for k, v in equips.items() if v > 0]),
                n_equipes_totais=n_equipes_por_semana[semana_iso],
            )
        )
    return tuple(agregacoes)
