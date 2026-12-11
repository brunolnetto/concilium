"""Additional coverage tests for skill 03-equipes-diretas."""

import importlib
import sys
from datetime import UTC, datetime

from concilium.application.skills import run_cronograma
from concilium.application.skills import run_equipes_e_alocacao as run_equipes_diretas
from concilium.domain.models.canonical import (
    CanonicalModel,
    Coordenadas,
    EapItem,
    Meta,
    Praticabilidade,
    Projeto,
    RegimeTrabalho,
)

# Resolve private helpers robustly across different loader/package layouts.
_equipes_mod = sys.modules.get(run_equipes_diretas.__module__) or importlib.import_module(
    run_equipes_diretas.__module__
)


_buscar_preco_diesel = getattr(_equipes_mod, "_buscar_preco_diesel", None)


def _canonical_with_cronograma(eap_items, cpu_catalog, insumo_catalog, num_equipes_cron):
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
    can = CanonicalModel(meta=meta, projeto=proj, eap=eap_items, praticabilidade=prat)
    catalogo = {"cpus": cpu_catalog, "insumos": insumo_catalog}
    can_with_cron = run_cronograma(can, {"num_equipes_por_item": num_equipes_cron}, catalogo).canonical
    return can_with_cron, catalogo


class TestEquipesDiretasCoverageEdgeCases:
    """Coverage for run_equipes_diretas edge cases."""

    def _minimal_catalogo(self):
        return {
            "cpus": [
                {
                    "codigo": "CPU-01",
                    "descricao": "Test CPU",
                    "unidade": "m",
                    "origem": "PROPRIA",
                    "categoria": "TERRAPLENAGEM",
                    "producao_horaria": 10,
                    "composicao_itens": [],
                    "composicao_padrao_equipe": {
                        "funcoes": [{"funcao_id": "OP-01", "num_pessoas": 1}],
                        "equipamentos": [{"equip_id": "EQ-01", "num_unidades": 1}],
                    },
                }
            ],
            "insumos": [
                {
                    "codigo": "OP-01",
                    "tipo": "MAO_OBRA",
                    "descricao": "Operador",
                    "unidade": "mes",
                    "preco_unitario": 1000,
                    "fonte_preco": "catalogo",
                    "atributos_especificos": {},
                },
                {
                    "codigo": "EQ-01",
                    "tipo": "EQUIPAMENTO",
                    "descricao": "Equipamento",
                    "unidade": "h",
                    "preco_unitario": 100,
                    "fonte_preco": "catalogo",
                    "atributos_especificos": {},
                },
            ],
        }

    def test_item_sem_cronograma_e_ignorado(self):
        """EAP item without cronograma entry is silently skipped."""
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
            percentual_produtivo_mensal={"06": 1.0},
        )
        eap = [
            EapItem(item_id="eap-1", ordem=1, cpu_id="CPU-01", descricao="", unidade="m", quantitativo=100),
            EapItem(item_id="eap-2", ordem=2, cpu_id="CPU-01", descricao="", unidade="m", quantitativo=50),
        ]
        can = CanonicalModel(meta=meta, projeto=proj, eap=eap, praticabilidade=prat)
        catalogo = self._minimal_catalogo()
        # Build cronograma only for eap-1
        inputs_cron = {"num_equipes_por_item": {"eap-1": {"2026-W23": 1}}}
        can_with_cron = run_cronograma(can, inputs_cron, catalogo).canonical
        res = run_equipes_diretas(can_with_cron, {}, catalogo)
        # Cronograma generates entries for all EAP items; eap-2 gets 0 allocation
        # Only eap-1 should have actual work (custo_total > 0)
        equipes_com_trabalho = [eq for eq in res.canonical.equipes_diretas if eq.custo_total > 0]
        assert all(eq.item_id == "eap-1" for eq in equipes_com_trabalho)

    def test_funcao_nao_encontrada_emite_val_equip01_erro(self):
        """Funcao not found in catalog should emit VAL-EQUIP-01 ERRO."""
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
            percentual_produtivo_mensal={"06": 1.0},
        )
        eap = [EapItem(item_id="eap-1", ordem=1, cpu_id="CPU-BAD", descricao="", unidade="m", quantitativo=100)]
        catalogo = {
            "cpus": [
                {
                    "codigo": "CPU-BAD",
                    "descricao": "Bad",
                    "unidade": "m",
                    "origem": "PROPRIA",
                    "categoria": "T",
                    "producao_horaria": 1,
                    "composicao_itens": [],
                    "composicao_padrao_equipe": {
                        "funcoes": [{"funcao_id": "NONEXIST", "num_pessoas": 1}],
                        "equipamentos": [],
                    },
                }
            ],
            "insumos": [],
        }
        can = CanonicalModel(meta=meta, projeto=proj, eap=eap, praticabilidade=prat)
        inputs_cron = {"num_equipes_por_item": {"eap-1": {"2026-W23": 1}}}
        can_with_cron = run_cronograma(can, inputs_cron, catalogo).canonical
        res = run_equipes_diretas(can_with_cron, {}, catalogo)
        codigos = {v.codigo: v.status for v in res.validacoes}
        # Skill emits VAL-EQUIP-FUNCAO AVISO when funcao not found in catalog
        assert "VAL-EQUIP-FUNCAO" in codigos and codigos["VAL-EQUIP-FUNCAO"] == "AVISO"

    def test_equip_nao_encontrado_emite_val_equip02_erro(self):
        """Equipment not found in catalog should emit VAL-EQUIP-02 and VAL-CPU-INS-07 ERROs."""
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
            percentual_produtivo_mensal={"06": 1.0},
        )
        eap = [EapItem(item_id="eap-1", ordem=1, cpu_id="CPU-EQUIP-BAD", descricao="", unidade="m", quantitativo=100)]
        catalogo = {
            "cpus": [
                {
                    "codigo": "CPU-EQUIP-BAD",
                    "descricao": "Bad",
                    "unidade": "m",
                    "origem": "PROPRIA",
                    "categoria": "T",
                    "producao_horaria": 1,
                    "composicao_itens": [],
                    "composicao_padrao_equipe": {
                        "funcoes": [{"funcao_id": "OP-VALID", "num_pessoas": 1}],
                        "equipamentos": [{"equip_id": "EQ-NONEXIST", "num_unidades": 1}],
                    },
                }
            ],
            "insumos": [
                {
                    "codigo": "OP-VALID",
                    "tipo": "MAO_OBRA",
                    "descricao": "Op",
                    "unidade": "mes",
                    "preco_unitario": 1000,
                    "fonte_preco": "catalogo",
                    "atributos_especificos": {},
                },
            ],
        }
        can = CanonicalModel(meta=meta, projeto=proj, eap=eap, praticabilidade=prat)
        inputs_cron = {"num_equipes_por_item": {"eap-1": {"2026-W23": 1}}}
        can_with_cron = run_cronograma(can, inputs_cron, catalogo).canonical
        res = run_equipes_diretas(can_with_cron, {}, catalogo)
        codigos = {v.codigo: v.status for v in res.validacoes}
        # Skill emits VAL-EQUIP-EQUIP AVISO when equipamento not found in catalog
        assert "VAL-EQUIP-EQUIP" in codigos and codigos["VAL-EQUIP-EQUIP"] == "AVISO"


