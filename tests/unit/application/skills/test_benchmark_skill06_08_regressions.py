from __future__ import annotations

from datetime import UTC, datetime

from concilium.application.skills import load_skill_stage

# NEP-041 F4: estágios da skill unificada 06-resultado-financeiro
run_precificacao_unitaria = load_skill_stage("06-resultado-financeiro", "_precificacao", "run_precificacao_unitaria")
run_consolidacao_financeira = load_skill_stage(
    "06-resultado-financeiro", "_consolidacao", "run_consolidacao_financeira"
)
from concilium.domain.models.canonical import (  # noqa: E402
    CanonicalModel,
    Coordenadas,
    EapItem,
    EquipamentoEquipeDireta,
    EquipeDireta,
    FuncaoEquipeDireta,
    Meta,
    Planejamento,
    Projeto,
    RegimeTrabalho,
)


def _base_canonical() -> CanonicalModel:
    meta = Meta(gerado_em=datetime.now(UTC), contexto_id="test")
    projeto = Projeto(
        id="p1",
        nome="Projeto Teste",
        tipo_obra="terraplenagem",
        localizacao="BR",
        coordenadas=Coordenadas(lat=0, lng=0),
        regime_trabalho=RegimeTrabalho(dias_semana=6, horas_dia=8),
        data_inicio="2026-01-01",
        data_termino="2026-12-31",
        snapshot_catalogo_id="cat",
        snapshot_perfil_id="perf",
    )

    eap = [EapItem(item_id="i1", ordem=1, cpu_id="CPU-X", descricao="Item", unidade="m3", quantitativo=100.0)]
    equipe = EquipeDireta(
        equipe_id="eq1",
        item_id="i1",
        cpu_id="CPU-X",
        nome="Equipe X",
        num_equipes_base=1,
        funcoes=[FuncaoEquipeDireta(funcao_id="F1", num_pessoas=1)],
        equipamentos=[EquipamentoEquipeDireta(equip_id="E1", num_unidades=1)],
        custo_mao_obra_mensal=5000.0,
        custo_equipamentos_mensal=5000.0,
        custo_combustivel_total_mensal=5000.0,
        custo_fixo_mensal=10000.0,
        permanencia_meses=1.0,
        custo_total=30000.0,
    )

    return CanonicalModel(meta=meta, projeto=projeto, eap=eap, equipes_diretas=[equipe])


def _catalogo_minimo() -> dict:
    return {
        "cpus": [
            {
                "codigo": "CPU-X",
                "descricao": "CPU teste",
                "unidade": "m3",
                "origem": "REFERENCIA",
                "categoria": "TERRAPLENAGEM",
                "producao_id_ref": "P-1",
                "composicao_itens": [
                    {
                        "insumo_id": "INS-1",
                        "categoria_custo": "MATERIAL",
                        "coeficiente": 1.0,
                        "unidade": "m3",
                    },
                    # ADR-138: fallback (Fonte 2) agora falha alto se MAO_OBRA/EQUIPAMENTO
                    # estiverem totalmente ausentes de composicao_itens. Este teste exercita
                    # a hierarquia Fonte 1 × Fonte 2, não o gap de MO/EQ (ver
                    # test_adr138_composicao_itens_mo_eq_fallback.py) — mantém as duas
                    # categorias presentes com preço zero para preservar o total=1000 esperado.
                    {
                        "insumo_id": "INS-MO",
                        "categoria_custo": "MAO_OBRA",
                        "coeficiente": 1.0,
                        "unidade": "un",
                    },
                    {
                        "insumo_id": "INS-EQ",
                        "categoria_custo": "EQUIPAMENTO",
                        "coeficiente": 1.0,
                        "unidade": "un",
                    },
                ],
            }
        ],
        "insumos": [
            {
                "codigo": "INS-1",
                "unidade": "m3",
                "preco_unitario": 10.0,
            },
            {
                "codigo": "INS-MO",
                "unidade": "un",
                "preco_unitario": 0.0,
            },
            {
                "codigo": "INS-EQ",
                "unidade": "un",
                "preco_unitario": 0.0,
            },
        ],
        "produtividades": [{"id": "P-1", "producao_horaria": 1.0}],
    }


def test_skill08_does_not_raise_when_ponto_equilibrio_has_no_custo_realizado():
    canonical = _base_canonical()

    # Preços calibrados para frentes_nec ≤ 1.25 (equipe.custo_total=30k, com_bdi=27k):
    # frentes_nec = custo_operacional_real / custo_venda = 30000/27000 = 1.11 — sem VAL-FRENTES ERRO.
    # delta_op = custo_venda - custo_operacional_real = 27k - 30k = -3k → dispara VAL-PE-PARTICAO AVISO.
    planejamento = Planejamento(
        item_id="i1",
        cpu_id="CPU-X",
        quantitativo=100.0,
    )
    can = canonical.model_copy(update={"planejamento": [planejamento]})
    perfil = {
        "limiar_ponto_equilibrio": 0.05,
        "faixa_margem_alvo": {"min": 0.08, "max": 0.10},
        "faixa_margem_aceitavel": {"min": 0.06, "max": 0.12},
    }

    result = run_consolidacao_financeira(can, {}, perfil)

    assert not result.has_errors
    # #223: a Skill06 não calcula mais o PE legado — nem o PE nem sua validação de partição.
    # #257 (P23 N24): o PE por item é derivado sob demanda; não é campo nem bloco não avaliado.
    assert "ponto_equilibrio" not in result.canonical.model_dump()
    assert not any(v.codigo == "VAL-PONTO-EQUILIBRIO-PARTICAO" for v in result.validacoes)
    assert "ponto_equilibrio" not in result.canonical.analises_nao_avaliadas
