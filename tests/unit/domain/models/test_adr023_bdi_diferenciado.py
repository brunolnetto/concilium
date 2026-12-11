"""Tests for ADR-023 — BDI Diferenciado por Categoria.

Covers:
  - Skill 04: equipment decomposition (ADR-023 §D3)

The float BDI table and project profile tests went with the models (#234, P23 N45).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from concilium.domain.models.canonical import CanonicalModel

# ── Helpers ──────────────────────────────────────────────────────────────────


def _make_meta():
    from concilium.domain.models.canonical import Meta

    return Meta(gerado_em=datetime(2026, 1, 1, tzinfo=UTC), contexto_id="ctx-bdi-test")


def _make_minimal_canonical(**kwargs) -> CanonicalModel:
    from concilium.domain.models.canonical import Coordenadas, Projeto, RegimeTrabalho

    defaults: dict = {
        "meta": _make_meta(),
        "projeto": Projeto(
            id="proj-bdi-test",
            nome="BDI Test",
            tipo_obra="pavimentacao",
            localizacao="CE",
            coordenadas=Coordenadas(lat=-3.7, lng=-38.5),
            data_inicio=date(2026, 1, 1),
            data_termino=date(2026, 12, 31),
            regime_trabalho=RegimeTrabalho(dias_semana=5, horas_dia=8),
            snapshot_catalogo_id="snap-bdi-test",
            snapshot_perfil_id="perf-bdi-test",
        ),
    }
    defaults.update(kwargs)
    return CanonicalModel(**defaults)


# ── TabelaBdi model ──────────────────────────────────────────────────────────


# ── Phase 5 §D3 — DecomposicaoEquipamento ────────────────────────────────────


class TestDecomposicaoEquipamento:
    """ADR-023 §D3: DecomposicaoEquipamento model validation."""

    def test_valid_decomposition(self):
        from concilium.domain.models.financial.bdi import DecomposicaoEquipamento

        d = DecomposicaoEquipamento(
            equip_id="EQ-001",
            custo_hora_total=100.0,
            custo_mao_obra_h=50.0,
            custo_diesel_h=20.0,
            custo_material_h=10.0,
            custo_capital_h=20.0,
        )
        assert d.custo_hora_total == 100.0
        assert abs(d.fracao_mao_obra - 0.70) < 1e-6  # (50+20)/100
        assert abs(d.fracao_diesel - 0.20) < 1e-6
        assert abs(d.fracao_material - 0.10) < 1e-6

    def test_components_must_sum_to_total(self):
        from concilium.domain.models.financial.bdi import DecomposicaoEquipamento

        with pytest.raises(Exception, match="Soma dos componentes"):
            DecomposicaoEquipamento(
                equip_id="EQ-BAD",
                custo_hora_total=100.0,
                custo_mao_obra_h=40.0,
                custo_diesel_h=20.0,
                custo_material_h=10.0,
                custo_capital_h=10.0,  # sums to 80, not 100
            )

    def test_fracao_properties_sum_to_one(self):
        from concilium.domain.models.financial.bdi import DecomposicaoEquipamento

        d = DecomposicaoEquipamento(
            equip_id="EQ-002",
            custo_hora_total=200.0,
            custo_mao_obra_h=80.0,
            custo_diesel_h=60.0,
            custo_material_h=40.0,
            custo_capital_h=20.0,
        )
        total = d.fracao_mao_obra + d.fracao_diesel + d.fracao_material
        assert abs(total - 1.0) < 1e-5

    def test_atributos_insumo_carries_decomposicao(self):
        from concilium.domain.models.catalog.catalogo import AtributosInsumo
        from concilium.domain.models.financial.bdi import DecomposicaoEquipamento

        decomp = DecomposicaoEquipamento(
            equip_id="EQ-003",
            custo_hora_total=100.0,
            custo_mao_obra_h=70.0,
            custo_diesel_h=30.0,
            custo_material_h=0.0,
            custo_capital_h=0.0,
        )
        attr = AtributosInsumo(decomposicao_equip=decomp)
        assert attr.decomposicao_equip is not None
        assert attr.decomposicao_equip.equip_id == "EQ-003"

    def test_atributos_insumo_decomposicao_none_by_default(self):
        from concilium.domain.models.catalog.catalogo import AtributosInsumo

        attr = AtributosInsumo()
        assert attr.decomposicao_equip is None


class TestSkill04EquipamentoDecomp:
    """ADR-023 §D3: skill 04 uses decomposicao_equip when available."""

    def _load_skill04(self):
        from concilium.application.skills import load_skill_stage

        return load_skill_stage("06-resultado-financeiro", "_precificacao", "run_precificacao_unitaria")

    def _make_canonical_with_eap(self):
        from concilium.domain.models.canonical import EapItem

        return _make_minimal_canonical(
            eap=[
                EapItem(
                    item_id="EAP-001",
                    ordem=1,
                    cpu_id="CPU-ESCAV",
                    descricao="Escavação",
                    unidade="m3",
                    quantitativo=100.0,
                )
            ]
        )

    def _catalog_with_decomp(self, decomp_data: dict | None):
        """Catalog with one EQUIPAMENTO insumo, optionally carrying decomposicao_equip."""
        atribs = {"consumo_litros_hora": 10.0}
        if decomp_data:
            atribs["decomposicao_equip"] = decomp_data
        return {
            "cpus": [
                {
                    "codigo": "CPU-ESCAV",
                    "descricao": "Escavação",
                    "unidade": "m3",
                    "origem": "PROPRIA",
                    "categoria": "TERRAPLENAGEM",
                    "producao_id_ref": "PROD-001",
                    "composicao_itens": [
                        {"insumo_id": "INS-ESCAV", "coeficiente": 1.0, "categoria_custo": "EQUIPAMENTO"},
                    ],
                }
            ],
            "insumos": [
                {
                    "codigo": "INS-ESCAV",
                    "tipo": "EQUIPAMENTO",
                    "descricao": "Escavadeira",
                    "unidade": "h",
                    "preco_unitario": 200.0,
                    "fonte_preco": "catalogo_proprio",
                    "atributos_especificos": atribs,
                }
            ],
            "produtividades": [{"id": "PROD-001", "producao_horaria": 10.0}],
        }

    def _minimal_perfil(self):
        return {"formula_bdi": {}}

    def test_with_decomp_routes_cost_to_correct_buckets(self):
        """When decomposicao_equip present: MAO_OBRA 70%, DIESEL 20%, MATERIAL 10%."""
        run = self._load_skill04()
        canonical_in = self._make_canonical_with_eap()
        decomp = {
            "equip_id": "INS-ESCAV",
            "custo_hora_total": 100.0,
            "custo_mao_obra_h": 50.0,
            "custo_diesel_h": 20.0,
            "custo_material_h": 10.0,
            "custo_capital_h": 20.0,
        }
        result = run(
            canonical_in=canonical_in,
            inputs={},
            catalogo=self._catalog_with_decomp(decomp),
            perfil=self._minimal_perfil(),
        )
        plan = result.canonical.planejamento
        assert len(plan) == 1
        p = plan[0]
        # equipamentos bucket should be ~0 (residual only)
        assert p.preco_unitario.equipamentos < 1e-6
        # mao_obra = 200 * (50+20)/100 = 140; diesel = 200 * 20/100 = 40; material = 200 * 10/100 = 20
        assert abs(p.preco_unitario.mao_obra - 140.0) < 0.01
        assert abs(p.preco_unitario.diesel - 40.0) < 0.01
        assert abs(p.preco_unitario.material - 20.0) < 0.01

    def test_without_decomp_emits_val_equip_decomp_aviso(self):
        """When decomposicao_equip absent: emits VAL-EQUIP-DECOMP AVISO."""
        run = self._load_skill04()
        canonical_in = self._make_canonical_with_eap()
        result = run(
            canonical_in=canonical_in,
            inputs={},
            catalogo=self._catalog_with_decomp(None),
            perfil=self._minimal_perfil(),
        )
        codes = {v.codigo: v.status for v in result.validacoes}
        assert "VAL-EQUIP-DECOMP" in codes
        assert codes["VAL-EQUIP-DECOMP"] == "AVISO"

    def test_without_decomp_uses_weighted_average_in_equipamentos(self):
        """Fallback: full cost stays in equipamentos bucket."""
        run = self._load_skill04()
        canonical_in = self._make_canonical_with_eap()
        result = run(
            canonical_in=canonical_in,
            inputs={},
            catalogo=self._catalog_with_decomp(None),
            perfil=self._minimal_perfil(),
        )
        plan = result.canonical.planejamento
        assert len(plan) == 1
        p = plan[0]
        # All 200 should be in equipamentos (no decomposition)
        assert abs(p.preco_unitario.equipamentos - 200.0) < 0.01

    def test_with_decomp_no_val_equip_decomp_aviso(self):
        """When decomposicao_equip present: VAL-EQUIP-DECOMP should NOT be emitted."""
        run = self._load_skill04()
        canonical_in = self._make_canonical_with_eap()
        decomp = {
            "equip_id": "INS-ESCAV",
            "custo_hora_total": 100.0,
            "custo_mao_obra_h": 70.0,
            "custo_diesel_h": 30.0,
            "custo_material_h": 0.0,
            "custo_capital_h": 0.0,
        }
        result = run(
            canonical_in=canonical_in,
            inputs={},
            catalogo=self._catalog_with_decomp(decomp),
            perfil=self._minimal_perfil(),
        )
        codes = [v.codigo for v in result.validacoes]
        assert "VAL-EQUIP-DECOMP" not in codes
