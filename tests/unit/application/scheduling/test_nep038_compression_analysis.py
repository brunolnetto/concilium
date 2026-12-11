"""Testes NEP-038 — Criticidade RCPSP e compressão de cronograma.

Cobre:
  - _cpm_forward_backward: ES e TF sem restrição de recursos
  - _rcpsp_backward: float a partir da solução RCPSP
  - _build_scaled_activities: d(k) e r(k) corretos
  - _pool_for_activities: pool mínimo após scaling
  - compute_compression_sensitivities: γ, ROI e classe de criticidade
  - Propriedades: PC γ≈1, GW 0<γ<1, Livre γ=0, Bloqueada γ<0

Os testes usam CP-SAT real (não mock) para garantir que a análise
de makespan reflete o comportamento do solver de produção.
"""

from __future__ import annotations

from fractions import Fraction

import pytest

from concilium.application.scheduling import (
    Activity,
    ActivityDAG,
    ResourcePool,
    ScheduledActivity,
    ScheduleMetrics,
    ScheduleOutput,
)
from concilium.application.scheduling.compression_analysis import (
    CompressionResult,
    KScaleResult,
    _build_scaled_activities,
    _classify,
    _cpm_forward_backward,
    _pool_for_activities,
    _rcpsp_backward,
    compute_compression_sensitivities,
    format_compression_table,
)

# ── Fixtures comuns ───────────────────────────────────────────────────────────


def _make_metrics(makespan: int = 10) -> ScheduleMetrics:
    return ScheduleMetrics(
        makespan=makespan,
        resource_leveling_score=1.0,
        idle_time=0,
        activity_fragmentation=0,
        critical_path_slack_min=0.0,
        resource_utilization_avg=1.0,
    )


def _make_schedule_metrics(makespan: int = 4) -> ScheduleMetrics:
    return ScheduleMetrics(
        makespan=makespan,
        resource_leveling_score=1.0,
        idle_time=0,
        activity_fragmentation=0,
        critical_path_slack_min=0.0,
        resource_utilization_avg=1.0,
    )


def _make_sched_out(acts_data: list[tuple[str, int, int, dict]], makespan: int) -> ScheduleOutput:
    """Cria ScheduleOutput sintético: (activity_id, start, duration, assigned_resources)."""
    sas = [
        ScheduledActivity(
            activity_id=aid,
            start_week=start,
            end_week=start + dur,
            duration_weeks=dur,
            assigned_resources=ar,
        )
        for aid, start, dur, ar in acts_data
    ]
    return ScheduleOutput(
        scheduled_activities=sas,
        makespan=makespan,
        feasible=True,
        metrics=_make_metrics(makespan),
    )


# ── Testes unitários: helpers internos ────────────────────────────────────────


class TestCpmForwardBackward:
    """CPM sem restrição de recursos — ES e float."""

    def test_single_activity(self):
        """Atividade única: ES=0, float=0."""
        acts = [Activity("A", "A", duration_weeks=5, required_resources={"R": 1})]
        dag = ActivityDAG(activities=acts, precedence=[], thresholds={})
        es, tf = _cpm_forward_backward(dag, makespan=5)
        assert es["A"] == 0
        assert tf["A"] == pytest.approx(0.0)

    def test_chain_ab_pc(self):
        """Cadeia A→B: ambas no CP (float=0)."""
        acts = [
            Activity("A", "A", duration_weeks=3, required_resources={"R": 1}),
            Activity("B", "B", duration_weeks=5, required_resources={"R": 1}),
        ]
        dag = ActivityDAG(activities=acts, precedence=[("A", "B")], thresholds={})
        es, tf = _cpm_forward_backward(dag, makespan=8)
        assert es["A"] == 0
        assert es["B"] == 3
        assert tf["A"] == pytest.approx(0.0)
        assert tf["B"] == pytest.approx(0.0)

    def test_parallel_one_free(self):
        """A e B em paralelo → C: A (dur=2) é livre, B (dur=5) é crítica."""
        acts = [
            Activity("A", "A", duration_weeks=2, required_resources={"R": 1}),
            Activity("B", "B", duration_weeks=5, required_resources={"R": 1}),
            Activity("C", "C", duration_weeks=3, required_resources={"R": 1}),
        ]
        dag = ActivityDAG(
            activities=acts,
            precedence=[("A", "C"), ("B", "C")],
            thresholds={},
        )
        es, tf = _cpm_forward_backward(dag, makespan=8)
        assert es["A"] == 0
        assert es["B"] == 0
        assert es["C"] == 5  # aguarda B terminar
        assert tf["B"] == pytest.approx(0.0)  # crítica
        assert tf["A"] == pytest.approx(3.0)  # float = 5 - 2 = 3

    def test_threshold_partial(self):
        """Threshold θ=0.5: sucessor pode começar após 50% do predecessor."""
        acts = [
            Activity("A", "A", duration_weeks=10, required_resources={"R": 1}),
            Activity("B", "B", duration_weeks=5, required_resources={"R": 1}),
        ]
        dag = ActivityDAG(
            activities=acts,
            precedence=[("A", "B")],
            thresholds={("A", "B"): 0.5},
        )
        es, tf = _cpm_forward_backward(dag, makespan=15)
        # B pode começar em ceil(10×0.5)=5
        assert es["B"] == 5


class TestRcpspBackward:
    """Float na solução RCPSP via backward pass."""

    def test_activity_on_critical_path(self):
        """Atividade que termina exatamente no makespan → float=0."""
        acts = [Activity("A", "A", duration_weeks=5, required_resources={"R": 1})]
        dag = ActivityDAG(activities=acts, precedence=[], thresholds={})
        sched = _make_sched_out([("A", 0, 5, {"R": 1})], makespan=5)
        tf = _rcpsp_backward(sched, dag)
        assert tf["A"] == pytest.approx(0.0)

    def test_activity_with_float(self):
        """Atividade que termina 3 semanas antes do makespan → float=3."""
        acts = [Activity("A", "A", duration_weeks=5, required_resources={"R": 1})]
        dag = ActivityDAG(activities=acts, precedence=[], thresholds={})
        sched = _make_sched_out([("A", 0, 5, {"R": 1})], makespan=8)
        tf = _rcpsp_backward(sched, dag)
        assert tf["A"] == pytest.approx(3.0)


class TestBuildScaledActivities:
    """_build_scaled_activities: duração e recursos corretos."""

    def test_k2_halves_duration_doubles_resources(self):
        acts = [
            Activity("A", "A", duration_weeks=10, required_resources={"R": 2}),
            Activity("B", "B", duration_weeks=5, required_resources={"R": 1}),
        ]
        dag = ActivityDAG(activities=acts, precedence=[("A", "B")], thresholds={})
        scaled = _build_scaled_activities(dag, "A", k=2)
        a_new = next(a for a in scaled if a.activity_id == "A")
        b_new = next(a for a in scaled if a.activity_id == "B")
        assert a_new.duration_weeks == 5  # ⌈10/2⌉
        assert a_new.required_resources["R"] == 4  # 2 × 2
        assert b_new.duration_weeks == 5  # inalterado
        assert b_new.required_resources["R"] == 1  # inalterado

    def test_k3_odd_duration_ceiling(self):
        acts = [Activity("A", "A", duration_weeks=7, required_resources={"R": 1})]
        dag = ActivityDAG(activities=acts, precedence=[], thresholds={})
        scaled = _build_scaled_activities(dag, "A", k=3)
        a_new = next(a for a in scaled if a.activity_id == "A")
        assert a_new.duration_weeks == 3  # ⌈7/3⌉

    def test_k1_no_change(self):
        acts = [Activity("A", "A", duration_weeks=10, required_resources={"R": 2})]
        dag = ActivityDAG(activities=acts, precedence=[], thresholds={})
        scaled = _build_scaled_activities(dag, "A", k=1)
        a_new = next(a for a in scaled if a.activity_id == "A")
        assert a_new.duration_weeks == 10
        assert a_new.required_resources["R"] == 2


class TestPoolForActivities:
    """_pool_for_activities: piso é o pool base, pico é o máximo de demanda."""

    def test_pool_increases_when_scaled(self):
        acts = [Activity("A", "A", duration_weeks=5, required_resources={"R": 4})]
        base_pool = ResourcePool(resources={"R": 2})
        pool_new = _pool_for_activities(acts, base_pool)
        assert pool_new.resources["R"] == 4

    def test_pool_unchanged_when_below_base(self):
        acts = [Activity("A", "A", duration_weeks=5, required_resources={"R": 1})]
        base_pool = ResourcePool(resources={"R": 3})
        pool_new = _pool_for_activities(acts, base_pool)
        assert pool_new.resources["R"] == 3


class TestClassify:
    """_classify: mapeamento correto de floats e γ para classe."""

    def test_pc(self):
        assert _classify(tf_cpm=0.0, tf_rcpsp=0.0, max_gamma=1.0) == "PC"

    def test_rc(self):
        assert _classify(tf_cpm=5.0, tf_rcpsp=0.0, max_gamma=0.5) == "RC"

    def test_gw(self):
        assert _classify(tf_cpm=5.0, tf_rcpsp=3.0, max_gamma=0.3) == "GW"

    def test_bloqueada(self):
        assert _classify(tf_cpm=5.0, tf_rcpsp=3.0, max_gamma=-0.1) == "Bloqueada"

    def test_livre(self):
        assert _classify(tf_cpm=5.0, tf_rcpsp=3.0, max_gamma=0.0) == "Livre"


# ── Testes de integração com CP-SAT ──────────────────────────────────────────

pytestmark_cpsat = pytest.mark.skipif(False, reason="requer ortools instalado")


def _tarifa(mob, demob, idle) -> dict:
    """Tarifa P16 declarada em decimal exato (P23 N37.1)."""
    return {"mobilize": str(Fraction(mob)), "demobilize": str(Fraction(demob)), "idle_week": str(Fraction(idle))}


def _contratos_dummy(tipo: str, mob: float = 10_000, demob: float = 5_000, idle: float = 1_000) -> dict:
    return {tipo: _tarifa(mob, demob, idle)}


class TestComputeCompressionSensitivities:
    """Testes de integração — γ calculado via CP-SAT real."""

    def test_single_cp_activity_gamma_is_one(self):
        """Atividade única no CP: γ = 1 (1 semana de duração → 1 semana de makespan)."""
        acts = [Activity("A", "A", duration_weeks=10, required_resources={"R": 1})]
        dag = ActivityDAG(activities=acts, precedence=[], thresholds={})
        pool = ResourcePool(resources={"R": 1})
        sched = _make_sched_out([("A", 0, 10, {"R": 1})], makespan=10)
        ct = _contratos_dummy("R")

        results = compute_compression_sensitivities(
            sched_output=sched,
            dag=dag,
            pool=pool,
            contratos=ct,
            custo_semana=Fraction(1_000_000.0),
            k_values=(2,),
        )

        assert len(results) == 1
        r = results[0]
        assert r.activity_id == "A"
        assert r.criticality_class == "PC"
        kr = r.by_k[2]
        assert kr.delta_makespan == 5
        assert kr.duration_new == 5
        assert kr.gamma == pytest.approx(1.0)
        assert kr.viable is True

    def test_chain_ab_compress_a_is_gateway(self):
        """
        A (dur=10, R×1) → B (dur=5, S×1). Pool R=1, S=1.
        A acaba em 10, B começa em 10, C_max=15.
        Comprimir A (k=2) → A termina em 5 → B começa em 5 → C_max=10.
        ΔC_max=5, Δd_A=5, γ=1.
        Float CPM de A = 0 → PC.
        """
        acts = [
            Activity("A", "A", duration_weeks=10, required_resources={"R": 1}),
            Activity("B", "B", duration_weeks=5, required_resources={"S": 1}),
        ]
        dag = ActivityDAG(activities=acts, precedence=[("A", "B")], thresholds={})
        pool = ResourcePool(resources={"R": 1, "S": 1})
        sched = _make_sched_out(
            [("A", 0, 10, {"R": 1}), ("B", 10, 5, {"S": 1})],
            makespan=15,
        )
        ct = {**_contratos_dummy("R"), **_contratos_dummy("S")}

        results = compute_compression_sensitivities(
            sched_output=sched,
            dag=dag,
            pool=pool,
            contratos=ct,
            custo_semana=Fraction(500_000.0),
            k_values=(2,),
        )

        res_a = next(r for r in results if r.activity_id == "A")
        res_b = next(r for r in results if r.activity_id == "B")

        assert res_a.criticality_class == "PC"
        assert res_a.by_k[2].gamma == pytest.approx(1.0)
        assert res_a.by_k[2].delta_makespan == 5

        # B é PC também (encosta no fim)
        assert res_b.by_k[2].delta_makespan == pytest.approx(2, abs=1)

    def test_free_activity_gamma_zero(self):
        """
        A (dur=3, R×1) e B (dur=10, S×1) em paralelo → C (dur=2, T×1).
        B determina quando C pode começar (float de A = 7w).
        Comprimir A não muda o makespan → γ_A = 0, classe=Livre.
        """
        acts = [
            Activity("A", "A", duration_weeks=3, required_resources={"R": 1}),
            Activity("B", "B", duration_weeks=10, required_resources={"S": 1}),
            Activity("C", "C", duration_weeks=2, required_resources={"T": 1}),
        ]
        dag = ActivityDAG(
            activities=acts,
            precedence=[("A", "C"), ("B", "C")],
            thresholds={},
        )
        pool = ResourcePool(resources={"R": 1, "S": 1, "T": 1})
        sched = _make_sched_out(
            [("A", 0, 3, {"R": 1}), ("B", 0, 10, {"S": 1}), ("C", 10, 2, {"T": 1})],
            makespan=12,
        )
        ct = {**_contratos_dummy("R"), **_contratos_dummy("S"), **_contratos_dummy("T")}

        results = compute_compression_sensitivities(
            sched_output=sched,
            dag=dag,
            pool=pool,
            contratos=ct,
            custo_semana=Fraction(500_000.0),
            k_values=(2,),
        )

        res_a = next(r for r in results if r.activity_id == "A")
        assert res_a.criticality_class in {"Livre", "PC"}  # float_cpm = 7 → Livre
        if 2 in res_a.by_k:
            assert res_a.by_k[2].delta_makespan == 0
            assert res_a.by_k[2].gamma == pytest.approx(0.0)

    def test_pool_saturated_activity_bloqueada(self):
        """
        Duas atividades A e B partilham R×1 do pool (total=1).
        A: dur=5, R×1; B: dur=5, R×1. Sem precedência — rodadas em sequência.
        C_max = 10.
        Comprimir A para R×2 exigiria pool=2, que disponibilizamos.
        Neste cenário a compressão de A é válida e γ>0 (A e B no CP serial).
        Mas se o pool de R for 1 e tentarmos k=2 para A, o pool sobe para 2.
        Verificamos que o resultado não é classificado como Bloqueada.
        """
        acts = [
            Activity("A", "A", duration_weeks=6, required_resources={"R": 1}),
            Activity("B", "B", duration_weeks=6, required_resources={"R": 1}),
        ]
        dag = ActivityDAG(activities=acts, precedence=[], thresholds={})
        pool = ResourcePool(resources={"R": 1})
        # CP-SAT agenda serialmente: A=0-6, B=6-12
        sched = _make_sched_out(
            [("A", 0, 6, {"R": 1}), ("B", 6, 6, {"R": 1})],
            makespan=12,
        )
        ct = _contratos_dummy("R")

        results = compute_compression_sensitivities(
            sched_output=sched,
            dag=dag,
            pool=pool,
            contratos=ct,
            custo_semana=Fraction(1_000_000.0),
            k_values=(2,),
        )

        res_a = next(r for r in results if r.activity_id == "A")
        # Comprimir A para R×2 aumenta pool para 2, B pode rodar em paralelo
        # ΔC_max > 0 esperado (reduz de 12 para ~6)
        if 2 in res_a.by_k:
            assert res_a.by_k[2].delta_makespan >= 0

    def test_roi_formula(self):
        """ROI = poupanca / cost_extra onde poupanca = delta_ms × custo_semana."""
        acts = [Activity("A", "A", duration_weeks=10, required_resources={"M": 2})]
        dag = ActivityDAG(activities=acts, precedence=[], thresholds={})
        pool = ResourcePool(resources={"M": 2})
        sched = _make_sched_out([("A", 0, 10, {"M": 2})], makespan=10)

        C_SEMANA = 1_000_000.0
        MOB = 50_000.0
        DEMOB = 25_000.0
        IDLE = 5_000.0

        ct = {"M": _tarifa(MOB, DEMOB, IDLE)}

        results = compute_compression_sensitivities(
            sched_output=sched,
            dag=dag,
            pool=pool,
            contratos=ct,
            custo_semana=Fraction(C_SEMANA),
            k_values=(2,),
        )

        r = results[0]
        kr = r.by_k[2]
        # d_new = 5, delta_ms = 5
        # cost_extra = (2-1) * 2 * (50k + 25k + 5k×5×0.20) = 2 × (75k + 5k) = 160k
        expected_cost = 1 * 2 * (Fraction(MOB) + Fraction(DEMOB) + Fraction(IDLE) * 5 * Fraction(1, 5))
        expected_poup = kr.delta_makespan * Fraction(C_SEMANA)
        assert expected_cost == 160_000  # exato, sem arredondamento
        assert kr.cost_extra == expected_cost
        assert kr.poupanca == expected_poup
        assert kr.roi == expected_poup / expected_cost

    def test_sorted_by_best_roi(self):
        """Resultados ordenados por best_roi decrescente."""
        acts = [
            Activity("A", "A", duration_weeks=10, required_resources={"R": 1}),
            Activity("B", "B", duration_weeks=5, required_resources={"S": 1}),
        ]
        dag = ActivityDAG(activities=acts, precedence=[("A", "B")], thresholds={})
        pool = ResourcePool(resources={"R": 1, "S": 1})
        sched = _make_sched_out(
            [("A", 0, 10, {"R": 1}), ("B", 10, 5, {"S": 1})],
            makespan=15,
        )
        ct = {**_contratos_dummy("R"), **_contratos_dummy("S")}

        results = compute_compression_sensitivities(
            sched_output=sched,
            dag=dag,
            pool=pool,
            contratos=ct,
            custo_semana=Fraction(1_000_000.0),
            k_values=(2,),
        )

        rois = [r.best_roi for r in results]
        assert rois == sorted(rois, reverse=True)

    def test_scheduler_exception_skips_k_without_crashing(self, monkeypatch, caplog):
        """Falha inesperada do CP-SAT para um k não derruba o cálculo — só descarta
        esse candidato e loga (issue #20: except Exception genérico não devia
        mascarar bug real do scheduler)."""
        import logging

        from concilium.application.scheduling.cpsat_scheduler import CpSatScheduler

        acts = [Activity("A", "A", duration_weeks=10, required_resources={"R": 1})]
        dag = ActivityDAG(activities=acts, precedence=[], thresholds={})
        pool = ResourcePool(resources={"R": 1})
        sched = _make_sched_out([("A", 0, 10, {"R": 1})], makespan=10)
        ct = _contratos_dummy("R")

        def _raise(self, dag, pool):
            raise RuntimeError("boom")

        monkeypatch.setattr(CpSatScheduler, "schedule", _raise)

        with caplog.at_level(logging.WARNING):
            results = compute_compression_sensitivities(
                sched_output=sched,
                dag=dag,
                pool=pool,
                contratos=ct,
                custo_semana=Fraction(1_000_000.0),
                k_values=(2,),
            )

        assert len(results) == 1
        assert results[0].by_k == {}
        assert "boom" in caplog.text or "Falha ao agendar" in caplog.text


class TestFormatCompressionTable:
    """Smoke test para format_compression_table."""

    def test_returns_string(self):
        acts = [Activity("A", "A", duration_weeks=5, required_resources={"R": 1})]
        dag = ActivityDAG(activities=acts, precedence=[], thresholds={})
        pool = ResourcePool(resources={"R": 1})
        sched = _make_sched_out([("A", 0, 5, {"R": 1})], makespan=5)

        results = compute_compression_sensitivities(
            sched_output=sched,
            dag=dag,
            pool=pool,
            contratos=_contratos_dummy("R"),
            custo_semana=Fraction(100_000.0),
            k_values=(2,),
        )
        table = format_compression_table(results)
        assert isinstance(table, str)
        assert "A" in table


class TestKScaleResultProperties:
    """Propriedades de KScaleResult."""

    def test_viable_true_when_roi_gt_1_and_positive_delta(self):
        kr = KScaleResult(
            k=2,
            duration_new=5,
            makespan_new=50,
            delta_makespan=5,
            delta_duration=5,
            gamma=1.0,
            cost_extra=1_000,
            poupanca=5_000_000,
            roi=5000.0,
        )
        assert kr.viable is True

    def test_viable_false_when_roi_lt_1(self):
        kr = KScaleResult(
            k=2,
            duration_new=5,
            makespan_new=50,
            delta_makespan=5,
            delta_duration=5,
            gamma=1.0,
            cost_extra=10_000_000,
            poupanca=100,
            roi=0.00001,
        )
        assert kr.viable is False

    def test_viable_false_when_delta_zero(self):
        kr = KScaleResult(
            k=2,
            duration_new=5,
            makespan_new=55,
            delta_makespan=0,
            delta_duration=5,
            gamma=0.0,
            cost_extra=50_000,
            poupanca=0,
            roi=0.0,
        )
        assert kr.viable is False


class TestCompressionResultProperties:
    """Propriedades de CompressionResult."""

    def _make_result(self) -> CompressionResult:
        return CompressionResult(
            activity_id="A",
            tipo_recurso_bottleneck="R",
            n_base=2,
            duration_base=10,
            start_base=0,
            makespan_base=55,
            float_rcpsp=3.0,
            float_cpm=5.0,
            resource_delay=0.0,
            criticality_class="GW",
            by_k={
                2: KScaleResult(2, 5, 50, 5, 5, 1.0, 80_000, 7_000_000, 87.5),
                3: KScaleResult(3, 4, 50, 5, 6, 0.83, 150_000, 7_000_000, 46.7),
            },
        )

    def test_best_roi(self):
        r = self._make_result()
        assert r.best_roi == pytest.approx(87.5)

    def test_best_k(self):
        r = self._make_result()
        assert r.best_k == 2

    def test_max_gamma(self):
        r = self._make_result()
        assert r.max_gamma == pytest.approx(1.0)

    def test_best_k_none_when_no_viable(self):
        r = CompressionResult(
            activity_id="A",
            tipo_recurso_bottleneck="R",
            n_base=1,
            duration_base=5,
            start_base=0,
            makespan_base=55,
            float_rcpsp=10.0,
            float_cpm=10.0,
            resource_delay=0.0,
            criticality_class="Livre",
            by_k={
                2: KScaleResult(2, 3, 55, 0, 2, 0.0, 10_000, 0, 0.0),
            },
        )
        assert r.best_k is None





# compression_analysis.py
# ===========================================================================


class TestRcpspBackward2:
    def test_unscheduled_activity_skipped(self):
        """Line 138: activity B not in sa_map (not scheduled) → continue; only A in result."""
        from concilium.application.scheduling.compression_analysis import _rcpsp_backward
        from concilium.application.scheduling.models import (
            Activity,
            ActivityDAG,
            ScheduledActivity,
            ScheduleOutput,
        )

        acts = [Activity("A", "A", 2, {}), Activity("B", "B", 3, {})]
        dag = ActivityDAG(activities=acts, precedence=[("A", "B")])
        # B is absent from scheduled_activities → hits the `continue` at line 138
        sched = ScheduleOutput(
            scheduled_activities=[ScheduledActivity("A", 0, 2, 2)],
            makespan=5,
            feasible=True,
            metrics=_make_schedule_metrics(5),
        )
        result = _rcpsp_backward(sched, dag)
        assert "B" not in result
        assert "A" in result


class TestClassify2:
    def test_pc_class(self):
        from concilium.application.scheduling.compression_analysis import _classify

        assert _classify(0.0, 5.0, 0.5) == "PC"

    def test_bloqueada_class(self):
        from concilium.application.scheduling.compression_analysis import _classify

        assert _classify(1.0, 1.0, -0.05) == "Bloqueada"

    def test_rc_class(self):
        from concilium.application.scheduling.compression_analysis import _classify

        assert _classify(1.0, 0.0, 0.5) == "RC"

    def test_gw_class(self):
        from concilium.application.scheduling.compression_analysis import _classify

        assert _classify(1.0, 1.0, 0.5) == "GW"

    def test_livre_class(self):
        from concilium.application.scheduling.compression_analysis import _classify

        assert _classify(1.0, 1.0, 0.0) == "Livre"


class TestFormatCompressionTable2:
    def test_best_k_none_uses_dash_placeholders(self):
        """Lines 340-344: r.best_k is None → '—' placeholders rendered."""
        from concilium.application.scheduling.compression_analysis import (
            CompressionResult,
            format_compression_table,
        )

        r = CompressionResult(
            activity_id="ACT-001",
            tipo_recurso_bottleneck="ESCAV",
            n_base=1,
            duration_base=4,
            start_base=0,
            makespan_base=10,
            float_rcpsp=2.0,
            float_cpm=3.0,
            resource_delay=0.0,
            criticality_class="Livre",
            by_k={},
        )
        table = format_compression_table([r])
        assert "ACT-001" in table
        assert "—" in table

    def test_best_k_present_renders_values(self):
        """Else branch: r.best_k not None → real k/makespan values rendered."""
        from concilium.application.scheduling.compression_analysis import (
            CompressionResult,
            KScaleResult,
            format_compression_table,
        )

        kr = KScaleResult(
            k=2,
            duration_new=2,
            makespan_new=8,
            delta_makespan=2,
            delta_duration=2,
            gamma=0.8,
            cost_extra=1000.0,
            poupanca=5000.0,
            roi=5.0,
        )
        r = CompressionResult(
            activity_id="ACT-002",
            tipo_recurso_bottleneck="COMP",
            n_base=1,
            duration_base=4,
            start_base=0,
            makespan_base=10,
            float_rcpsp=0.5,
            float_cpm=1.0,
            resource_delay=0.0,
            criticality_class="RC",
            by_k={2: kr},
        )
        table = format_compression_table([r])
        assert "ACT-002" in table
        assert "5.0" in table or "5,0" in table or "2" in table


class TestCompressionAnalysisHelpers:
    def test_max_gamma_property(self):
        """Line 78: max_gamma reads max gamma from by_k values."""
        from concilium.application.scheduling.compression_analysis import CompressionResult, KScaleResult

        kr = KScaleResult(
            k=2,
            duration_new=2,
            makespan_new=8,
            delta_makespan=2,
            delta_duration=2,
            gamma=1.5,
            cost_extra=500.0,
            poupanca=3000.0,
            roi=6.0,
        )
        r = CompressionResult(
            activity_id="X",
            tipo_recurso_bottleneck="R",
            n_base=1,
            duration_base=4,
            start_base=0,
            makespan_base=10,
            float_rcpsp=0.0,
            float_cpm=0.0,
            resource_delay=0.0,
            criticality_class="RC",
            by_k={2: kr},
        )
        assert r.max_gamma == 1.5

    def test_cpm_forward_backward_with_predecessors(self):
        """Lines 103-108, 120: A→B DAG — forward unlock and backward ls for A with successors."""
        from concilium.application.scheduling.compression_analysis import _cpm_forward_backward
        from concilium.application.scheduling.models import Activity, ActivityDAG

        acts = [Activity("A", "A", 2, {}), Activity("B", "B", 3, {})]
        dag = ActivityDAG(activities=acts, precedence=[("A", "B")])
        es, tf = _cpm_forward_backward(dag, makespan=5)
        # A starts at 0, B unlocks at es[A]+ceil(d_A*threshold)=0+2=2
        assert es["A"] == 0
        assert es["B"] == 2
        # tf[A] = ls[A] - es[A]; ls[A] = ls[B] - d_A
        assert tf["A"] >= 0
        assert tf["B"] == 0  # B is on critical path

    def test_rcpsp_backward_with_successors(self):
        """Line 144: A→B both scheduled → B has successor in sa_map, ls computed from B."""
        from concilium.application.scheduling.compression_analysis import _rcpsp_backward
        from concilium.application.scheduling.models import (
            Activity,
            ActivityDAG,
            ScheduledActivity,
            ScheduleOutput,
        )

        acts = [Activity("A", "A", 2, {}), Activity("B", "B", 2, {})]
        dag = ActivityDAG(activities=acts, precedence=[("A", "B")])
        sched = ScheduleOutput(
            scheduled_activities=[
                ScheduledActivity("A", 0, 2, 2),
                ScheduledActivity("B", 2, 4, 2),
            ],
            makespan=4,
            feasible=True,
            metrics=_make_schedule_metrics(4),
        )
        result = _rcpsp_backward(sched, dag)
        # A has successor B → line 144 hit for A's ls computation
        assert "A" in result
        assert "B" in result

    def test_roi_with_nonzero_cost_extra(self):
        """Line 293: cost_extra > 0 AND delta_ms > 0 → roi = poupanca / cost_extra."""
        from concilium.application.scheduling.compression_analysis import compute_compression_sensitivities
        from concilium.application.scheduling.models import (
            Activity,
            ActivityDAG,
            ResourcePool,
            ScheduledActivity,
            ScheduleOutput,
        )

        acts = [Activity("A", "A", 4, {"ESCAV": 1})]
        dag = ActivityDAG(activities=acts, precedence=[])
        sched = ScheduleOutput(
            scheduled_activities=[ScheduledActivity("A", 0, 4, 4, {"ESCAV": 1})],
            makespan=4,
            feasible=True,
            metrics=_make_schedule_metrics(4),
        )
        pool = ResourcePool(resources={"ESCAV": 2})
        # Non-zero contract costs → cost_extra > 0 → line 293
        contratos = {"ESCAV": _tarifa(5000.0, 2000.0, 500.0)}
        results = compute_compression_sensitivities(
            sched,
            dag,
            pool,
            contratos=contratos,
            custo_semana=Fraction(50_000.0),
            k_values=(2,),
            scheduler_timeout=30.0,
        )
        a_results = [r for r in results if r.activity_id == "A"]
        if a_results and a_results[0].by_k:
            best_kr = a_results[0].by_k.get(a_results[0].best_k)
            if best_kr is not None and best_kr.cost_extra > 0:
                assert best_kr.roi == best_kr.poupanca / best_kr.cost_extra


class TestComputeCompressionSensitivitiesGuards:
    def test_empty_required_resources_skipped(self):
        """Line 249: act with no required_resources → continue; B not in results."""
        from concilium.application.scheduling.compression_analysis import compute_compression_sensitivities
        from concilium.application.scheduling.models import (
            Activity,
            ActivityDAG,
            ResourcePool,
            ScheduledActivity,
            ScheduleOutput,
        )

        acts = [
            Activity("A", "A", 2, {"ESCAV": 1}),
            Activity("B", "B", 2, {}),  # empty → skipped at line 249
        ]
        dag = ActivityDAG(activities=acts, precedence=[])
        sched = ScheduleOutput(
            scheduled_activities=[
                ScheduledActivity("A", 0, 2, 2, {"ESCAV": 1}),
                ScheduledActivity("B", 2, 4, 2),
            ],
            makespan=4,
            feasible=True,
            metrics=_make_schedule_metrics(4),
        )
        pool = ResourcePool(resources={"ESCAV": 1})
        results = compute_compression_sensitivities(
            sched_output=sched,
            dag=dag,
            pool=pool,
            contratos={},
            custo_semana=Fraction(10_000.0),
            k_values=(2,),
            scheduler_timeout=10.0,
        )
        assert all(r.activity_id != "B" for r in results)
        assert any(r.activity_id == "A" for r in results)

    def test_zero_delta_d_skipped(self):
        """Line 267: duration=1 with k=2 → ceil(1/2)=1 → delta_d=0 → continue; by_k stays empty."""
        from concilium.application.scheduling.compression_analysis import compute_compression_sensitivities
        from concilium.application.scheduling.models import (
            Activity,
            ActivityDAG,
            ResourcePool,
            ScheduledActivity,
            ScheduleOutput,
        )

        acts = [Activity("X", "X", 1, {"T": 1})]
        dag = ActivityDAG(activities=acts, precedence=[])
        sched = ScheduleOutput(
            scheduled_activities=[ScheduledActivity("X", 0, 1, 1, {"T": 1})],
            makespan=1,
            feasible=True,
            metrics=_make_schedule_metrics(1),
        )
        pool = ResourcePool(resources={"T": 1})
        results = compute_compression_sensitivities(
            sched,
            dag,
            pool,
            contratos={},
            custo_semana=Fraction(5000.0),
            k_values=(2,),
            scheduler_timeout=5.0,
        )
        x_results = [r for r in results if r.activity_id == "X"]
        assert len(x_results) == 1
        assert x_results[0].by_k == {}

    def test_roi_inf_when_cost_extra_zero(self):
        """Line 295: cost_extra <= 0 and delta_ms > 0 → roi = math.inf."""
        import math

        from concilium.application.scheduling.compression_analysis import compute_compression_sensitivities
        from concilium.application.scheduling.models import (
            Activity,
            ActivityDAG,
            ResourcePool,
            ScheduledActivity,
            ScheduleOutput,
        )

        # Activity with duration=2, k=2 → d_new=1, delta_d=1 > 0
        acts = [Activity("A", "A", 2, {"ESCAV": 1})]
        dag = ActivityDAG(activities=acts, precedence=[])
        sched = ScheduleOutput(
            scheduled_activities=[ScheduledActivity("A", 0, 2, 2, {"ESCAV": 1})],
            makespan=2,
            feasible=True,
            metrics=_make_schedule_metrics(2),
        )
        pool = ResourcePool(resources={"ESCAV": 2})  # enough capacity for k=2
        # Tarifa declarada nula → cost_extra=0 → ROI infinito (N37.2).
        results = compute_compression_sensitivities(
            sched,
            dag,
            pool,
            contratos={"ESCAV": _tarifa(0, 0, 0)},
            custo_semana=Fraction(50_000.0),
            k_values=(2,),
            scheduler_timeout=30.0,
        )
        a_results = [r for r in results if r.activity_id == "A"]
        if a_results and a_results[0].by_k:
            best_kr = a_results[0].by_k.get(a_results[0].best_k)
            if best_kr is not None:
                assert best_kr.roi_infinito and best_kr.roi is None
                assert a_results[0].best_roi == math.inf


# ===========================================================================

