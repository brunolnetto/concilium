"""ADR-138 Fase 2 (MATERIAL): migração de BOM real de `composicao_itens` para
`Producao.composicao_padrao_equipe.materiais` (`MaterialEquipe`, ADR-030 D2).

Contexto: 30 CPUs de `mendeslobo` têm linhas `composicao_itens` MATERIAL com BOM
real (cimento, areia, brita, tubos, emulsão, pavers) que hoje são dead data —
`_resolve_preco_cat_item` (NEP-032 D1) é winner-take-all: como a Fonte 1
(bottom-up via `composicao_padrao_equipe`) já resolve MAO_OBRA/EQUIPAMENTO para
essas CPUs, a Fonte 2 (`composicao_itens`) nunca é consultada — nem mesmo para
MATERIAL. Resultado: `preco_cat["material"] == 0.0` silenciosamente para essas
30 CPUs, apesar de haver BOM real e completo no catálogo.

A migração converte cada linha `composicao_itens` MATERIAL dessas 30 CPUs em uma
entrada `MaterialEquipe` na `Producao` referenciada, via:

    consumo_por_hora = coeficiente × Producao.producao_horaria

`coeficiente` é quantidade por unidade de produto da CPU; `producao_horaria` (ρ) é
unidades de produto por hora; o produto é quantidade por hora — exatamente a
definição de `MaterialEquipe.consumo_por_hora`. Isso é *price-preserving por
construção*: a Fonte 1 calcula `Σ(consumo_por_hora × preco_insumo) / producao_horaria`;
substituindo a fórmula acima, isso se reduz a `Σ(coeficiente × preco_insumo)` —
exatamente o que a Fonte 2 (`_compute_preco_cat_from_cpu`) já calculava
diretamente a partir de `composicao_itens`. Ver ADR-138 (Fase 2) para o
levantamento completo e a lista das 30 CPUs.

Os 40 CPUs com o placeholder sintético `MA-AGIS-CPU-<codigo>` (preço = preço
legado da própria CPU, não material real) são deliberadamente EXCLUÍDOS desta
migração — ver ADR-138 Fase 2 / nota de exclusão.

Checagens físicas (#315, P23 N56: o calculador de PU em float que media o
"price-preserving" saiu; o catálogo é imutável e a garantia monetária da
migração já foi verificada quando ela foi aplicada):
  1. `TestFormulaFisica`: a fórmula do consumo por hora no exemplo do ADR
     (28 sacos/poço × 0,25 poço/h = 7,0 sacos/h) e a integridade referencial
     de um catálogo mínimo migrado.
  2. `TestMigracaoDados30Cpus`: no catálogo `mendeslobo` de verdade, a produção
     de cada uma das 30 CPUs carrega materiais migrados, com consumo por hora
     positivo e todas as referências resolvidas.
"""

from __future__ import annotations

import pytest

from concilium.application.catalog.composition_integrity import verificar_composicao
from concilium.application.runtime import Runtime

# As 30 CPUs cuja BOM de MATERIAL foi migrada de `composicao_itens` para
# `Producao.composicao_padrao_equipe.materiais` (ADR-138 Fase 2).
_CPUS_MIGRADAS: tuple[str, ...] = (
    "CPU-DIVER-ATI-063",
    "CPU-DIVER-ATI-064",
    "CPU-DIVER-ATI-069",
    "CPU-DIVER-ATI-071",
    "CPU-DIVER-ATI-072",
    "CPU-OBRAS-ATI-025",
    "CPU-OBRAS-ATI-026",
    "CPU-OBRAS-ATI-027",
    "CPU-OBRAS-ATI-028",
    "CPU-OBRAS-ATI-029",
    "CPU-OBRAS-ATI-030",
    "CPU-OBRAS-ATI-031",
    "CPU-OBRAS-ATI-032",
    "CPU-PAVIM-ATI-053",
    "CPU-PAVIM-ATI-054",
    "CPU-PAVIM-ATI-055",
    "CPU-PAVIM-ATI-056",
    "CPU-PAVIM-ATI-057",
    "CPU-PAVIM-ATI-058",
    "CPU-PAVIM-ATI-059",
    "CPU-PAVIM-ATI-061",
    "CPU-PAVIM-ATI-062",
    "CPU-PAVIM-PAV-BASE-BGTC",
    "CPU-SANEA-DREN-MAN-DN300",
    "CPU-SANEA-POCO-VISITA-PADRAO",
    "CPU-TERRA-ATI-019",
    "CPU-TERRA-ATI-020",
    "CPU-TERRA-ATI-022",
    "CPU-TERRA-ATI-023",
    "CPU-TERRA-ATI-024",
)


def _producao_da_cpu(catalogo: dict, cpu_id: str) -> dict:
    cpu = next(c for c in catalogo["cpus"] if c["codigo"] == cpu_id)
    prods = catalogo.get("produtividades") or catalogo.get("producoes") or []
    return next(p for p in prods if p.get("id") == cpu["producao_id_ref"])


class TestFormulaFisica:
    """consumo_por_hora = coeficiente × producao_horaria (exemplo do ADR-138)."""

    def test_consumo_por_hora_e_integridade_do_catalogo_migrado(self):
        coeficiente, producao_horaria = 28.0, 0.25
        consumo_por_hora = coeficiente * producao_horaria
        assert consumo_por_hora == pytest.approx(7.0)
        producao = {
            "id": "PROD-FORMULA",
            "producao_horaria": producao_horaria,
            "composicao_padrao_equipe": {
                "funcoes": [{"funcao_id": "MO-OFICIAL", "num_pessoas": 1}],
                "materiais": [{"insumo_id": "MA-CIMENTO-CPII-50KG", "consumo_por_hora": consumo_por_hora}],
            },
        }
        insumos = [{"codigo": "MO-OFICIAL"}, {"codigo": "MA-CIMENTO-CPII-50KG"}]
        assert verificar_composicao([producao], insumos)["ok"] is True
        assert verificar_composicao([producao], insumos[:1])["referencias_faltantes"] == [
            {"producao_id": "PROD-FORMULA", "faltantes": ["MA-CIMENTO-CPII-50KG"]}
        ]


class TestMigracaoDados30Cpus:
    """Sobre `config/catalogos/mendeslobo` (dado de produção, imutável)."""

    @pytest.fixture(scope="class")
    @classmethod
    def catalogo_mendeslobo(cls, config_root) -> dict:
        rt = Runtime(config_root)
        return rt.load_catalogo("mendeslobo")

    @pytest.mark.parametrize("cpu_id", _CPUS_MIGRADAS)
    def test_material_migrado_presente_e_resolvido(self, catalogo_mendeslobo, cpu_id):
        producao = _producao_da_cpu(catalogo_mendeslobo, cpu_id)
        materiais = (producao.get("composicao_padrao_equipe") or producao.get("equipe") or {}).get("materiais") or []
        assert materiais, f"{cpu_id}: produção sem materiais migrados"
        assert all(float(m.get("consumo_por_hora") or 0) > 0 for m in materiais)
        resultado = verificar_composicao([producao], catalogo_mendeslobo.get("insumos", []))
        assert resultado["referencias_faltantes"] == [], resultado

    def test_agis_placeholder_cpus_permanecem_intocadas(self, catalogo_mendeslobo):
        """CPU-DREN-CORPO-BTCC-100 (placeholder MA-AGIS-CPU-*) NÃO é migrada — fora de escopo."""
        cpu = next(c for c in catalogo_mendeslobo["cpus"] if c["codigo"] == "CPU-DREN-CORPO-BTCC-100")
        mat_rows = [ci for ci in cpu.get("composicao_itens", []) if ci.get("categoria_custo") == "MATERIAL"]
        assert mat_rows, "CPU-DREN-CORPO-BTCC-100 deveria manter sua linha MATERIAL (placeholder AGIS) intocada"
        assert all(str(m["insumo_id"]).startswith("MA-AGIS-CPU-") for m in mat_rows)
