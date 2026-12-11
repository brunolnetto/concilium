"""Coverage tests for skill 05 — Equipes e Alocação (lines 95-444).

Import strategy: use `from concilium.application.skills import run_equipes_e_alocacao`
so that coverage.py can track the real module (_concilium_skillpkg_05_equipes_e_alocacao.skill).
All patches must reference _MOD_NAME so they target the correct namespace.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from concilium.application.skills import run_equipes_e_alocacao

_MOD_NAME = "_concilium_skillpkg_05_equipes_e_alocacao.skill"
_MOD_POOL = "_concilium_skillpkg_05_equipes_e_alocacao._skill_helpers.pool"
_MOD_INSTANCIAS = "_concilium_skillpkg_05_equipes_e_alocacao._skill_helpers.instancias"

from concilium.application.skills.base import SkillResult  # noqa: E402
from concilium.domain.models.canonical import RecursoContrato  # noqa: E402


def _eq(item_id, custo_total=1000.0):
    e = MagicMock()
    e.item_id = item_id
    e.custo_total = custo_total
    e.custo_total_autonomo = None
    e.contrato_tipo_id = None
    return e


def _canonical(planejamento=None, cronograma=None, recurso_pool=None, indiretos=None):
    c = MagicMock()
    c.planejamento = planejamento
    c.eap = []
    r = MagicMock()
    r.horas_dia = 8
    r.dias_semana = 6
    c.projeto.regime_trabalho = r
    c.projeto.data_base_orcamento = "2026-01"
    c.cronograma = cronograma
    c.indiretos = indiretos or []
    c.indiretos_semanal = []
    c.resultado = None
    c.recurso_pool = recurso_pool or []
    c.model_copy.return_value = c
    return c


def _contrato(tipo_id, items, custo=5000.0, n_cadeias=0):
    c = MagicMock(spec=RecursoContrato)
    c.tipo_id = tipo_id
    c.items_cobertos = set(items)
    c.custo_total_contrato = custo
    c.n_cadeias = n_cadeias
    # ADR-071: quantidade_contratada é o campo real em RecursoContrato (pool_size do
    # contrato); quantidade_total pertence a RecursoPool, não a RecursoContrato.
    c.quantidade_contratada = 1
    return c


def _run_simple(equipes, inputs=None, planejamento=None):
    can = _canonical(planejamento=planejamento)
    with (
        patch(f"{_MOD_NAME}._build_dimensionamento", return_value=equipes),
        patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
        patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
        patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value=None),
    ):
        return run_equipes_e_alocacao(can, inputs or {}, {"cpus": [], "insumos": []})


class TestNoContracts:
    def test_minimal_returns_skill_result(self):
        r = _run_simple([])
        assert isinstance(r, SkillResult)
        assert any(v.codigo == "VAL-EQP-ALOC" for v in r.validacoes)

class TestPlanejamentoReconciliation:
    def _plan_direct(self, item_id, custo):
        p = MagicMock()
        p.item_id = item_id
        p.custo_sem_bdi = float(custo)
        return p

    def _plan_dict_subtotal(self, item_id, custo):
        p = MagicMock()
        p.item_id = item_id
        p.custo_sem_bdi = None
        p.subtotal = {"sem_bdi": {"total": custo}}
        return p

    def test_direct_custo_sem_bdi_attr(self):
        eq = _eq("E1", custo_total=100.0)
        r = _run_simple([eq], planejamento=[self._plan_direct("E1", 9999.0)])
        assert any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)
        assert eq.custo_total == 9999.0

    def test_dict_subtotal_path(self):
        eq = _eq("E1", custo_total=100.0)
        r = _run_simple([eq], planejamento=[self._plan_dict_subtotal("E1", 5000.0)])
        assert any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)

    def test_object_subtotal_path(self):
        eq = _eq("E1", custo_total=100.0)
        plan = MagicMock()
        plan.item_id = "E1"
        plan.custo_sem_bdi = None
        sem_bdi = MagicMock()
        sem_bdi.total = 3000.0
        plan.subtotal = MagicMock(spec=object)
        plan.subtotal.sem_bdi = sem_bdi
        r = _run_simple([eq], planejamento=[plan])
        assert isinstance(r, SkillResult)

    def test_no_mismatch_no_aviso(self):
        eq = _eq("E1", custo_total=500.0)
        plan = self._plan_direct("E1", 500.0)
        r = _run_simple([eq], planejamento=[plan])
        assert not any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)


class TestBenchmarkMode:
    def test_planejamento_ref_dict_populated(self):
        eq = _eq("E1", custo_total=100.0)
        can = _canonical()
        inputs = {
            "benchmark_mode": True,
            "planejamento_ref": [{"item_id": "E1", "subtotal": {"sem_bdi": {"total": 4000.0}}}],
        }
        with (
            patch(f"{_MOD_NAME}._build_dimensionamento", return_value=[eq]),
            patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
            patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
            patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value=None),
        ):
            r = run_equipes_e_alocacao(can, inputs, {"cpus": [], "insumos": []})
        assert any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)

    def test_planejamento_ref_non_dict_skipped(self):
        eq = _eq("E1", custo_total=100.0)
        can = _canonical()
        inputs = {"benchmark_mode": True, "planejamento_ref": ["bad", None]}
        with (
            patch(f"{_MOD_NAME}._build_dimensionamento", return_value=[eq]),
            patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
            patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
            patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value=None),
        ):
            r = run_equipes_e_alocacao(can, inputs, {"cpus": [], "insumos": []})
        assert not any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)

    def test_planejamento_ref_dict_missing_valid_subtotal_skipped(self):
        """Line 113 false branch: dict item present but subtotal isn't numeric — skipped."""
        eq = _eq("E1", custo_total=100.0)
        can = _canonical()
        inputs = {
            "benchmark_mode": True,
            "planejamento_ref": [{"item_id": "E1", "subtotal": {}}],
        }
        with (
            patch(f"{_MOD_NAME}._build_dimensionamento", return_value=[eq]),
            patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
            patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
            patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value=None),
        ):
            r = run_equipes_e_alocacao(can, inputs, {"cpus": [], "insumos": []})
        assert not any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)

    def test_plan_subtotal_dict_sem_bdi_missing_total_key(self):
        """Line 128 false branch: subtotal dict has sem_bdi dict but no numeric 'total'."""
        eq = _eq("E1", custo_total=100.0)
        plan = MagicMock()
        plan.item_id = "E1"
        plan.custo_sem_bdi = None
        plan.subtotal = {"sem_bdi": {"total": "not-a-number"}}
        r = _run_simple([eq], planejamento=[plan])
        assert isinstance(r, SkillResult)
        assert not any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)

    def test_plan_subtotal_dict_sem_bdi_not_a_dict(self):
        """Line 126 false branch: subtotal['sem_bdi'] resolves to a non-dict value."""
        eq = _eq("E1", custo_total=100.0)
        plan = MagicMock()
        plan.item_id = "E1"
        plan.custo_sem_bdi = None
        plan.subtotal = {"sem_bdi": "not-a-dict"}
        r = _run_simple([eq], planejamento=[plan])
        assert isinstance(r, SkillResult)
        assert not any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)

    def test_plan_subtotal_object_sem_bdi_none(self):
        """Line 132 false branch: non-dict subtotal object whose sem_bdi attr is None."""
        eq = _eq("E1", custo_total=100.0)
        plan = MagicMock()
        plan.item_id = "E1"
        plan.custo_sem_bdi = None
        plan.subtotal = MagicMock(spec=object)
        plan.subtotal.sem_bdi = None
        r = _run_simple([eq], planejamento=[plan])
        assert isinstance(r, SkillResult)
        assert not any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)

    def test_plan_subtotal_object_sem_bdi_total_not_numeric(self):
        """Line 134 false branch: sem_bdi.total present but not int/float."""
        eq = _eq("E1", custo_total=100.0)
        plan = MagicMock()
        plan.item_id = "E1"
        plan.custo_sem_bdi = None
        sem_bdi = MagicMock(spec=object)
        sem_bdi.total = "not-a-number"
        plan.subtotal = MagicMock(spec=object)
        plan.subtotal.sem_bdi = sem_bdi
        r = _run_simple([eq], planejamento=[plan])
        assert isinstance(r, SkillResult)
        assert not any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)


class TestPoolContractPath:
    def test_rcpsp_in_inputs_triggers_contrato_ok(self):
        eq = _eq("E1")
        can = _canonical()
        rcpsp = {"activities": [{"item_id": "E1", "duration_weeks": 2}], "resource_pool": {}}
        ct = _contrato("R1", ["E1"])
        with (
            patch(f"{_MOD_NAME}._build_dimensionamento", return_value=[eq]),
            patch(f"{_MOD_POOL}._build_contratos_recurso", return_value=([ct], {"E1": (1500.0, "R1", 1.0)}, [])),
            patch(f"{_MOD_INSTANCIAS}._build_instancias_recurso", return_value=([], [], [])),
            patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
            patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
            patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value=None),
        ):
            r = run_equipes_e_alocacao(can, {"rcpsp_spec": rcpsp}, {"cpus": [], "insumos": []})
        assert any(v.codigo == "VAL-POOL-CONTRATO-OK" for v in r.validacoes)
        assert eq.custo_total == 1500.0

    def test_derived_rcpsp_adds_spec_derivado(self):
        """Lines 323-324, 329: VAL-POOL-SPEC-DERIVADO when _rcpsp_derivado=True AND contratos non-empty."""
        eq = _eq("E1")
        can = _canonical()
        ct = _contrato("R1", ["E1"])
        derived = {"activities": [], "resource_pool": {}}
        with (
            patch(f"{_MOD_NAME}._build_dimensionamento", return_value=[eq]),
            patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value=derived),
            patch(f"{_MOD_POOL}._build_contratos_recurso", return_value=([ct], {}, [])),
            patch(f"{_MOD_INSTANCIAS}._build_instancias_recurso", return_value=([], [], [])),
            patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
            patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
        ):
            r = run_equipes_e_alocacao(can, {}, {"cpus": [], "insumos": []})
        assert any(v.codigo == "VAL-POOL-SPEC-DERIVADO" for v in r.validacoes)

    def test_cadeias_perpetuacao_adds_validation(self):
        """Lines 341-342: VAL-PERPETUACAO-OK when cadeias_perpetuacao non-empty."""
        eq = _eq("E1")
        can = _canonical()
        ct = _contrato("R1", ["E1"], n_cadeias=2)
        cadeia = MagicMock()
        with (
            patch(f"{_MOD_NAME}._build_dimensionamento", return_value=[eq]),
            patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value={"activities": [], "resource_pool": {}}),
            patch(f"{_MOD_POOL}._build_contratos_recurso", return_value=([ct], {}, [cadeia])),
            patch(f"{_MOD_INSTANCIAS}._build_instancias_recurso", return_value=([], [], [])),
            patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
            patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
        ):
            r = run_equipes_e_alocacao(can, {}, {"cpus": [], "insumos": []})
        assert any(v.codigo == "VAL-PERPETUACAO-OK" for v in r.validacoes)

    def test_benchmark_mode_caps_custo(self):
        """Lines 200-201 (non-instancia path): benchmark_mode=True caps eq.custo_total to min."""
        eq = _eq("E1", custo_total=300.0)
        can = _canonical()
        ct = _contrato("R1", ["E1"])
        with (
            patch(f"{_MOD_NAME}._build_dimensionamento", return_value=[eq]),
            patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value={"activities": [], "resource_pool": {}}),
            patch(f"{_MOD_POOL}._build_contratos_recurso", return_value=([ct], {"E1": (9999.0, "R1", 1.0)}, [])),
            patch(f"{_MOD_INSTANCIAS}._build_instancias_recurso", return_value=([], [], [])),
            patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
            patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
        ):
            run_equipes_e_alocacao(can, {"benchmark_mode": True}, {"cpus": [], "insumos": []})
        assert eq.custo_total == 300.0

    def test_atribuicao_update_sets_fields(self):
        """The loop that sets eq.custo_total and contrato_tipo_id from the pool assignment."""
        eq = _eq("E1", custo_total=500.0)
        can = _canonical()
        ct = _contrato("R1", ["E1"])
        with (
            patch(f"{_MOD_NAME}._build_dimensionamento", return_value=[eq]),
            patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value={"activities": [], "resource_pool": {}}),
            patch(f"{_MOD_POOL}._build_contratos_recurso", return_value=([ct], {"E1": (2000.0, "R1", 0.5)}, [])),
            patch(f"{_MOD_INSTANCIAS}._build_instancias_recurso", return_value=([], [], [])),
            patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
            patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
        ):
            run_equipes_e_alocacao(can, {}, {"cpus": [], "insumos": []})
        assert eq.custo_total == 2000.0
        assert eq.contrato_tipo_id == "R1"

    def test_instancias_generates_recurso_ok(self):
        """Lines 391-395: VAL-INSTANCIA-RECURSO-OK when resumo_utilizacao_contratos non-empty."""
        eq = _eq("E1")
        can = _canonical()
        ct = _contrato("R1", ["E1"])
        resumo = MagicMock()
        resumo.status_utilizacao = "OK"
        resumo.taxa_utilizacao_pct = 80.0
        with (
            patch(f"{_MOD_NAME}._build_dimensionamento", return_value=[eq]),
            patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value={"activities": [], "resource_pool": {}}),
            patch(f"{_MOD_POOL}._build_contratos_recurso", return_value=([ct], {}, [])),
            patch(f"{_MOD_INSTANCIAS}._build_instancias_recurso", return_value=([MagicMock()], [], [resumo])),
            patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
            patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
        ):
            r = run_equipes_e_alocacao(can, {}, {"cpus": [], "insumos": []})
        assert any(v.codigo == "VAL-INSTANCIA-RECURSO-OK" for v in r.validacoes)

    def test_instance_lifecycle_does_not_rewrite_team_cost(self):
        """#234: with instances, eq.custo_total is the pool assignment; no instance rewrite or cap."""
        eq = _eq("E1", custo_total=800.0)
        plan = MagicMock()
        plan.item_id = "E1"
        plan.custo_sem_bdi = 500.0
        can = _canonical(planejamento=[plan])
        ct = _contrato("R1", ["E1"])
        with (
            patch(f"{_MOD_NAME}._build_dimensionamento", return_value=[eq]),
            patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value={"activities": [], "resource_pool": {}}),
            patch(f"{_MOD_POOL}._build_contratos_recurso", return_value=([ct], {"E1": (2000.0, "R1", 0.5)}, [])),
            patch(f"{_MOD_INSTANCIAS}._build_instancias_recurso", return_value=([MagicMock()], [], [])),
            patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
            patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
        ):
            run_equipes_e_alocacao(can, {}, {"cpus": [], "insumos": []})
        assert eq.custo_total == 2000.0

    def test_contratos_recurso_empty_skips_pool_validation_block(self):
        """Line 216 false branch: rcpsp_spec present but _build_contratos_recurso
        returns an empty list — the whole VAL-POOL-* validation block is skipped."""
        eq = _eq("E1")
        can = _canonical()
        with (
            patch(f"{_MOD_NAME}._build_dimensionamento", return_value=[eq]),
            patch(f"{_MOD_POOL}._derive_rcpsp_from_canonical", return_value={"activities": [], "resource_pool": {}}),
            patch(f"{_MOD_POOL}._build_contratos_recurso", return_value=([], {}, [])),
            patch(f"{_MOD_NAME}._build_requisitos_e_tipos", return_value=([], {})),
            patch(f"{_MOD_NAME}._build_alocacoes_pool", return_value=([], {})),
        ):
            r = run_equipes_e_alocacao(can, {}, {"cpus": [], "insumos": []})
        assert not any(v.codigo == "VAL-POOL-CONTRATO-OK" for v in r.validacoes)


class TestPlanCustoSemBdiHelperPaths:
    """Lines 126-128: exception path and fallback return 0.0 in _plan_custo_sem_bdi_total."""

    def test_plan_raises_exception_returns_zero(self):
        """Lines 126-127: except Exception block — plan.custo_sem_bdi raises."""
        eq = _eq("E1", custo_total=100.0)
        bad_plan = MagicMock()
        type(bad_plan).custo_sem_bdi = property(lambda self: (_ for _ in ()).throw(RuntimeError("boom")))
        bad_plan.item_id = "E1"
        r = _run_simple([eq], planejamento=[bad_plan])
        assert isinstance(r, SkillResult)
        assert not any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)

    def test_plan_subtotal_none_returns_zero(self):
        """Line 128: final return 0.0 when both custo_sem_bdi and subtotal are None/0."""
        eq = _eq("E1", custo_total=100.0)
        plan = MagicMock()
        plan.item_id = "E1"
        plan.custo_sem_bdi = None
        plan.subtotal = None
        r = _run_simple([eq], planejamento=[plan])
        assert isinstance(r, SkillResult)
        assert not any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in r.validacoes)
