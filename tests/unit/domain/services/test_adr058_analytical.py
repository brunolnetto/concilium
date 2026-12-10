"""Tests for ADR-058: Analytical richness of the ontological space.

Covers (the ABC curve is exact since #230: tests/unit/application/scheduling/test_exact_abc_curve_parity.py):
- AgregacaoSemanalEquipamentos / build_recursos_ativos_semanais: physical counts per week
  (the cost S-curve is exact since #231: tests/unit/application/scheduling/test_exact_s_curve_parity.py)
"""

from __future__ import annotations

from concilium.domain.services.analytics.recursos_ativos_builder import build_recursos_ativos_semanais

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_canonical(with_schedule: bool = True):
    from concilium.application.skills import run_escopo_e_eap

    inputs = {
        "nome": "Test ADR-058",
        "tipo_obra": "terraplenagem",
        "localizacao": "BR",
        "coordenadas": {"lat": 0.0, "lng": 0.0},
        "regime_trabalho": {"dias_semana": 6, "horas_dia": 8},
        "data_inicio": "2026-06-01",
        "data_termino": "2027-06-01",
        "eap": [
            {
                "item_id": "eap-01",
                "ordem": 1,
                "cpu_id": "CPU-A",
                "descricao": "Escavacao",
                "unidade": "m3",
                "quantitativo": 50000.0,
            },
            {
                "item_id": "eap-02",
                "ordem": 2,
                "cpu_id": "CPU-B",
                "descricao": "Compactacao",
                "unidade": "m3",
                "quantitativo": 30000.0,
            },
        ],
        "contexto_id": "test",
        "snapshot_catalogo_id": "snap",
        "snapshot_perfil_id": "snap",
    }
    canonical = run_escopo_e_eap(None, inputs).canonical

    # Inject equipes_diretas manually for testing
    from concilium.domain.models.canonical import EquipamentoEquipeDireta, EquipeDireta, FuncaoEquipeDireta

    equipes = [
        EquipeDireta(
            equipe_id="eq-01",
            item_id="eap-01",
            cpu_id="CPU-A",
            nome="Equipe A",
            funcoes=[
                FuncaoEquipeDireta(
                    funcao_id="MO-OPER-ESCAV",
                    descricao="Operador Escavadeira",
                    num_pessoas=1,
                    custo_mensal_unitario=12000.0,
                ),
                FuncaoEquipeDireta(
                    funcao_id="MO-AJUDANTE", descricao="Ajudante", num_pessoas=3, custo_mensal_unitario=4000.0
                ),
            ],
            equipamentos=[
                EquipamentoEquipeDireta(
                    equip_id="EQ-ESCAV-38T",
                    descricao="Escavadeira 38T",
                    num_unidades=1,
                    custo_mensal=35000.0,
                    custo_combustivel_mensal=8000.0,
                ),
            ],
            custo_mao_obra_mensal=24000.0,
            custo_equipamentos_mensal=35000.0,
            custo_combustivel_total_mensal=8000.0,
            custo_fixo_mensal=67000.0,
            permanencia_meses=4.0,
            custo_total=268000.0,
        ),
        EquipeDireta(
            equipe_id="eq-02",
            item_id="eap-02",
            cpu_id="CPU-B",
            nome="Equipe B",
            funcoes=[
                FuncaoEquipeDireta(
                    funcao_id="MO-OPER-TRATOR",
                    descricao="Operador Trator",
                    num_pessoas=1,
                    custo_mensal_unitario=10000.0,
                ),
            ],
            equipamentos=[
                EquipamentoEquipeDireta(
                    equip_id="EQ-ESCAV-38T",
                    descricao="Escavadeira 38T",
                    num_unidades=1,
                    custo_mensal=35000.0,
                    custo_combustivel_mensal=6000.0,
                ),
                EquipamentoEquipeDireta(
                    equip_id="EQ-TRATOR", descricao="Trator Esteira", num_unidades=1, custo_mensal=28000.0
                ),
            ],
            custo_mao_obra_mensal=10000.0,
            custo_equipamentos_mensal=63000.0,
            custo_combustivel_total_mensal=6000.0,
            custo_fixo_mensal=73000.0,
            permanencia_meses=3.0,
            custo_total=219000.0,
        ),
    ]
    canonical = canonical.model_copy(update={"equipes_diretas": equipes})

    if with_schedule:
        from concilium.domain.models.canonical import Cronograma, DistribuicaoSemanal, ScheduledActivityCanonical

        sched_activities = [
            ScheduledActivityCanonical(
                activity_id="eap-01",
                start_week=0,
                end_week=15,
                duration_weeks=16,
                distribuicao_semanal={
                    f"2026-W{w + 24:02d}": DistribuicaoSemanal(
                        num_equipes=3,
                        qtd_executada=3125.0,
                        qtd_acumulada=3125.0 * (w + 1),
                        pct=3125.0 * (w + 1) / 50000.0,
                    )
                    for w in range(16)
                },
            ),
            ScheduledActivityCanonical(
                activity_id="eap-02",
                start_week=10,
                end_week=21,
                duration_weeks=12,
                distribuicao_semanal={
                    f"2026-W{w + 34:02d}": DistribuicaoSemanal(
                        num_equipes=2,
                        qtd_executada=2500.0,
                        qtd_acumulada=2500.0 * (w + 1),
                        pct=2500.0 * (w + 1) / 30000.0,
                    )
                    for w in range(12)
                },
            ),
        ]
        cronograma = Cronograma(
            algorithm="manual_allocation",
            quality_score=1.0,
            makespan_weeks=22,
            is_feasible=True,
            scheduled_activities=sched_activities,
        )
        canonical = canonical.model_copy(update={"cronograma": cronograma})

    return canonical


# ---------------------------------------------------------------------------
# build_recursos_ativos_semanais — contagens físicas (a curva S de custo é exata, #231)
# ---------------------------------------------------------------------------


class TestRecursosAtivosSemanais:
    def test_builds_one_row_per_scheduled_week(self):
        rows = build_recursos_ativos_semanais(_make_canonical(with_schedule=True))
        assert [r.semana_iso for r in rows] == sorted({f"2026-W{w:02d}" for w in [*range(24, 40), *range(34, 46)]})
        assert [r.semana_offset for r in rows] == list(range(len(rows)))

    def test_counts_are_hand_checked(self):
        rows = {r.semana_iso: r for r in build_recursos_ativos_semanais(_make_canonical(with_schedule=True))}
        # W24: só eap-01 com 3 equipes x 1 escavadeira
        assert (rows["2026-W24"].n_equipes_totais, rows["2026-W24"].equipamentos_ativos) == (3, {"EQ-ESCAV-38T": 3})
        # W34: eap-01 (3 equipes) + eap-02 (2 equipes x escavadeira + trator)
        w34 = rows["2026-W34"]
        assert w34.n_equipes_totais == 5
        assert w34.equipamentos_ativos == {"EQ-ESCAV-38T": 5, "EQ-TRATOR": 2}
        assert w34.n_equipamentos_unicos == 2

    def test_counts_are_integral_and_serialize_without_warnings(self):
        from pydantic import TypeAdapter

        from concilium.domain.models.analytics.analitica import AgregacaoSemanalEquipamentos

        rows = build_recursos_ativos_semanais(_make_canonical(with_schedule=True))
        assert all(type(r.n_equipes_totais) is int and type(r.n_equipamentos_unicos) is int for r in rows)
        assert all(type(u) is int for r in rows for u in r.equipamentos_ativos.values())
        adapter = TypeAdapter(tuple[AgregacaoSemanalEquipamentos, ...])
        restored = adapter.validate_json(adapter.dump_json(rows, warnings="error"))
        assert restored == rows

    def test_no_monetary_field(self):
        from dataclasses import fields

        from concilium.domain.models.analytics.analitica import AgregacaoSemanalEquipamentos

        assert not [f.name for f in fields(AgregacaoSemanalEquipamentos) if "custo" in f.name]

    def test_legacy_s_curve_is_dropped_on_read(self):
        canonical = _make_canonical(with_schedule=True)
        data = canonical.model_dump(mode="json")
        data["s_curve"] = {"agregacao_semanal": [], "custo_semanal": [1e9]}
        loaded = type(canonical).model_validate(data)
        assert "s_curve" not in loaded.model_dump()

    def test_empty_schedule_returns_no_rows(self):
        assert build_recursos_ativos_semanais(_make_canonical(with_schedule=False)) == ()

    def test_blank_equip_id_is_not_counted(self):
        from concilium.domain.models.canonical import EquipamentoEquipeDireta

        canonical = _make_canonical(with_schedule=True)
        equipes = list(canonical.equipes_diretas)
        equipes[0] = equipes[0].model_copy(
            update={"equipamentos": [EquipamentoEquipeDireta(equip_id="", descricao="Sem ID", num_unidades=1)]}
        )
        rows = build_recursos_ativos_semanais(canonical.model_copy(update={"equipes_diretas": equipes}))
        w24 = next(r for r in rows if r.semana_iso == "2026-W24")
        assert w24.equipamentos_ativos == {} and w24.n_equipes_totais == 3
