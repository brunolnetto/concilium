"""Tests for application/orchestrators/plano_approval_gate.py (issue #121)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from fractions import Fraction as F

from concilium.application.orchestrators.plano_approval_gate import (
    PlanoApprovalGateError,
    assert_pode_aprovar_plano,
)
from tests.support.exact_financial import canonical, evaluated_resultado

_GATES_PASS = object()


def _plano_store(invocations: list[dict], canonical_model: object = _GATES_PASS) -> SimpleNamespace:
    """Plan store whose canonical defaults to an exact view AVALIADO with P21 gates PASS."""
    model = canonical(evaluated_resultado()) if canonical_model is _GATES_PASS else canonical_model
    return SimpleNamespace(read_invocations=lambda: invocations, load_canonical=lambda: model)


class TestAssertPodeAprovarPlano:
    def test_sem_invocacoes_aprova(self):
        assert_pode_aprovar_plano(_plano_store([]))

    def test_sem_flags_bloqueantes_aprova(self):
        store = _plano_store(
            [
                {"skill": "06-resultado-financeiro", "validacoes": [{"codigo": "VAL-COB-OK", "status": "OK"}]},
            ]
        )
        assert_pode_aprovar_plano(store)

    def test_erro_bloqueia_sempre_mesmo_com_justificativa(self):
        store = _plano_store(
            [
                {"skill": "04-cronograma", "validacoes": [{"codigo": "ERR-XPTO", "status": "ERRO"}]},
            ]
        )
        with pytest.raises(PlanoApprovalGateError, match="ERRO"):
            assert_pode_aprovar_plano(store, justificativa_override="aceito o risco")

    @pytest.mark.parametrize(
        "codigo",
        [
            "VAL-PROD-04",
            "VAL-PROD-VS-PU",
            "VAL-GAP-CATALOGO-OPERACIONAL",
            "VAL-STALE-UPSTREAM",
            "VAL-PROD-PU-FALLBACK-DESYNC",
        ],
    )
    def test_aviso_bloqueante_sem_justificativa_bloqueia(self, codigo):
        store = _plano_store(
            [
                {"skill": "06-resultado-financeiro", "validacoes": [{"codigo": codigo, "status": "AVISO"}]},
            ]
        )
        with pytest.raises(PlanoApprovalGateError, match=codigo):
            assert_pode_aprovar_plano(store)

    def test_aviso_bloqueante_com_justificativa_aprova(self):
        store = _plano_store(
            [
                {"skill": "06-resultado-financeiro", "validacoes": [{"codigo": "VAL-PROD-04", "status": "AVISO"}]},
            ]
        )
        assert_pode_aprovar_plano(store, justificativa_override="loss-leader deliberado, aprovado pela diretoria")

    def test_justificativa_so_espacos_nao_conta(self):
        store = _plano_store(
            [
                {"skill": "06-resultado-financeiro", "validacoes": [{"codigo": "VAL-PROD-04", "status": "AVISO"}]},
            ]
        )
        with pytest.raises(PlanoApprovalGateError):
            assert_pode_aprovar_plano(store, justificativa_override="   ")

    def test_aviso_nao_bloqueante_nao_bloqueia(self):
        store = _plano_store(
            [
                {
                    "skill": "06-resultado-financeiro",
                    "validacoes": [{"codigo": "VAL-PLAN-OVR-ITEM", "status": "INFO"}],
                },
            ]
        )
        assert_pode_aprovar_plano(store)

    def test_usa_so_ultima_entrada_por_skill(self):
        """Skill rodou duas vezes: a primeira tinha VAL-PROD-04, a segunda (mais
        recente) já não tem mais — não deve bloquear."""
        store = _plano_store(
            [
                {"skill": "06-resultado-financeiro", "validacoes": [{"codigo": "VAL-PROD-04", "status": "AVISO"}]},
                {"skill": "06-resultado-financeiro", "validacoes": [{"codigo": "VAL-COB-OK", "status": "OK"}]},
            ]
        )
        assert_pode_aprovar_plano(store)


class TestExactFinancialView:
    """#221 (owner decision 2026-12-10): approval needs the exact view AVALIADO with P21 gates PASS."""

    def test_val_cob_neg_is_no_longer_blocking(self):
        store = _plano_store(
            [{"skill": "06-resultado-financeiro", "validacoes": [{"codigo": "VAL-COB-NEG", "status": "AVISO"}]}]
        )
        assert_pode_aprovar_plano(store)

    def test_failed_p21_gates_block_and_name_both_gates(self):
        failing = canonical(evaluated_resultado(regulatory_floor=F(1, 2), minimum_profit_margin=F(1, 5)))
        with pytest.raises(PlanoApprovalGateError, match=r"gates P21 FAIL .*rentabilidade=FAIL.*regulatório=FAIL"):
            assert_pode_aprovar_plano(_plano_store([], failing))

    def test_failed_p21_gates_can_be_overridden_with_justification(self):
        failing = canonical(evaluated_resultado(regulatory_floor=F(1, 2)))
        assert_pode_aprovar_plano(_plano_store([], failing), justificativa_override="preço estratégico aprovado")

    @pytest.mark.parametrize("model", [None, canonical(None)], ids=["no-canonical", "no-resultado"])
    def test_not_evaluated_view_blocks_fail_closed(self, model):
        with pytest.raises(PlanoApprovalGateError, match="financeiro exato NAO_AVALIADO"):
            assert_pode_aprovar_plano(_plano_store([], model))

    def test_store_without_canonical_loader_blocks_fail_closed(self):
        store = SimpleNamespace(read_invocations=lambda: [])
        with pytest.raises(PlanoApprovalGateError, match="NAO_AVALIADO"):
            assert_pode_aprovar_plano(store)

    def test_not_evaluated_view_can_be_overridden_with_justification(self):
        assert_pode_aprovar_plano(_plano_store([], None), justificativa_override="catálogo real ainda não certificável")

    def test_erro_still_blocks_even_with_gates_pass_and_justification(self):
        store = _plano_store([{"skill": "04-cronograma", "validacoes": [{"codigo": "ERR-X", "status": "ERRO"}]}])
        with pytest.raises(PlanoApprovalGateError, match="ERRO"):
            assert_pode_aprovar_plano(store, justificativa_override="x")

