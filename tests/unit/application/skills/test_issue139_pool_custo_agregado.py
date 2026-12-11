"""Testes issue #139 — custo_unit_semanal do pool subestimado em itens multi-frente.

Parte 1: `_add_tipo_item_demand`/`_compute_custo_unit_fracs` dividiam `eq.custo_total`
(sempre "1 frente" por convenção ADR-091/ADR-162 D4) por `machine_weeks` (agregado — soma
`num_equipes` real por semana, todas as frentes). Verificado numericamente antes do fix:
item sozinho no pool com num_equipes=3 constante devolvia o valor de 1 frente inalterado
(1/3 do custo real). Corrigido via `_eq_custo_total_agregado` (skill 05, usa
`EquipeDireta.custo_operacional_agregado`, ADR-172 — integral semana a semana, já na mesma
base agregada de `machine_weeks`).

Parte 2: o mesmo tipo de mismatch (custo_total "1 frente" tratado como agregado) também
existia em skill 06 (`_consolidacao`) — `_br_build_venda_custo`, `_cat_accumulate_equipes_
sem_particao` e o próprio `_build_pe_for_equipe` (D6 do ADR-172) somavam/comparavam
`eq.custo_total` diretamente, sem diferenciar itens cobertos por pool (onde `custo_total`
pós-sobrescrita já É agregado, corrigido na parte 1) de itens sem pool (onde `custo_total`
continua "1 frente"). Esses consumidores da skill 06 foram removidos (#223, P23 N33/#234):
o custo por atividade é o exato do P16 (N20).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_MANIFESTS = Path(__file__).resolve().parents[4] / "src" / "concilium" / "application" / "skills" / "manifests"


def _load_skill05():
    p = _MANIFESTS / "05-equipes-e-alocacao" / "_skill_helpers" / "__init__.py"
    spec = importlib.util.spec_from_file_location("_issue139_skill05_helpers", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_issue139_skill05_helpers"] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load_skill05()


def _mk_sched(item_id: str, weeks: list[str], num_equipes: int):
    from concilium.domain.models.canonical import DistribuicaoSemanal, ScheduledActivityCanonical

    dist = {
        w: DistribuicaoSemanal(
            num_equipes=num_equipes,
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


def _mk_equipe(item_id: str, custo_total_1frente: float, custo_operacional_agregado: float, num_equipes_base: int):
    from concilium.domain.models.canonical import EquipeDireta

    return EquipeDireta(
        equipe_id=f"eq-{item_id}",
        item_id=item_id,
        cpu_id="CPU-X",
        custo_mao_obra_mensal=custo_total_1frente * 0.6,
        custo_equipamentos_mensal=custo_total_1frente * 0.3,
        custo_combustivel_total_mensal=custo_total_1frente * 0.1,
        custo_fixo_mensal=custo_total_1frente,
        custo_total=custo_total_1frente,
        custo_operacional_agregado=custo_operacional_agregado,
        num_equipes_base=num_equipes_base,
    )


class TestAplicarReconciliacaoPlanejamentoSincronizaAgregado:
    """Issue #139 parte 3: `_aplicar_reconciliacao_planejamento` (ADR-107, skill 05) é uma
    TERCEIRA via que sobrescreve `custo_total` para um valor "fonte de verdade" (agregado,
    de `plan.subtotal.sem_bdi.total` — mesma escala de `custo_venda_total`, todas as
    frentes), independente de contrato de pool. Sem sincronizar `custo_operacional_agregado`
    também, `_resolve_custo_equipe_agregado` (skill 06) usaria o valor stale (pré-
    reconciliação, calculado em skill-05 antes desta função rodar) — achado ao investigar
    uma regressão real no benchmark GOLDEN (margem caindo para -97%% após corrigir a issue
    #139 partes 1/2, porque `custo_operacional_agregado` de GOLDEN nunca era reconciliado
    e ficava ~3x maior que o `custo_total` já correto)."""

    def _mk_eq(self, item_id: str, custo_total: float, custo_operacional_agregado: float):
        return SimpleNamespace(
            item_id=item_id, custo_total=custo_total, custo_operacional_agregado=custo_operacional_agregado
        )

    def test_reconciliacao_sincroniza_custo_operacional_agregado(self):
        plan = SimpleNamespace(custo_sem_bdi=246_000.0, subtotal=None)
        eq = self._mk_eq("eap-01", custo_total=747_891.22, custo_operacional_agregado=747_891.22)
        validacoes: list = []
        MOD._aplicar_reconciliacao_planejamento(
            [eq], planejamento_map={"eap-01": plan}, planejamento_ref_map={}, validacoes=validacoes
        )
        assert eq.custo_total == pytest.approx(246_000.0)
        assert eq.custo_operacional_agregado == pytest.approx(246_000.0)
        assert any(v.codigo == "VAL-PLANEJAMENTO-OVERRIDE" for v in validacoes)


    def test_sem_desvio_significativo_nao_altera_nada(self):
        plan = SimpleNamespace(custo_sem_bdi=246_000.0, subtotal=None)
        eq = self._mk_eq("eap-01", custo_total=246_000.5, custo_operacional_agregado=246_000.5)
        validacoes: list = []
        MOD._aplicar_reconciliacao_planejamento(
            [eq], planejamento_map={"eap-01": plan}, planejamento_ref_map={}, validacoes=validacoes
        )
        assert eq.custo_total == pytest.approx(246_000.5)
        assert eq.custo_operacional_agregado == pytest.approx(246_000.5)
        assert validacoes == []
