---
name: 06-resultado-financeiro-consolidacao
description: Use when computing the final financial result — applies the exact P21 evidence (price, costs, markup layers, gates over the P20 ledger) to a fresh Resultado; no float sale, cost, margin or BDI.
---

# Skill 06 — Consolidação Financeira

O resultado do projeto é só a evidência exata do P21 (preço, custos, camadas de markup e gates
sobre o ledger P20), aplicada a um `Resultado` novo. Não há venda, custo, margem, semáforo nem
BDI em ponto flutuante: os indiretos em float (N43), a resolução de BDI em float e
`tabela_bdi_efetiva` (N44) e o `PerfilBdiProjeto` em float (N45) saíram em #234.

## Quando ativar

Após `06-resultado-financeiro/_precificacao` ter calculado os preços unitários de catálogo (sem BDI).

## Inputs

O BDI do preço exato vem só da declaração exata do projeto (`bdi_projeto_exato`, N9.1) e das
camadas do P21. Um `bdi_perfil`/`perfil_bdi` em float informado é recusado com motivo e nunca
convertido.

## Depende de

- [`05-equipes-e-alocacao`](../../05-equipes-e-alocacao/SKILL.md) — `equipes_diretas` e o pool com testemunha P16
- [`_precificacao`](../_precificacao/SKILL.md) — `planejamento` (preço de catálogo sem BDI)

## Produz

- `resultado` — `financeiro_exato` (`AVALIADO`/`NAO_AVALIADO` com motivos) e, quando avaliado, `exato` com preço, custo total e participação do lucro no preço.
- `analises_nao_avaliadas` — vazio: as análises legadas foram reconstruídas em exato e são derivadas sob demanda (ABC N15, curva S N16, cubo N18, PE N24–N26, ponte N28).

## Ponte N1→N4 (ADR-039 → P23 N28, #226)

A Skill06 não calcula mais a ponte: `bridge_analysis` saiu do canônico. A ponte exata é derivada sob demanda (`application/scheduling/exact_bridge.py`) da visão N24 e da decomposição N25:

```
N1 = Σ C^cat_i                      (custo de catálogo; referência imutável, P23 N27)
N2 = N1 + estrutural                (tarifa + consumíveis contra o catálogo)
N3 = N2 + circunstancial            (jornada + calendário + clima + fechamento desta obra)
N4 = N3 + alocação = Σ C_i          (standby + mob/desmob do pool; custo exato)
```

O antigo delta de gestão (N4 − N3 com custo medido) exige execução realizada e não existe no plano.

## Próximas skills no pipeline

- [`09-relatorio-e-artefatos`](../../09-relatorio-e-artefatos/SKILL.md)
- [`07-diagnostico-criticidade`](../../07-diagnostico-criticidade/SKILL.md)
- [`08-replanejamento-e-cenarios`](../../08-replanejamento-e-cenarios) (assessor de replanejamento — sem SKILL.md próprio)
