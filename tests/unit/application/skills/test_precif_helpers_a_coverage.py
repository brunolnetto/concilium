"""Skill 06 `_precificacao` helpers: the physical planning record (P23 N53, #234)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

# ---------------------------------------------------------------------------
# Module loader
# ---------------------------------------------------------------------------


def _load_precif():
    p = (
        Path("src/concilium/application/skills/manifests/06-resultado-financeiro/_precificacao/_skill_helpers")
        / "__init__.py"
    )
    spec = importlib.util.spec_from_file_location("_precif_helpers_a", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_precif_helpers_a"] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load_precif()
PREC = MOD


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# _create_synthetic_cpu  (lines 45-57, missing 76-77)
# ---------------------------------------------------------------------------


class TestCreateSyntheticCpu:
    def test_returns_dict_with_required_keys(self):
        validacoes = []
        result = MOD._create_synthetic_cpu("CPU-TEST-001", validacoes)
        assert result is not None
        assert result["codigo"] == "CPU-TEST-001"
        assert "producao_id_ref" in result
        assert result["producao_id_ref"] is not None

    def test_preserves_cpu_id_in_descricao(self):
        validacoes = []
        result = MOD._create_synthetic_cpu("CPU-MY-ID", validacoes)
        assert "CPU-MY-ID" in result["descricao"]


# ---------------------------------------------------------------------------
# _build_lookups: CPUs and productions only (P23 N53)
# ---------------------------------------------------------------------------


class TestBuildLookups:
    def test_empty_catalogo(self):
        assert MOD._build_lookups({"cpus": [], "insumos": [], "produtividades": []}) == ({}, {})

    def test_cpus_keyed_by_codigo(self):
        cpus, _ = MOD._build_lookups({"cpus": [{"codigo": "CPU-01", "descricao": "test"}]})
        assert cpus["CPU-01"]["descricao"] == "test"

    def test_produtividades_keyed_by_id(self):
        _, prods = MOD._build_lookups({"produtividades": [{"id": "PROD-01", "producao_horaria": 5.0}]})
        assert prods["PROD-01"]["producao_horaria"] == 5.0

    def test_producoes_alias_works(self):
        _, prods = MOD._build_lookups({"producoes": [{"id": "PROD-02", "producao_horaria": 8.0}]})
        assert "PROD-02" in prods

    def test_legacy_valor_horario_is_normalized(self):
        _, prods = MOD._build_lookups({"produtividades": [{"id": "PROD-03", "valor_horario": 12.0}]})
        assert prods["PROD-03"]["producao_horaria"] == 12.0

    def test_entry_without_id_skipped(self):
        assert MOD._build_lookups({"produtividades": [{"producao_horaria": 5.0}]}) == ({}, {})


# ---------------------------------------------------------------------------
# entrada física, ρ_i e override de preço ignorado (P23 N53)
# ---------------------------------------------------------------------------


class TestBuildPlanejamentoEntry:
    def test_entry_is_physical(self):
        item = SimpleNamespace(item_id="I1", cpu_id="CPU-1", quantitativo=10.0)
        entry = MOD._build_planejamento_entry(item, 4.0, 0.9)
        assert entry.model_dump() == {
            "item_id": "I1", "cpu_id": "CPU-1", "quantitativo": 10.0,
            "produtividade_catalogo": 4.0, "beta_praticabilidade": 0.9,
        }


class TestResolveProdutividadeCatalogo:
    def test_positive_rate_is_rho(self):
        validacoes: list = []
        prods = {"P": {"producao_horaria": 3.5}}
        rho = MOD._resolve_produtividade_catalogo({"producao_id_ref": "P"}, prods, validacoes)
        assert rho == 3.5 and validacoes == []

    def test_zero_rate_warns_and_is_zero(self):
        validacoes: list = []
        rho = MOD._resolve_produtividade_catalogo({"codigo": "C", "producao_id_ref": "P"}, {"P": {}}, validacoes)
        assert rho == 0.0
        assert [(v.codigo, v.status) for v in validacoes] == [("VAL-PLAN-PROD-HORARIO", "AVISO")]


class TestAvisarOverrideDePrecoIgnorado:
    @pytest.mark.parametrize(
        "override", [{"preco_unitario": {"material": 1.0}}, {"preco_unitario_com_bdi": {"total": 2.0}}]
    )
    def test_price_override_warns(self, override):
        validacoes: list = []
        MOD._avisar_override_de_preco_ignorado("I1", override, validacoes)
        assert [(v.codigo, v.status) for v in validacoes] == [("VAL-PLAN-OVR-IGNORADO", "AVISO")]

    @pytest.mark.parametrize("override", [None, {}, {"outra_chave": 1}, "texto"])
    def test_no_price_override_is_silent(self, override):
        validacoes: list = []
        MOD._avisar_override_de_preco_ignorado("I1", override, validacoes)
        assert validacoes == []


# ---------------------------------------------------------------------------
# _process_eap_item: presença decidida por CPU e produção, nunca por preço
# ---------------------------------------------------------------------------


class TestProcessEapItem:
    def _call(self, item, cpu_lookup, prod_lookup, overrides=None):
        plan_out: list = []
        erros_eap: list = []
        validacoes: list = []
        MOD._process_eap_item(item, cpu_lookup, prod_lookup, overrides or {}, plan_out, erros_eap, validacoes)
        return plan_out, erros_eap, validacoes

    def test_synthetic_cpu_creation_fails_records_erro(self):
        item = SimpleNamespace(cpu_id="CPU-999", item_id="I1", quantitativo=1.0)
        with patch.object(MOD._cpu_fallback, "_create_synthetic_cpu", return_value=None):
            plan_out, erros_eap, _ = self._call(item, {}, {})
        assert erros_eap == ["CPU-999"] and plan_out == []

    def test_unknown_production_ref_is_an_error_and_no_entry(self):
        item = SimpleNamespace(cpu_id="CPU-1", item_id="I1", quantitativo=1.0)
        plan_out, _, validacoes = self._call(item, {"CPU-1": {"codigo": "CPU-1", "producao_id_ref": "X"}}, {})
        assert plan_out == []
        assert [v.codigo for v in validacoes] == ["VAL-PLAN-PROD-REF-02"]

    def test_item_without_any_price_enters_with_its_rate(self):
        # Before N53 an item whose price could not be resolved was dropped from the plan.
        item = SimpleNamespace(cpu_id="CPU-1", item_id="I1", quantitativo=7.0)
        cpu = {"codigo": "CPU-1", "producao_id_ref": "P1"}
        plan_out, _, validacoes = self._call(item, {"CPU-1": cpu}, {"P1": {"id": "P1", "producao_horaria": 2.0}})
        assert [p.model_dump() for p in plan_out] == [{
            "item_id": "I1", "cpu_id": "CPU-1", "quantitativo": 7.0,
            "produtividade_catalogo": 2.0, "beta_praticabilidade": 1.0,
        }]
        assert validacoes == []

    def test_zero_rate_enters_with_neutral_beta(self):
        item = SimpleNamespace(cpu_id="CPU-1", item_id="I1", quantitativo=1.0)
        cpu = {"codigo": "CPU-1", "producao_id_ref": "P1"}
        sched = {"I1": SimpleNamespace(distribuicao_semanal={1: SimpleNamespace(num_equipes=1, eta_p=0.5)})}
        plan_out: list = []
        validacoes: list = []
        MOD._process_eap_item(item, {"CPU-1": cpu}, {"P1": {"id": "P1"}}, {}, plan_out, [], validacoes, sched)
        assert plan_out[0].produtividade_catalogo == 0.0 and plan_out[0].beta_praticabilidade == 1.0

    def test_price_override_is_ignored_with_warning(self):
        item = SimpleNamespace(cpu_id="CPU-1", item_id="I1", quantitativo=1.0)
        cpu = {"codigo": "CPU-1", "producao_id_ref": "P1"}
        plan_out, _, validacoes = self._call(
            item, {"CPU-1": cpu}, {"P1": {"id": "P1", "producao_horaria": 1.0}},
            {"I1": {"preco_unitario": {"material": 99.0}}},
        )
        assert len(plan_out) == 1 and "preco_unitario" not in plan_out[0].model_dump()
        assert [v.codigo for v in validacoes] == ["VAL-PLAN-OVR-IGNORADO"]
