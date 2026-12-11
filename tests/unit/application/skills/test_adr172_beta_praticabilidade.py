"""Testes ADR-172 — Produtividade Efetiva de Precificação (β_i) + custo_operacional_agregado.

Cobre `_resolve_beta_praticabilidade` (_preco_cpu.py) e sua integração em
`_resolve_preco_cat_item`/`_build_planejamento_entry`:
  - β_i = média de η_p (praticabilidade: clima×calendário×jornada, já calculada por
    semana em DistribuicaoSemanal.eta_p) ponderada por num_equipes, só semanas ativas
  - fallback 1.0 (sem correção) quando não há cronograma, item sem schedule, ou sem
    semanas ativas — nunca um valor inventado
  - aplicado só na Fonte 1 (bottom-up, produtividade); Fonte 2 sempre beta=1.0
  - produtividade_catalogo (ADR-162 D1) permanece intocado — beta é campo separado

Cobre também `EquipeDireta.custo_operacional_agregado` (skill 05). Seu uso histórico no
PE legado (`_build_pe_for_equipe`, removido no #260 em favor do PE exato P23 N24) servia
para corrigir um mismatch de escala
descoberto ao verificar β_i contra o benchmark AGIS: `custo_venda_total` é agregado (todas
as frentes), mas `custo_fixo_total` (usado antes para `delta`) é referência de 1 frente —
comparar os dois diretamente subestimava o lado do custo para itens com >1 frente. A
correção usa `custo_operacional_agregado` (integral semana a semana, robusto a rampa por
construção, já soma num_equipes real por semana — sem multiplicar por nenhuma constante
nominal de n_frentes), com fallback em cascata (custo_operacional_real × n_frentes, depois
custo_fixo_total) quando o campo novo não está disponível.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

_MANIFESTS = Path(__file__).resolve().parents[4] / "src" / "concilium" / "application" / "skills" / "manifests"


def _load_precif():
    p = _MANIFESTS / "06-resultado-financeiro" / "_precificacao" / "_skill_helpers" / "__init__.py"
    spec = importlib.util.spec_from_file_location("_adr172_precif_helpers", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_adr172_precif_helpers"] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_skill05():
    p = _MANIFESTS / "05-equipes-e-alocacao" / "_skill_helpers" / "__init__.py"
    spec = importlib.util.spec_from_file_location("_adr172_skill05_helpers", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_adr172_skill05_helpers"] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load_precif()
SKILL05 = _load_skill05()


def _semana(num_equipes: float, eta_p: float) -> SimpleNamespace:
    return SimpleNamespace(num_equipes=num_equipes, eta_p=eta_p)


def _sa(dist: dict) -> SimpleNamespace:
    return SimpleNamespace(distribuicao_semanal=dist)


class TestResolveBetaPraticabilidade:
    def test_sem_sched_por_item_retorna_1(self):
        assert MOD._resolve_beta_praticabilidade("eap-01", None) == 1.0

    def test_item_sem_schedule_retorna_1(self):
        assert MOD._resolve_beta_praticabilidade("eap-01", {}) == 1.0

    def test_sem_semanas_ativas_retorna_1(self):
        sched = {"eap-01": _sa({"2026-W01": _semana(0, 0.7), "2026-W02": _semana(0, 0.6)})}
        assert MOD._resolve_beta_praticabilidade("eap-01", sched) == 1.0

    def test_caso_ideal_eta_p_1_em_todas_semanas_retorna_1(self):
        sched = {"eap-01": _sa({"2026-W01": _semana(2, 1.0), "2026-W02": _semana(3, 1.0)})}
        assert MOD._resolve_beta_praticabilidade("eap-01", sched) == pytest.approx(1.0)

    def test_praticabilidade_constante_abaixo_de_1(self):
        """η_p=0.8 em toda semana ativa -> β_i=0.8, independente do peso."""
        sched = {"eap-01": _sa({"2026-W01": _semana(2, 0.8), "2026-W02": _semana(5, 0.8)})}
        assert MOD._resolve_beta_praticabilidade("eap-01", sched) == pytest.approx(0.8)

    def test_media_ponderada_por_num_equipes(self):
        """3 semanas com num_equipes=[1,1,4] e eta_p=[1.0,1.0,0.5]:
        β = (1·1.0 + 1·1.0 + 4·0.5)/(1+1+4) = 4.0/6 = 0.6667 — a semana de 4 equipes
        domina a média, não uma média simples dos 3 valores (que daria 0.8333)."""
        sched = {
            "eap-01": _sa(
                {
                    "2026-W01": _semana(1, 1.0),
                    "2026-W02": _semana(1, 1.0),
                    "2026-W03": _semana(4, 0.5),
                }
            )
        }
        beta = MOD._resolve_beta_praticabilidade("eap-01", sched)
        assert beta == pytest.approx(4.0 / 6.0, rel=1e-6)
        media_simples = (1.0 + 1.0 + 0.5) / 3
        assert beta != pytest.approx(media_simples)

    def test_semanas_inativas_nao_contam_no_peso(self):
        """Semana com num_equipes=0 não entra no numerador nem denominador, mesmo com
        eta_p baixo registrado (ex: resíduo de cálculo antes da mobilização)."""
        sched = {
            "eap-01": _sa(
                {
                    "2026-W01": _semana(0, 0.1),
                    "2026-W02": _semana(2, 1.0),
                }
            )
        }
        assert MOD._resolve_beta_praticabilidade("eap-01", sched) == pytest.approx(1.0)

    def test_outro_item_no_mesmo_sched_por_item_nao_interfere(self):
        sched = {
            "eap-01": _sa({"2026-W01": _semana(1, 0.5)}),
            "eap-02": _sa({"2026-W01": _semana(1, 1.0)}),
        }
        assert MOD._resolve_beta_praticabilidade("eap-02", sched) == pytest.approx(1.0)
        assert MOD._resolve_beta_praticabilidade("eap-01", sched) == pytest.approx(0.5)


class TestResolvePrecoCatItemComBeta:
    """Integração: `_resolve_preco_cat_item` aplica β_i só na Fonte 1, retorna 5-tupla."""

    _ARGS = dict(
        prod_lookup={},
        insumo_lookup={},
        repo=MagicMock(),
        jurisdicao_id=None,
        overrides=None,
        data_base="2026-01-01",
        preco_diesel=6.20,
        alpha_clt=1.777,
        alpha_mensalista=1.060,
        catalog_session=None,
    )

    def test_fonte1_sem_schedule_beta_1_preco_inalterado(self):
        item = SimpleNamespace(item_id="eap-01")
        cpu = {"codigo": "CPU-01"}
        preco_cat = {"material": 2.0, "diesel": 1.0, "mao_obra": 5.0, "equipamentos": 3.0}
        validacoes: list = []
        with patch.object(
            MOD._process_item, "_compute_preco_cat_from_production", return_value=(dict(preco_cat), 25.0)
        ):
            result, _equip, usou_fallback, produtividade_catalogo, beta = MOD._resolve_preco_cat_item(
                item,
                cpu,
                self._ARGS["prod_lookup"],
                self._ARGS["insumo_lookup"],
                self._ARGS["repo"],
                self._ARGS["jurisdicao_id"],
                self._ARGS["overrides"],
                self._ARGS["data_base"],
                set(),
                validacoes,
                self._ARGS["preco_diesel"],
                self._ARGS["alpha_clt"],
                self._ARGS["alpha_mensalista"],
                self._ARGS["catalog_session"],
                None,
            )
        assert usou_fallback is False
        assert produtividade_catalogo == pytest.approx(25.0)
        assert beta == pytest.approx(1.0)
        assert result == preco_cat

    def test_fonte1_com_praticabilidade_reduzida_divide_preco(self):
        """β_i=0.8 -> cada categoria de preco_cat é dividida por 0.8 (preço sobe)."""
        item = SimpleNamespace(item_id="eap-01")
        cpu = {"codigo": "CPU-01"}
        preco_cat = {"material": 2.0, "diesel": 1.0, "mao_obra": 5.0, "equipamentos": 3.0}
        sched_por_item = {"eap-01": _sa({"2026-W01": _semana(2, 0.8)})}
        validacoes: list = []
        with patch.object(
            MOD._process_item, "_compute_preco_cat_from_production", return_value=(dict(preco_cat), 25.0)
        ):
            result, _equip, usou_fallback, produtividade_catalogo, beta = MOD._resolve_preco_cat_item(
                item,
                cpu,
                self._ARGS["prod_lookup"],
                self._ARGS["insumo_lookup"],
                self._ARGS["repo"],
                self._ARGS["jurisdicao_id"],
                self._ARGS["overrides"],
                self._ARGS["data_base"],
                set(),
                validacoes,
                self._ARGS["preco_diesel"],
                self._ARGS["alpha_clt"],
                self._ARGS["alpha_mensalista"],
                self._ARGS["catalog_session"],
                sched_por_item,
            )
        assert beta == pytest.approx(0.8)
        assert produtividade_catalogo == pytest.approx(25.0), "produtividade_catalogo (ρ_i) não muda por β_i"
        for cat, valor in preco_cat.items():
            assert result[cat] == pytest.approx(valor / 0.8)

    def test_fonte2_fallback_sempre_beta_1(self):
        """Fonte 2 (composicao_itens) não tem produtividade a corrigir — beta=1.0
        mesmo com cronograma/praticabilidade reduzida disponível."""
        item = SimpleNamespace(item_id="eap-01")
        cpu = {"codigo": "CPU-01"}
        preco_cat_fallback = {"material": 3.0, "diesel": 0.0, "mao_obra": 0.0, "equipamentos": 1.0}
        sched_por_item = {"eap-01": _sa({"2026-W01": _semana(2, 0.5)})}
        validacoes: list = []
        with (
            patch.object(MOD._process_item, "_compute_preco_cat_from_production", return_value=(None, 0.0)),
            patch.object(
                MOD._process_item,
                "_preco_cat_fallback_composicao",
                return_value=(preco_cat_fallback, set()),
            ),
        ):
            result, _equip, usou_fallback, produtividade_catalogo, beta = MOD._resolve_preco_cat_item(
                item,
                cpu,
                self._ARGS["prod_lookup"],
                self._ARGS["insumo_lookup"],
                self._ARGS["repo"],
                self._ARGS["jurisdicao_id"],
                self._ARGS["overrides"],
                self._ARGS["data_base"],
                set(),
                validacoes,
                self._ARGS["preco_diesel"],
                self._ARGS["alpha_clt"],
                self._ARGS["alpha_mensalista"],
                self._ARGS["catalog_session"],
                sched_por_item,
            )
        assert usou_fallback is True
        assert beta == pytest.approx(1.0)
        assert result == preco_cat_fallback


class TestBuildPlanejamentoEntryBeta:
    def _make_item(self, item_id="I-01", cpu_id="CPU-01", q=10.0):
        item = MagicMock()
        item.item_id = item_id
        item.cpu_id = cpu_id
        item.quantitativo = q
        return item

    def test_default_beta_e_1(self):
        item = self._make_item()
        preco_cat = {"material": 5.0, "diesel": 0.0, "mao_obra": 0.0, "equipamentos": 0.0}
        result = MOD._build_planejamento_entry(item, preco_cat)
        assert result.beta_praticabilidade == pytest.approx(1.0)

    def test_propaga_beta_informado(self):
        item = self._make_item()
        preco_cat = {"material": 5.0, "diesel": 0.0, "mao_obra": 0.0, "equipamentos": 0.0}
        result = MOD._build_planejamento_entry(item, preco_cat, beta_praticabilidade=0.75)
        assert result.beta_praticabilidade == pytest.approx(0.75)

    def test_produtividade_catalogo_e_beta_sao_campos_independentes(self):
        item = self._make_item()
        preco_cat = {"material": 5.0, "diesel": 0.0, "mao_obra": 0.0, "equipamentos": 0.0}
        result = MOD._build_planejamento_entry(
            item, preco_cat, produtividade_catalogo=25.0, beta_praticabilidade=0.75
        )
        assert result.produtividade_catalogo == pytest.approx(25.0)
        assert result.beta_praticabilidade == pytest.approx(0.75)


class TestBuildSchedPorItem:
    def test_sem_cronograma_retorna_vazio(self):
        canonical = SimpleNamespace(cronograma=None)
        assert MOD._build_sched_por_item(canonical) == {}

    def test_constroi_mapa_por_activity_id(self):
        sa1 = SimpleNamespace(activity_id="eap-01", distribuicao_semanal={})
        sa2 = SimpleNamespace(activity_id="eap-02", distribuicao_semanal={})
        canonical = SimpleNamespace(cronograma=SimpleNamespace(scheduled_activities=[sa1, sa2]))
        result = MOD._build_sched_por_item(canonical)
        assert result == {"eap-01": sa1, "eap-02": sa2}


class TestEquipeDiretaCustoOperacionalAgregadoField:
    def test_default_e_zero(self):
        from concilium.domain.models.canonical import EquipeDireta

        eq = EquipeDireta(item_id="eap-01", cpu_id="CPU-01", custo_fixo_mensal=1000.0)
        assert eq.custo_operacional_agregado == 0.0
