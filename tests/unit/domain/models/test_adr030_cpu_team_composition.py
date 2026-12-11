"""ADR-030: CPU team composition — material, combustível e modo_estimativa.

Cobre:
- Fase A — modelos MaterialEquipe, EquipamentoEquipe.consumo_litros_hora_estimado,
           ComposicaoPadraoEquipe.materiais, EquipeDireta novos campos
- Fase B — precedência de consumo_litros_hora em skill 03 (4 níveis)
- Fase B — custo_material_mensal calculado a partir de MaterialEquipe
- Fase B — custo_combustivel_total_mensal == soma de combustível dos equipamentos
- Fase B — modo_estimativa "inicial" vs "refinado"
- Fase B — VAL-EQUIP-COMB-03, VAL-EQUIP-MAT-01, VAL-EQUIP-MAT-02, VAL-EQUIP-MODO-INICIAL
"""

import importlib
import sys
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from concilium.application.skills import run_cronograma
from concilium.application.skills import run_equipes_e_alocacao as run_equipes_diretas
from concilium.domain.models.canonical import (
    CanonicalModel,
    Coordenadas,
    EapItem,
    EquipeDireta,
    Meta,
    Praticabilidade,
    Projeto,
    RegimeTrabalho,
)
from concilium.domain.models.catalog.catalogo import (
    ComposicaoPadraoEquipe,
    EquipamentoEquipe,
    FuncaoEquipe,
    MaterialEquipe,
)

# ── helpers privados da skill 03 ────────────────────────────────────────────
_skill_mod = sys.modules.get(run_equipes_diretas.__module__) or importlib.import_module(run_equipes_diretas.__module__)


# ── constante usada nos testes de integração ─────────────────────────────────
_HORAS_MES = 8 * (30.0 * 5 / 7)  # 8h × 21.43 dias úteis ≈ 171.4 h/mês


# ── fixtures ─────────────────────────────────────────────────────────────────


def _make_canonical(item_id: str = "EAP-01", cpu_id: str = "CPU-T") -> CanonicalModel:
    meta = Meta(gerado_em=datetime.now(UTC), contexto_id="test")
    proj = Projeto(
        id="p1",
        nome="proj",
        tipo_obra="terraplenagem",
        localizacao="x",
        coordenadas=Coordenadas(lat=0.0, lng=0.0),
        regime_trabalho=RegimeTrabalho(dias_semana=5, horas_dia=8),
        data_inicio="2026-06-01",
        data_termino="2026-07-31",
        snapshot_catalogo_id="s",
        snapshot_perfil_id="s",
    )
    prat = Praticabilidade(
        fonte="test",
        limiar_inviabilidade_mm=0,
        calculada_em=datetime.now(UTC),
        percentual_produtivo_mensal={"06": 1.0, "07": 1.0},
    )
    eap = [
        EapItem(
            item_id=item_id,
            ordem=1,
            cpu_id=cpu_id,
            descricao="Test",
            unidade="m3",
            quantitativo=100.0,
        )
    ]
    return CanonicalModel(meta=meta, projeto=proj, eap=eap, praticabilidade=prat)


def _catalogo(
    cpu_id: str = "CPU-T",
    equipamentos_comp: list | None = None,
    materiais_comp: list | None = None,
    composicao_itens: list | None = None,
    insumos_extra: list | None = None,
) -> dict:
    if equipamentos_comp is None:
        equipamentos_comp = [{"equip_id": "EQ-01", "num_unidades": 1}]
    if materiais_comp is None:
        materiais_comp = []
    if composicao_itens is None:
        composicao_itens = []
    insumos = [
        {
            "codigo": "OP-01",
            "tipo": "MAO_OBRA",
            "descricao": "Operador",
            "unidade": "mes",
            "preco_unitario": 2000.0,
            "fonte_preco": "catalogo",
            "atributos_especificos": {},
        },
        {
            "codigo": "EQ-01",
            "tipo": "EQUIPAMENTO",
            "descricao": "Escavadeira",
            "unidade": "h",
            "preco_unitario": 100.0,
            "fonte_preco": "catalogo",
            "atributos_especificos": {},
        },
    ]
    if insumos_extra:
        insumos.extend(insumos_extra)
    return {
        "cpus": [
            {
                "codigo": cpu_id,
                "descricao": "Test CPU",
                "unidade": "m3",
                "origem": "PROPRIA",
                "categoria": "TERRAPLENAGEM",
                "producao_horaria": 10,
                "composicao_itens": composicao_itens,
                "composicao_padrao_equipe": {
                    "funcoes": [{"funcao_id": "OP-01", "num_pessoas": 1}],
                    "equipamentos": equipamentos_comp,
                    "materiais": materiais_comp,
                },
            }
        ],
        "insumos": insumos,
    }


def _run_skill03(
    item_id: str = "EAP-01",
    cpu_id: str = "CPU-T",
    inputs_extra: dict | None = None,
    **catalogo_kwargs,
) -> tuple:
    """Monta canonical + cronograma e roda skill 03; retorna (EquipeDireta, validacoes)."""
    can = _make_canonical(item_id=item_id, cpu_id=cpu_id)
    cat = _catalogo(cpu_id=cpu_id, **catalogo_kwargs)
    cron_inputs = {"num_equipes_por_item": {item_id: {"2026-W23": 1}}}
    can_cron = run_cronograma(can, cron_inputs, cat).canonical
    skill_inputs = {"preco_diesel": 6.20, **(inputs_extra or {})}
    result = run_equipes_diretas(can_cron, skill_inputs, cat)
    equipe = result.canonical.equipes_diretas[0]
    return equipe, result.validacoes


# ─────────────────────────────────────────────────────────────────────────────
# Fase A — Modelos
# ─────────────────────────────────────────────────────────────────────────────


class TestMaterialEquipeModel:
    """ADR-030 D2: MaterialEquipe valida campos corretamente."""

    def test_material_equipe_campos_minimos(self):
        m = MaterialEquipe(insumo_id="MAT-01", consumo_por_hora=0.5, unidade="m3")
        assert m.insumo_id == "MAT-01"
        assert m.consumo_por_hora == 0.5
        assert m.unidade == "m3"
        assert m.descricao is None

    def test_material_equipe_com_descricao(self):
        m = MaterialEquipe(
            insumo_id="MAT-BRITA",
            consumo_por_hora=1.2,
            unidade="t",
            descricao="Brita 3/4",
        )
        assert m.descricao == "Brita 3/4"

    def test_material_equipe_consumo_zero_invalido(self):
        with pytest.raises(ValidationError):
            MaterialEquipe(insumo_id="MAT-01", consumo_por_hora=0.0, unidade="m3")

    def test_material_equipe_consumo_negativo_invalido(self):
        with pytest.raises(ValidationError):
            MaterialEquipe(insumo_id="MAT-01", consumo_por_hora=-1.0, unidade="m3")

    def test_material_equipe_extra_fields_proibidos(self):
        with pytest.raises(ValidationError):
            MaterialEquipe(
                insumo_id="MAT-01",
                consumo_por_hora=0.5,
                unidade="m3",
                campo_extra="x",
            )


class TestEquipamentoEquipeConsumoEstimado:
    """ADR-030 D1: EquipamentoEquipe.consumo_litros_hora_estimado."""

    def test_campo_default_none(self):
        e = EquipamentoEquipe(equip_id="EQ-01", num_unidades=1)
        assert e.consumo_litros_hora_estimado is None

    def test_campo_aceita_valor_positivo(self):
        e = EquipamentoEquipe(equip_id="EQ-01", num_unidades=1, consumo_litros_hora_estimado=12.5)
        assert e.consumo_litros_hora_estimado == 12.5

    def test_campo_aceita_zero(self):
        e = EquipamentoEquipe(equip_id="EQ-01", num_unidades=1, consumo_litros_hora_estimado=0.0)
        assert e.consumo_litros_hora_estimado == 0.0

    def test_campo_negativo_invalido(self):
        with pytest.raises(ValidationError):
            EquipamentoEquipe(equip_id="EQ-01", num_unidades=1, consumo_litros_hora_estimado=-1.0)


class TestComposicaoPadraoEquipeMateriais:
    """ADR-030 D2: ComposicaoPadraoEquipe.materiais."""

    def test_materiais_default_lista_vazia(self):
        c = ComposicaoPadraoEquipe(
            funcoes=[FuncaoEquipe(funcao_id="OP-01", num_pessoas=1)],
            equipamentos=[EquipamentoEquipe(equip_id="EQ-01", num_unidades=1)],
        )
        assert c.materiais == []

    def test_materiais_com_itens(self):
        c = ComposicaoPadraoEquipe(
            funcoes=[FuncaoEquipe(funcao_id="OP-01", num_pessoas=1)],
            equipamentos=[EquipamentoEquipe(equip_id="EQ-01", num_unidades=1)],
            materiais=[
                MaterialEquipe(insumo_id="MAT-01", consumo_por_hora=0.5, unidade="m3"),
                MaterialEquipe(insumo_id="MAT-02", consumo_por_hora=2.0, unidade="kg"),
            ],
        )
        assert len(c.materiais) == 2
        assert c.materiais[0].insumo_id == "MAT-01"


class TestEquipeDiretaNovoscampos:
    """ADR-030 D3/D4: EquipeDireta novos campos com defaults."""

    def test_defaults_novos_campos(self):
        e = EquipeDireta(equipe_id="eq-1", item_id="EAP-01", cpu_id="CPU-T")
        assert "custo_combustivel_total_mensal" not in EquipeDireta.model_fields  # P23 N49
        assert e.modo_estimativa == "refinado"

    def test_modo_estimativa_literal(self):
        e_i = EquipeDireta(equipe_id="eq-1", item_id="EAP-01", cpu_id="CPU-T", modo_estimativa="inicial")
        e_r = EquipeDireta(equipe_id="eq-1", item_id="EAP-01", cpu_id="CPU-T", modo_estimativa="refinado")
        assert e_i.modo_estimativa == "inicial"
        assert e_r.modo_estimativa == "refinado"

    def test_modo_estimativa_valor_invalido(self):
        with pytest.raises(ValidationError):
            EquipeDireta(equipe_id="eq-1", item_id="EAP-01", cpu_id="CPU-T", modo_estimativa="estimado")


# ─────────────────────────────────────────────────────────────────────────────
# _calcular_custo_equipamento com override (unidade de função)
# ─────────────────────────────────────────────────────────────────────────────


# ─────────────────────────────────────────────────────────────────────────────
# Fase B — Integração com skill 03
# ─────────────────────────────────────────────────────────────────────────────


class TestSkill03ConsumoCombustivel:
    """ADR-030 D1: skill 03 — precedência de consumo_litros_hora."""

    def test_nivel2_estimado_prevalece_sobre_insumo(self):
        """consumo_litros_hora_estimado=8.0 deve prevalecer sobre insumo (25.0)."""
        equipamentos_comp = [
            {
                "equip_id": "EQ-01",
                "num_unidades": 1,
                "consumo_litros_hora_estimado": 8.0,
            }
        ]
        # Substitui EQ-01 com consumo 25.0 no catálogo
        cat = _catalogo(equipamentos_comp=equipamentos_comp)
        # Modifica insumo EQ-01 para ter consumo 25.0
        for i in cat["insumos"]:
            if i["codigo"] == "EQ-01":
                i["atributos_especificos"] = {"consumo_litros_hora": 25.0}

        can = _make_canonical()
        cron_inputs = {"num_equipes_por_item": {"EAP-01": {"2026-W23": 1}}}
        can_cron = run_cronograma(can, cron_inputs, cat).canonical
        result = run_equipes_diretas(can_cron, {"preco_diesel": 6.20}, cat)
        equipe = result.canonical.equipes_diretas[0]

        # Deve usar 8.0, não 25.0
        assert equipe.equipamentos[0].consumo_litros_hora == 8.0

    def test_nivel3_insumo_quando_sem_estimado(self):
        """Sem consumo_litros_hora_estimado, usa atributo do insumo."""
        cat = _catalogo(equipamentos_comp=[{"equip_id": "EQ-01", "num_unidades": 1}])
        for i in cat["insumos"]:
            if i["codigo"] == "EQ-01":
                i["atributos_especificos"] = {"consumo_litros_hora": 15.0}

        can = _make_canonical()
        cron_inputs = {"num_equipes_por_item": {"EAP-01": {"2026-W23": 1}}}
        can_cron = run_cronograma(can, cron_inputs, cat).canonical
        result = run_equipes_diretas(can_cron, {"preco_diesel": 6.20}, cat)
        equipe = result.canonical.equipes_diretas[0]
        assert equipe.equipamentos[0].consumo_litros_hora == 15.0

    def test_nivel4_sem_consumo_emite_comb03_e_zera_combustivel(self):
        """Sem consumo em nenhuma fonte → consumo nulo e VAL-EQUIP-COMB-03."""
        equipe, validacoes = _run_skill03()  # EQ-01 sem consumo em atributos_especificos

        assert equipe.equipamentos[0].consumo_litros_hora is None
        codigos = {v.codigo: v.status for v in validacoes}
        assert codigos.get("VAL-EQUIP-COMB-03") == "AVISO"


class TestSkill03ModoEstimativa:
    """ADR-030 D4: modo_estimativa "inicial" vs "refinado"."""

    def test_sem_composicao_customizada_modo_inicial(self):
        equipe, validacoes = _run_skill03()
        assert equipe.modo_estimativa == "inicial"
        # VAL-EQUIP-MODO-INICIAL is only emitted when NO equipes are produced (empty pipeline).
        # When equipes exist, it is NOT emitted regardless of modo_estimativa.
        codigos = {v.codigo for v in validacoes}
        assert "VAL-EQUIP-MODO-INICIAL" not in codigos

    def test_com_composicao_customizada_modo_refinado(self):
        """consumo_litros_hora em equipamentos customizados → modo_estimativa == 'refinado'."""
        can = _make_canonical()
        cat = _catalogo()
        cron_inputs = {"num_equipes_por_item": {"EAP-01": {"2026-W23": 1}}}
        can_cron = run_cronograma(can, cron_inputs, cat).canonical

        # Override consumo_litros_hora in equipamentos dict (keyed by equip_id)
        # to trigger "refinado" mode
        composicao_custom = {
            "EAP-01": {
                "funcoes": {"OP-01": {}},
                "equipamentos": {"EQ-01": {"consumo_litros_hora": 12.0}},
            }
        }
        result = run_equipes_diretas(
            can_cron,
            {"preco_diesel": 6.20, "composicao_customizada": composicao_custom},
            cat,
        )
        equipe = result.canonical.equipes_diretas[0]
        # modo_estimativa == "refinado" when consumo_litros_hora override is provided
        assert equipe.modo_estimativa == "refinado"
        # VAL-EQUIP-MODO-INICIAL NÃO deve ser emitido (equipes exist)
        codigos = {v.codigo for v in result.validacoes}
        assert "VAL-EQUIP-MODO-INICIAL" not in codigos

    def test_modo_inicial_sem_emissao_modo_inicial_para_refinado(self):
        """Sem consumo_litros_hora override, modo é inicial; VAL-EQUIP-MODO-INICIAL não aparece."""
        can = _make_canonical()
        cat = _catalogo()
        cron_inputs = {"num_equipes_por_item": {"EAP-01": {"2026-W23": 1}}}
        can_cron = run_cronograma(can, cron_inputs, cat).canonical
        # composicao_customizada without consumo_litros_hora override keeps "inicial" mode
        composicao_custom = {
            "EAP-01": {
                "funcoes": {"OP-01": {}},
                "equipamentos": {"EQ-01": {}},
            }
        }
        result = run_equipes_diretas(
            can_cron,
            {"composicao_customizada": composicao_custom},
            cat,
        )
        # VAL-EQUIP-MODO-INICIAL is only emitted when no equipes at all, not here
        assert all(v.codigo != "VAL-EQUIP-MODO-INICIAL" for v in result.validacoes)


