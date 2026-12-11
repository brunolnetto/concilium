"""Canônico mínimo com equipes e cronograma, compartilhado por testes de projeção e resultado.

Extraído do antigo test_cubo_analitico.py quando o cubo analítico legado foi removido (#234).
"""

from __future__ import annotations


def _make_canonical(n_atividades: int = 2, with_schedule: bool = True):
    from concilium.application.skills import run_escopo_e_eap
    from concilium.domain.models.canonical import (
        Cronograma,
        DistribuicaoSemanal,
        EquipamentoEquipeDireta,
        EquipeDireta,
        FuncaoEquipeDireta,
        ScheduledActivityCanonical,
    )

    eap = [
        {
            "item_id": f"eap-{i:02d}",
            "ordem": i,
            "cpu_id": f"CPU-{i}",
            "descricao": f"Atividade {i}",
            "unidade": "m3",
            "quantitativo": 10000.0 * i,
        }
        for i in range(1, n_atividades + 1)
    ]
    inputs = {
        "nome": "Test Cubo",
        "tipo_obra": "terraplenagem",
        "localizacao": "BR",
        "coordenadas": {"lat": 0, "lng": 0},
        "regime_trabalho": {"dias_semana": 6, "horas_dia": 8},
        "data_inicio": "2026-06-01",
        "data_termino": "2027-12-31",
        "eap": eap,
        "contexto_id": "test",
        "snapshot_catalogo_id": "s",
        "snapshot_perfil_id": "s",
    }
    canonical = run_escopo_e_eap(None, inputs).canonical

    equipes = []
    for i in range(1, n_atividades + 1):
        equipes.append(
            EquipeDireta(
                equipe_id=f"eq-{i:02d}",
                item_id=f"eap-{i:02d}",
                cpu_id=f"CPU-{i}",
                funcoes=[FuncaoEquipeDireta(funcao_id="MO-OPER", num_pessoas=1, custo_mensal_unitario=12000.0)],
                equipamentos=[
                    EquipamentoEquipeDireta(
                        equip_id="EQ-ESCAV", num_unidades=1, custo_mensal=35000.0, custo_combustivel_mensal=8000.0
                    ),
                ],
                custo_mao_obra_mensal=12000.0,
                custo_equipamentos_mensal=35000.0,
                custo_combustivel_total_mensal=8000.0,
                custo_material_mensal=2000.0,
                custo_fixo_mensal=57000.0,
                permanencia_meses=3.0,
                custo_total=171000.0,
            )
        )

    if with_schedule:
        n_weeks = 12
        sched = []
        for i in range(1, n_atividades + 1):
            start = (i - 1) * 6
            end = start + n_weeks - 1
            dist_sem = {}
            for w in range(n_weeks):
                sem = f"2026-W{start + w + 24:02d}"
                dist_sem[sem] = DistribuicaoSemanal(
                    num_equipes=2,
                    qtd_executada=833.0,
                    qtd_acumulada=833.0 * (w + 1),
                    pct=0.1,
                )
            sched.append(
                ScheduledActivityCanonical(
                    activity_id=f"eap-{i:02d}",
                    start_week=start,
                    end_week=end,
                    duration_weeks=n_weeks,
                    distribuicao_semanal=dist_sem,
                )
            )
        cronograma = Cronograma(
            algorithm="manual_allocation",
            quality_score=1.0,
            makespan_weeks=n_atividades * 6 + n_weeks,
            is_feasible=True,
            scheduled_activities=sched,
        )
        canonical = canonical.model_copy(update={"equipes_diretas": equipes, "cronograma": cronograma})
    else:
        canonical = canonical.model_copy(update={"equipes_diretas": equipes})

    return canonical

