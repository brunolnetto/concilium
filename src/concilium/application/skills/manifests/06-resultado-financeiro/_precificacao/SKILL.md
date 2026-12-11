---
name: 06-resultado-financeiro-precificacao
description: Use when building the physical planning record per EAP item (CPU, quantity, catalog productivity ρ_i and practicability β_i); no catalog price is computed here.
---

# Skill 06 — Registro físico do planejamento

Grava, por item da EAP, o registro físico do planejamento: item, CPU, quantitativo, a produtividade catalogada ρ_i e a praticabilidade β_i (P23 N53, #234). Não calcula preço: o preço unitário de catálogo em ponto flutuante (material, diesel, mão de obra, equipamentos e subtotal sem BDI) saiu. O custo de catálogo por item é só o envelope exato do P21 (N22), e o preço é só o do P21 (N9).

## Inputs

| Nome | Tipo | Origem | Obrigatório |
|------|------|--------|-------------|
| `eap[]` | array | Canônico | sim |
| `cpus[]` | array | snapshot do catálogo | sim |
| `produtividades[]` | array | snapshot do catálogo | sim |
| `cronograma` | objeto | Canônico (Skill 04) | não (sem ele, β_i = 1) |
| `planejamento_item_overrides` | objeto | inputs | não (override de preço é ignorado com aviso) |

## Produz

**Seção do canônico**: `planejamento` (um registro por item da EAP cuja CPU resolve e cuja produção referenciada existe).

- `item_id`, `cpu_id`, `quantitativo`
- `produtividade_catalogo` (ρ_i): `producao_horaria` da produção referenciada; 0 quando não positiva
- `beta_praticabilidade` (β_i, ADR-172): média de η_p ponderada por `num_equipes` nas semanas ativas do item; 1 sem cronograma, sem semanas ativas ou com ρ_i = 0

Canônicos antigos com `preco_unitario`, `subtotal`, `precificacao_via_fallback_composicao`, `bdi` ou `preco_unitario_com_bdi` são lidos sem esses campos.

## Validações

- `VAL-PLAN-PRECONDICAO` (ERRO): EAP vazia
- `VAL-EAP-01` (ERRO): CPU inexistente (CPUs com prefixo `CPU-` ganham CPU sintética, `VAL-CPU-SINTETICO`, AVISO)
- `VAL-PLAN-PROD-REF-01` / `-02` (ERRO): CPU sem `producao_id_ref` ou com referência inexistente
- `VAL-PLAN-PROD-HORARIO` (AVISO): produção com `producao_horaria` não positiva; ρ_i = 0
- `VAL-PLAN-OVR-IGNORADO` (AVISO): override `preco_unitario` ou `preco_unitario_com_bdi` do item, nunca aplicado

A presença do item no planejamento nunca depende de preço.

## Próximo estágio

-> [`_consolidacao`](../_consolidacao/SKILL.md)
