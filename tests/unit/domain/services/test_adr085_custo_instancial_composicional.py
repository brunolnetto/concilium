"""ADR-085: Custo Instancial Composicional Temporal.

Testa:
  A. Modelo: campos novos em InstanciaRecurso / CustoParticionadoItem / RecursoContrato
  B. Helper composicional: custo ativo (todos) + idle (MO integral + EQ reduzida) + demob
  C. Decomposição da taxa unitária por componente em _build_contratos_recurso
  D. Custo instancial substitui fórmula monolítica + mob tardia + desmob efetiva
  E. (removido, #234) Invariante categorial custo_inst_*
  F. Retrocompatibilidade: sem c_idle → fórmula monolítica preservada
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


def _load_helpers_a():
    """Carrega o módulo _skill_helpers (dir com hífen → importlib)."""
    here = Path(__file__).resolve().parents[4]
    path = (
        here
        / "src"
        / "concilium"
        / "application"
        / "skills"
        / "manifests"
        / "05-equipes-e-alocacao"
        / "_skill_helpers"
        / "__init__.py"
    )
    spec = importlib.util.spec_from_file_location("skill05_helpers_a_test", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["skill05_helpers_a_test"] = mod
    spec.loader.exec_module(mod)
    return mod


# ─────────────────────────────────────────────────────────────────────────────
# A. Novos campos de modelo
# ─────────────────────────────────────────────────────────────────────────────


class TestNovosCamposModelo085:
    def test_instancia_tem_campos_de_ciclo_de_vida_sem_dinheiro(self):
        """#234: a instância guarda o ciclo de vida físico; o custo instancial em float saiu."""
        from concilium.domain.models.canonical import InstanciaRecurso

        inst = InstanciaRecurso(
            instancia_id="X-01",
            contrato_id="c",
            tipo_id="X",
            numero=1,
            semana_entrada="2026-W01",
            semana_saida="2026-W10",
        )
        for campo in ("semana_mobilizacao", "semana_desmobilizacao", "semanas_off", "segmentos_idle"):
            assert hasattr(inst, campo)
        assert not [f for f in InstanciaRecurso.model_fields if f.startswith("custo") or f.startswith("economia")]
        assert inst.semana_mobilizacao == ""

    def test_contrato_tem_taxas_por_componente(self):
        from concilium.domain.models.canonical import RecursoContrato

        rc = RecursoContrato(
            contrato_id="c",
            tipo_id="X",
            quantidade_contratada=1,
            semana_inicio="2026-W01",
            semana_fim="2026-W10",
            semanas_contrato=10,
            custo_unit_semanal=1000.0,
            custo_total_contrato=10000.0,
        )
        for campo in (
            "custo_unit_semanal_mo",
            "custo_unit_semanal_eq",
            "custo_unit_semanal_comb",
            "custo_unit_semanal_mat",
            "rho_idle_eq",
        ):
            assert hasattr(rc, campo)
        assert rc.rho_idle_eq == 1.0


class TestComputeInstanciaLifecycleMobDemob:
    """ADR-085 lifecycle of a slot, physical only (#234): mob/demob weeks and early demob."""

    def _contrato(self, semana_fim="S010"):
        from types import SimpleNamespace

        return SimpleNamespace(semana_fim=semana_fim)

    def _lifecycle(self, instance_week_map, mobilizacao_por_instancia=None, semana_fim="S010"):
        mod = _load_helpers_a()
        return mod._compute_instancia_lifecycle(
            i=1,
            instance_week_map=instance_week_map,
            contrato=self._contrato(semana_fim),
            contract_start_idx=1,
            contract_end_idx=10,
            apply_idle_gaps=True,
            c_mo=1000.0,
            c_idle_unit=80.0,
            c_mob_unit=1800.0,
            c_demob_unit=2500.0,
            mobilizacao_por_instancia={} if mobilizacao_por_instancia is None else mobilizacao_por_instancia,
        )

    def test_mobilizacao_e_desmob_antecipada_para_instancia_usada(self):
        mobilizacao: dict = {}
        sm_mob, sm_demob, semanas_off, desmob_aplicada, idle_segs = self._lifecycle(
            {1: {"S003": "eap-A", "S004": "eap-A"}}, mobilizacao
        )
        assert (sm_mob, sm_demob) == ("S003", "S004")
        assert desmob_aplicada is True  # trailing S005..S010 fora do ciclo
        assert semanas_off == 2 + 6  # S001..S002 antes, S005..S010 depois
        assert idle_segs == []
        assert mobilizacao == {1: "S003"}

    def test_sem_trailing_nao_ha_desmob_antecipada(self):
        sm_mob, sm_demob, semanas_off, desmob_aplicada, _segs = self._lifecycle(
            {1: {f"S{n:03d}": "eap-A" for n in range(1, 11)}}
        )
        assert (sm_mob, sm_demob, semanas_off, desmob_aplicada) == ("S001", "S010", 0, False)

    def test_instancia_nao_utilizada(self):
        assert self._lifecycle({1: {}}) == ("", "", 0, False, [])


def _mk_sched(item_id, weeks):
    """ScheduledActivityCanonical com distribuicao_semanal (1 equipe nas semanas dadas)."""
    from concilium.domain.models.canonical import (
        DistribuicaoSemanal,
        ScheduledActivityCanonical,
    )

    dist = {
        w: DistribuicaoSemanal(
            num_equipes=1,
            qtd_executada=10.0,
            qtd_acumulada=10.0,
            pct=1.0,
            eficiencia=1.0,
            fator_clima=1.0,
            fator_calendario=1.0,
        )
        for w in weeks
    }
    return ScheduledActivityCanonical(
        activity_id=item_id,
        start_week=0,
        end_week=len(weeks),
        duration_weeks=len(weeks),
        distribuicao_semanal=dist,
    )


def _mk_equipe(item_id, mo, eq, comb, mat, custo_total):
    from concilium.domain.models.canonical import EquipeDireta

    return EquipeDireta(
        equipe_id=f"eq-{item_id}",
        item_id=item_id,
        cpu_id="CPU-X",
        custo_mao_obra_mensal=mo,
        custo_equipamentos_mensal=eq,
        custo_combustivel_total_mensal=comb,
        custo_material_mensal=mat,
        custo_fixo_mensal=mo + eq + mat,
        custo_total=custo_total,
    )


class TestPipelineComposicional:
    """Dois itens do mesmo tipo, um tardio, com resource_costs (c_idle > 0)."""

    def _run(self, with_idle: bool, weeks_b=None, mo=8000.0, remob=(5000.0, 2500.0)):
        mod = _load_helpers_a()
        # eap-A: semanas S001..S010 (cedo) | eap-B: tardio (gap longo por padrão)
        weeks_a = [f"S{n:03d}" for n in range(1, 11)]
        if weeks_b is None:
            weeks_b = [f"S{n:03d}" for n in range(20, 26)]
        # custo_total calibrado para custo_unit_semanal=13000 (= soma componentes) por mw
        base = mo + 3000.0 + 1500.0 + 500.0
        equipes = [
            _mk_equipe("eap-A", mo, 3000.0, 1500.0, 500.0, base * 10),
            _mk_equipe("eap-B", mo, 3000.0, 1500.0, 500.0, base * 6),
        ]
        sched_lookup = {"eap-A": _mk_sched("eap-A", weeks_a), "eap-B": _mk_sched("eap-B", weeks_b)}
        resource_costs = (
            {
                "ESC": {
                    "custo_mob_unit": remob[0],
                    "custo_demob_unit": remob[1],
                    "custo_idle_semanal_unit": 2000.0,
                    "unidade_faturamento": "dia_cal",
                }
            }
            if with_idle
            else {}
        )
        rcpsp_spec = {
            "resource_pool": {"ESC": 1},
            "activities": [
                {"item_id": "eap-A", "required_resources": {"ESC": 1}},
                {"item_id": "eap-B", "required_resources": {"ESC": 1}},
            ],
            "resource_costs": resource_costs,
        }
        validacoes = []
        contratos, atribuicao, cadeias = mod._build_contratos_recurso(equipes, rcpsp_spec, sched_lookup, validacoes)
        # Baseline "autônomo" (custo antes da atribuição ao pool); não é mais um campo da equipe (#234).
        self._autonomo = {}
        for eq in equipes:
            if eq.item_id in atribuicao:
                self._autonomo[eq.item_id] = eq.custo_total
                eq.custo_total = atribuicao[eq.item_id][0]
        instancias, _comp, _res = mod._build_instancias_recurso(contratos, rcpsp_spec, sched_lookup, validacoes)
        return mod, contratos, equipes, instancias, validacoes

    def test_taxas_por_componente_somam_unitaria(self):
        _mod, contratos, _eq, _inst, _val = self._run(with_idle=True)
        c = contratos[0]
        soma = c.custo_unit_semanal_mo + c.custo_unit_semanal_eq + c.custo_unit_semanal_comb + c.custo_unit_semanal_mat
        assert soma == pytest.approx(c.custo_unit_semanal, rel=1e-3)

    def test_mobilizacao_tardia_preenchida(self):
        _mod, contratos, _eq, _inst, _val = self._run(with_idle=True)
        c = contratos[0]
        # instância única (pool=1); mobilizada na primeira semana ativa global S001
        assert c.mobilizacao_por_instancia
        assert c.mobilizacao_por_instancia.get(1) == "S001"

    def test_contrato_nao_e_reescrito_pelo_custo_instancial(self):
        """#234: o custo do contrato fica o da construção (quantidade × unitário × semanas)."""
        _mod, contratos, _eq, _inst, _val = self._run(with_idle=True)
        c = contratos[0]
        monolitico = c.quantidade_contratada * c.custo_unit_semanal * c.semanas_contrato
        assert c.custo_total_contrato == pytest.approx(monolitico, abs=1.0)
        assert not hasattr(c, "particao_por_item")

    def test_gap_longo_vira_off(self):
        """Gap (9 sem) > gap_max → recurso desmobilizado: semanas OFF, sem segmento ocioso."""
        _mod, _contratos, _equipes, instancias, _val = self._run(with_idle=True)
        inst = instancias[0]
        assert inst.semanas_off > 0
        assert inst.segmentos_idle == []

    def test_gap_curto_economico_vira_idle(self):
        """Gap curto + MO barata + remob caro → ponte ociosa (regra legada, N35.3).

        idle_week_cost = MO(200) + EQ_idle(2000) = 2200; gap=2 → 4400 ≤ remob(20000+10000)=30000.
        """
        weeks_b_curto = [f"S{n:03d}" for n in range(13, 19)]  # gap S011,S012 = 2 sem
        _mod, _contratos, _equipes, instancias, _val = self._run(
            with_idle=True, weeks_b=weeks_b_curto, mo=200.0, remob=(20000.0, 10000.0)
        )
        inst = instancias[0]
        assert [(s.semana_inicio, s.semana_fim) for s in inst.segmentos_idle] == [("S011", "S012")]
        assert inst.semanas_off == 0  # nada off interno: gap foi mantido idle

    def test_gap_curto_mo_pesada_vira_off(self):
        """Gap curto mas MO pesada → liberar é mais barato que manter idle: OFF (N35.3).

        idle_week_cost = MO(8000)+EQ_idle(2000)=10000; gap=2 → 20000 > remob(5000+2500)=7500.
        """
        weeks_b_curto = [f"S{n:03d}" for n in range(13, 19)]  # gap = 2 sem
        _mod, _contratos, _equipes, instancias, _val = self._run(
            with_idle=True, weeks_b=weeks_b_curto, mo=8000.0, remob=(5000.0, 2500.0)
        )
        inst = instancias[0]
        assert inst.segmentos_idle == []
        assert inst.semanas_off > 0
