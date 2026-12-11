"""Tests for ADR-023 — BDI Diferenciado por Categoria.

Covers:
  - TabelaBdi model validates with DEFAULT_BDI_TABELA values
  - resolver_componentes_bdi() applies PerfilBdiProjeto overrides
  - Skill 04: equipment decomposition (ADR-023 §D3)
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from concilium.domain.models.canonical import CanonicalModel
from concilium.domain.models.financial.bdi import (
    DEFAULT_BDI_TABELA,
    ComponentesBdi,
    PerfilBdiProjeto,
    TabelaBdi,
    resolver_componentes_bdi,
)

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


def _comp_bdi_from_total(target_bdi: float) -> ComponentesBdi:
    """Build a ComponentesBdi where bdi_total == target_bdi.

    Uses only the lucro (l) component with all others zeroed, so:
        bdi_total = (1 + l) / 1 - 1 = l
    """
    return ComponentesBdi(
        ac=0.0,
        df=0.0,
        r=0.0,
        cr=0.0,
        l=target_bdi,
        cofins=0.0,
        iss=0.0,
        pis=0.0,
        cssl=0.0,
        ir=0.0,
    )


def _make_bdi_perfil(**lucro_overrides) -> PerfilBdiProjeto:
    """Build a valid PerfilBdiProjeto using DEFAULT component values by default.

    Pass keyword args (mao_obra, material, servicos, indireto, diesel) to override lucro.
    """
    from concilium.domain.models.financial.bdi import (
        AplicacaoTributaria,
        CheckboxTributo,
        PerfilBdiProjeto,
        PerfilLucroProjeto,
        PerfilTributarioProjeto,
    )

    def _trib(a: float) -> CheckboxTributo:
        return CheckboxTributo(aplicavel=a > 0, aliquota=a)

    def _aplic_from_comp(comp: ComponentesBdi) -> AplicacaoTributaria:
        return AplicacaoTributaria(
            iss=_trib(comp.iss),
            cofins=_trib(comp.cofins),
            pis=_trib(comp.pis),
            cssl=_trib(comp.cssl),
            ir=_trib(comp.ir),
        )

    tributario = PerfilTributarioProjeto(
        regime="lucro_presumido",
        municipio="Goiânia/GO",
        iss_aliquota_municipal=0.05,
        mao_obra=_aplic_from_comp(DEFAULT_BDI_TABELA.mao_obra),
        material=_aplic_from_comp(DEFAULT_BDI_TABELA.material),
        servicos=_aplic_from_comp(DEFAULT_BDI_TABELA.servicos),
        indireto=_aplic_from_comp(DEFAULT_BDI_TABELA.indireto),
        diesel=_aplic_from_comp(DEFAULT_BDI_TABELA.diesel),
    )
    lucro = PerfilLucroProjeto(
        mao_obra=lucro_overrides.get("mao_obra", DEFAULT_BDI_TABELA.mao_obra.l),
        material=lucro_overrides.get("material", DEFAULT_BDI_TABELA.material.l),
        servicos=lucro_overrides.get("servicos", DEFAULT_BDI_TABELA.servicos.l),
        indireto=lucro_overrides.get("indireto", DEFAULT_BDI_TABELA.indireto.l),
        diesel=lucro_overrides.get("diesel", DEFAULT_BDI_TABELA.diesel.l),
    )
    return PerfilBdiProjeto(
        projeto_id="proj-bdi-test",
        content_hash="test-hash-0000",
        confirmado_em=datetime(2026, 1, 1, tzinfo=UTC),
        confirmado_por="test@mendeslobo.com",
        tributario=tributario,
        lucro=lucro,
    )


# ── TabelaBdi model ──────────────────────────────────────────────────────────


class TestTabelaBdi:
    def test_default_tabela_bdi_is_valid(self):
        """DEFAULT_BDI_TABELA must be a valid TabelaBdi instance."""
        assert isinstance(DEFAULT_BDI_TABELA, TabelaBdi)

    def test_default_bdi_mao_obra(self):
        """Default MO BDI ≈ 29.97% — planilha AGIS / fórmula TCU multiplicativa.

        Componentes: AC=5%, DF=1.5%, R=1%, L=9% | ISS=5%, CSSL=1.99%, IR=2.74%
        BDI = (1.05)(1.015)(1.01)(1.09) / (1 - 0.0973) - 1 ≈ 29.97%
        """
        assert abs(DEFAULT_BDI_TABELA.mao_obra.bdi_total - 0.2997) < 1e-3

    def test_default_bdi_material(self):
        """Default material BDI = 4.00% — apenas lucro, sem tributos sobre fornecimento."""
        assert abs(DEFAULT_BDI_TABELA.material.bdi_total - 0.04) < 1e-6

    def test_default_bdi_diesel(self):
        """Default diesel BDI = 4.00% — tratado como fornecimento de insumo (planilha AGIS)."""
        assert abs(DEFAULT_BDI_TABELA.diesel.bdi_total - 0.04) < 1e-6

    def test_default_bdi_indireto(self):
        """Default indireto BDI ≈ 25.21% — planilha AGIS / fórmula TCU multiplicativa.

        Componentes: AC=5%, DF=1.5%, R=1%, L=5% | ISS=5%, CSSL=1.99%, IR=2.74%
        BDI = (1.05)(1.015)(1.01)(1.05) / (1 - 0.0973) - 1 ≈ 25.23%
        (Planilha mostra 25.21% — diferença de 0.02% por arredondamento na planilha)
        """
        assert abs(DEFAULT_BDI_TABELA.indireto.bdi_total - 0.2523) < 1e-3

    def test_tabela_bdi_round_trip(self):
        """TabelaBdi serializes and deserializes without loss."""
        raw = DEFAULT_BDI_TABELA.model_dump()
        restored = TabelaBdi.model_validate(raw)
        assert abs(restored.mao_obra.bdi_total - DEFAULT_BDI_TABELA.mao_obra.bdi_total) < 1e-9

    def test_componentes_bdi_accepts_zero_values(self):
        """ComponentesBdi with all-zero components gives BDI=0 (cost-plus contract)."""
        comp = ComponentesBdi(
            ac=0.0,
            df=0.0,
            r=0.0,
            cr=0.0,
            l=0.0,
            cofins=0.0,
            iss=0.0,
            pis=0.0,
            cssl=0.0,
            ir=0.0,
        )
        assert comp.bdi_total == 0.0


class TestResolverComponentesBdi:
    def test_resolver_returns_tabela_when_override_matches_defaults(self):
        """Passing DEFAULT's own component values returns a table with identical BDI."""
        perfil = _make_bdi_perfil()  # all values mirror DEFAULT
        result = resolver_componentes_bdi(DEFAULT_BDI_TABELA, perfil)
        assert abs(result.mao_obra.bdi_total - DEFAULT_BDI_TABELA.mao_obra.bdi_total) < 1e-6
        assert abs(result.material.bdi_total - DEFAULT_BDI_TABELA.material.bdi_total) < 1e-6

    def test_resolver_applies_lucro_override(self):
        """PerfilBdiProjeto with higher lucro on mao_obra increases its bdi_total."""
        base_mo = DEFAULT_BDI_TABELA.mao_obra.bdi_total
        # Increase MO lucro by 5 percentage points
        perfil = _make_bdi_perfil(mao_obra=DEFAULT_BDI_TABELA.mao_obra.l + 0.05)
        result = resolver_componentes_bdi(DEFAULT_BDI_TABELA, perfil)
        assert result.mao_obra.bdi_total > base_mo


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
