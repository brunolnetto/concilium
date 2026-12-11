"""Tests for ADR-023 — BDI Diferenciado por Categoria.

Covers:
  - Skill 04: equipment decomposition (ADR-023 §D3)

The float BDI table and project profile tests went with the models (#234, P23 N45).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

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


# ── Phase 5 §D3 — DecomposicaoEquipamento: removed by #315 (P23 N56) ─────────


def test_catalog_decomposicao_equip_is_ignored():
    """The catalog data may still carry the float R$/h decomposition; the model ignores it."""
    from concilium.domain.models.catalog.catalogo import AtributosInsumo

    attr = AtributosInsumo(decomposicao_equip={"custo_hora_total": 100.0, "custo_diesel_h": 30.0})
    assert not hasattr(attr, "decomposicao_equip")
    assert "decomposicao_equip" not in AtributosInsumo.model_fields


