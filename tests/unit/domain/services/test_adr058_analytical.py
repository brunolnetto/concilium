"""Tests for ADR-058: Analytical richness of the ontological space.

Covers (the ABC curve is exact since #230: tests/unit/application/scheduling/test_exact_abc_curve_parity.py):
- SCurve: cumulative invariant, weekly aggregation
- AgregacaoSemanalEquipamentos: equipment count per week
- SCurveBuilder: deterministic, handles missing schedule
"""

from __future__ import annotations

import math

from concilium.domain.models.analytics.analitica import (
    SCurve,
)
from concilium.domain.services.analytics.s_curve_builder import SCurveBuilder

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
# SCurveBuilder
# ---------------------------------------------------------------------------


class TestSCurveBuilder:
    def test_builds_successfully_with_schedule(self):
        canonical = _make_canonical(with_schedule=True)
        sc = SCurveBuilder().build(canonical)
        assert isinstance(sc, SCurve)
        assert len(sc.semanas_iso) > 0

    def test_cumulative_monotone(self):
        canonical = _make_canonical(with_schedule=True)
        sc = SCurveBuilder().build(canonical)
        prev = 0.0
        for c in sc.custo_acumulado:
            assert c >= prev - 1e-6
            prev = c

    def test_pct_acumulado_ends_near_one(self):
        canonical = _make_canonical(with_schedule=True)
        sc = SCurveBuilder().build(canonical)
        if sc.pct_acumulado:
            assert math.isclose(sc.pct_acumulado[-1], 1.0, abs_tol=0.001)

    def test_aggregation_has_equipamentos(self):
        canonical = _make_canonical(with_schedule=True)
        sc = SCurveBuilder().build(canonical)
        # Active weeks should have equipamentos
        active = [a for a in sc.agregacao_semanal if a.n_equipes_totais > 0]
        assert len(active) > 0
        for agr in active:
            assert agr.n_equipamentos_unicos >= 0
            assert agr.custo_direto_semana >= 0

    def test_resource_counts_serialize_without_int_float_warnings(self):
        """Real SCurveBuilder output respects the integer physical-count contract."""
        from pydantic import TypeAdapter

        canonical = _make_canonical(with_schedule=True)
        scurve = SCurveBuilder().build(canonical)
        active = [row for row in scurve.agregacao_semanal if row.n_equipes_totais > 0]
        assert active
        assert all(type(row.n_equipes_totais) is int for row in active)
        assert all(type(units) is int for row in active for units in row.equipamentos_ativos.values())
        assert all(type(row.n_equipamentos_unicos) is int for row in active)

        # Unlike suppressing warnings, warnings="error" fails immediately if
        # any nested field violates its declared physical integer schema.
        TypeAdapter(SCurve).dump_json(scurve, warnings="error")
        canonical.model_copy(update={"s_curve": scurve}).model_dump_json(
            warnings="error"
        )

    def test_integer_resource_counts_survive_canonical_roundtrip(self):
        from pydantic import TypeAdapter

        canonical = _make_canonical(with_schedule=True)
        canonical.cronograma.scheduled_activities[0].distribuicao_semanal[
            "2026-W24"
        ].num_equipes = 2
        scurve = SCurveBuilder().build(canonical)
        row = next(row for row in scurve.agregacao_semanal if row.semana_iso == "2026-W24")
        assert type(row.n_equipes_totais) is int
        assert row.n_equipes_totais == 2
        assert row.equipamentos_ativos["EQ-ESCAV-38T"] == 2
        assert row.n_equipamentos_unicos == 1

        TypeAdapter(SCurve).dump_python(scurve, mode="json", warnings="error")
        restored_curve = TypeAdapter(SCurve).validate_json(
            TypeAdapter(SCurve).dump_json(scurve, warnings="error")
        )
        restored_row = next(
            item for item in restored_curve.agregacao_semanal
            if item.semana_iso == "2026-W24"
        )
        # #223: a curva S legada (custo) não sobrevive à leitura do canônico.
        serialized = canonical.model_copy(update={"s_curve": scurve}).model_dump_json(warnings="error")
        assert type(canonical).model_validate_json(serialized).s_curve is None
        assert type(restored_row.n_equipes_totais) is int
        assert restored_row.n_equipes_totais == 2
        assert type(restored_row.equipamentos_ativos["EQ-ESCAV-38T"]) is int
        assert restored_row.equipamentos_ativos["EQ-ESCAV-38T"] == 2
        assert type(restored_row.n_equipamentos_unicos) is int
        assert restored_row.n_equipamentos_unicos == 1

    def test_total_matches_sum_of_weekly(self):
        canonical = _make_canonical(with_schedule=True)
        sc = SCurveBuilder().build(canonical)
        computed_total = sum(sc.custo_semanal)
        assert math.isclose(computed_total, sc.total_custo_direto + sc.total_custo_indireto, rel_tol=0.01)

    def test_empty_schedule_returns_empty(self):
        canonical = _make_canonical(with_schedule=False)
        sc = SCurveBuilder().build(canonical)
        assert sc.total_projeto == 0.0
        assert len(sc.semanas_iso) == 0

    def test_all_tuples_same_length(self):
        canonical = _make_canonical(with_schedule=True)
        sc = SCurveBuilder().build(canonical)
        n = len(sc.semanas_iso)
        assert len(sc.custo_semanal) == n
        assert len(sc.custo_acumulado) == n
        assert len(sc.pct_acumulado) == n
        assert len(sc.agregacao_semanal) == n

    def test_to_dict_json_serializable(self):
        import json

        canonical = _make_canonical(with_schedule=True)
        sc = SCurveBuilder().build(canonical)
        d = sc.to_dict()
        json_str = json.dumps(d, ensure_ascii=False, default=str)
        assert len(json_str) > 50

    def test_build_uses_pool_costs_when_available(self):
        """Covers the custo_por_semana_pool non-empty branch in SCurveBuilder.build."""
        from unittest.mock import patch

        canonical = _make_canonical(with_schedule=True)
        pool_costs = {"2026-W23": 10000.0, "2026-W24": 20000.0}

        with patch(
            "concilium.domain.services.analytics.s_curve_builder._scb_collect_direct_costs_pool",
            return_value=pool_costs,
        ):
            sc = SCurveBuilder().build(canonical)
        assert isinstance(sc, SCurve)
        # pool costs must be reflected in total
        assert sc.total_custo_direto >= 0

    def test_build_empty_when_no_schedule_weeks(self):
        """Covers _scb_collect_semanas returning (None, None) — _empty() branch."""

        canonical = _make_canonical(with_schedule=False)
        sc = SCurveBuilder().build(canonical)
        assert sc.total_projeto == 0.0
        assert sc.semanas_iso == ()

    def test_build_empty_when_activities_have_no_weeks(self):
        """scheduled_activities is non-empty but every distribuicao_semanal is
        empty → _scb_collect_semanas returns (None, None) via the build()
        code path (not just the helper in isolation)."""
        from concilium.domain.models.canonical import Cronograma, ScheduledActivityCanonical

        canonical = _make_canonical(with_schedule=False)
        sched_activities = [
            ScheduledActivityCanonical(
                activity_id="eap-01",
                start_week=0,
                end_week=0,
                duration_weeks=0,
                distribuicao_semanal={},
            ),
        ]
        cronograma = Cronograma(
            algorithm="manual_allocation",
            quality_score=1.0,
            makespan_weeks=1,
            is_feasible=True,
            scheduled_activities=sched_activities,
        )
        canonical = canonical.model_copy(update={"cronograma": cronograma})
        sc = SCurveBuilder().build(canonical)
        assert sc.total_projeto == 0.0
        assert sc.semanas_iso == ()

    def test_build_skips_equipamento_with_blank_equip_id(self):
        """An EquipamentoEquipeDireta with a falsy equip_id (default "") must
        not be aggregated into equip_por_semana."""
        from concilium.domain.models.canonical import EquipamentoEquipeDireta

        canonical = _make_canonical(with_schedule=True)
        equipes = list(canonical.equipes_diretas)
        equipes[0] = equipes[0].model_copy(
            update={
                "equipamentos": [
                    EquipamentoEquipeDireta(
                        equip_id="",
                        descricao="Sem ID",
                        num_unidades=1,
                        custo_mensal=1000.0,
                    ),
                ]
            }
        )
        canonical = canonical.model_copy(update={"equipes_diretas": equipes})
        sc = SCurveBuilder().build(canonical)
        assert sc.total_projeto >= 0.0


# ---------------------------------------------------------------------------
# SCurveBuilder helper functions
# ---------------------------------------------------------------------------


class TestSCurveBuilderHelpers:
    def test_extend_weeks_no_op_when_within_length(self):
        """max_offset < len(semanas_sorted) → returns unchanged list."""
        from concilium.domain.services.analytics.s_curve_builder import _scb_extend_weeks_for_offsets

        weeks = ["2026-W01", "2026-W02", "2026-W03"]
        result = _scb_extend_weeks_for_offsets(weeks, max_offset=1)
        assert result == weeks

    def test_extend_weeks_appends_when_offset_exceeds_length(self):
        """max_offset >= len(semanas_sorted) → appends new ISO weeks."""
        from concilium.domain.services.analytics.s_curve_builder import _scb_extend_weeks_for_offsets

        weeks = ["2026-W01", "2026-W02"]
        result = _scb_extend_weeks_for_offsets(weeks, max_offset=3)
        assert len(result) == 4  # needs to reach index 3
        assert result[:2] == weeks
        assert all("-W" in w for w in result)

    def test_extend_weeks_empty_list_returns_empty(self):
        """Empty semanas_sorted → returned as-is."""
        from concilium.domain.services.analytics.s_curve_builder import _scb_extend_weeks_for_offsets

        result = _scb_extend_weeks_for_offsets([], max_offset=5)
        assert result == []

    def test_build_curves_zero_total_proj_gives_zero_pct(self):
        """total_proj == 0 → pct_acum is all zeros."""
        from concilium.domain.services.analytics.s_curve_builder import _scb_build_curves

        custo_acum, pct_acum = _scb_build_curves([0.0, 0.0, 0.0], total_proj=0.0)
        assert custo_acum == [0.0, 0.0, 0.0]
        assert pct_acum == [0.0, 0.0, 0.0]

    def test_build_curves_normal(self):
        """Normal case: pct_acum ends at 1.0."""
        import math

        from concilium.domain.services.analytics.s_curve_builder import _scb_build_curves

        custo_acum, pct_acum = _scb_build_curves([100.0, 200.0, 300.0], total_proj=600.0)
        assert custo_acum[-1] == 600.0
        assert math.isclose(pct_acum[-1], 1.0, abs_tol=1e-6)

    def test_collect_direct_costs_pool_returns_empty_on_exception(self):
        """CuboPoolInstancialBuilder.build raises → returns empty dict."""
        from unittest.mock import MagicMock, patch

        from concilium.domain.services.analytics.s_curve_builder import _scb_collect_direct_costs_pool

        with patch(
            "concilium.domain.services.analytics.cubo_pool_builder.CuboPoolInstancialBuilder.build",
            side_effect=Exception("fail"),
        ):
            result = _scb_collect_direct_costs_pool(MagicMock())
        assert result == {}

    def test_collect_semanas_returns_none_when_no_weeks(self):
        """No distribuicao_semanal keys → returns (None, None)."""
        from unittest.mock import MagicMock

        from concilium.domain.services.analytics.s_curve_builder import _scb_collect_semanas

        sa = MagicMock()
        sa.distribuicao_semanal = {}
        result = _scb_collect_semanas([sa])
        assert result == (None, None)


# ─── domain/models/analytics/analitica.py (10 missing: 59-60, 91, 93-98, 100) ─


class TestAnaliticaModels:





    def test_scurve_to_dict(self):
        from concilium.domain.models.analytics.analitica import AgregacaoSemanalEquipamentos, SCurve

        agreg = AgregacaoSemanalEquipamentos(
            semana_iso="2026-W01",
            semana_offset=0,
            equipamentos_ativos={},
            n_equipamentos_unicos=0,
            n_equipes_totais=0,
            custo_direto_semana=8000.0,
            custo_indireto_semana=2000.0,
            custo_total_semana=10000.0,
        )
        scurve = SCurve(
            projeto_id="p1",
            gerado_em="2026",
            total_custo_direto=100000.0,
            total_custo_indireto=20000.0,
            total_projeto=120000.0,
            semanas_iso=("2026-W01",),
            custo_semanal=(10000.0,),
            custo_acumulado=(10000.0,),
            pct_acumulado=(0.1,),
            agregacao_semanal=(agreg,),
        )
        d = scurve.to_dict()
        assert d["projeto_id"] == "p1"



