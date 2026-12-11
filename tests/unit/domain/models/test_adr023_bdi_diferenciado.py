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


