"""Tests for cubo_roster_real_projection/_dispatch.py (ADR-174 F4 faces)."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from concilium.application.services.analytics.cubo_roster_real_projection._dispatch import (
    _FACES,
    cubo_roster_real_projection_contract,
    resolve_cubo_roster_real_projection,
)
from concilium.domain.models.canonical import AtivoEquipamentoReal, MembroEquipeReal


def _canonical():
    return SimpleNamespace(
        projeto=SimpleNamespace(
            nome="Projeto Dispatch", id="proj-1", data_inicio=date(2026, 1, 1), data_termino=date(2026, 1, 31)
        )
    )


def _roster_mo():
    return [
        MembroEquipeReal(
            individuo_id="mo-001", funcao_id="MO-ARMADOR", salario_base_mensal=3000.0, data_admissao=date(2026, 1, 1)
        ),
        MembroEquipeReal(
            individuo_id="mo-002",
            funcao_id="MO-CARPINTEIRO",
            salario_base_mensal=2800.0,
            data_admissao=date(2026, 1, 1),
        ),
    ]


def _roster_eq():
    return [
        AtivoEquipamentoReal(
            ativo_id="eq-001",
            equip_id="EQ-ESCAVADEIRA",
            custo_locacao_mensal_real=12000.0,
            data_contrato_inicio=date(2026, 1, 1),
        )
    ]


class TestCuboRosterRealProjectionContract:
    def test_contrato_lista_todas_as_faces(self):
        contract = cubo_roster_real_projection_contract()
        assert contract["status"] == "NOT_EVALUATED"
        assert set(contract["faces"]) == set(_FACES)
        assert contract["default_face"] == "resumo_por_instancia"


class TestCuboRosterRealProjectionDispatch:
    """P23 N48 (#234): every face is NOT_EVALUATED, whatever roster is given."""

    @pytest.mark.parametrize("face", sorted(_FACES))
    def test_toda_face_e_not_evaluated(self, face):
        result = resolve_cubo_roster_real_projection(_canonical(), _roster_mo(), _roster_eq(), face=face)
        assert result["face"] == face
        assert result["status"] == "NOT_EVALUATED"
        assert [m["code"] for m in result["motivos"]] == ["ROSTER_SEM_LIVRO_EXATO"]
        assert result["rows"] == [] and result["columns"] == [] and result["totais"] is None
        assert result["operator_meta"]["status"] == "NOT_EVALUATED"

    def test_filtros_sao_ecoados_sem_linhas(self):
        result = resolve_cubo_roster_real_projection(
            _canonical(), _roster_mo(), _roster_eq(), categoria="EQUIPAMENTO", instancia_id="mo-001", top_n=1
        )
        assert result["rows"] == []
        assert result["filtros_aplicados"] == {
            "categoria": "EQUIPAMENTO", "grupo_id": None, "instancia_id": "mo-001", "top_n": 1
        }

    def test_face_invalida_cai_no_default(self):
        result = resolve_cubo_roster_real_projection(_canonical(), _roster_mo(), face="nao_existe")
        assert result["face"] == "resumo_por_instancia"

    def test_granularidade_invalida_cai_em_mes(self):
        result = resolve_cubo_roster_real_projection(_canonical(), _roster_mo(), granularidade="decada")
        assert result["granularidade"] == "mes"

    def test_sem_roster_retorna_rows_vazias_sem_erro(self):
        result = resolve_cubo_roster_real_projection(_canonical(), [], [])
        assert result["rows"] == []
        assert result["invariantes_ok"] is True
