# Visão financeira exata (#206, W3-A)

Custo, preço e margem exibidos ao usuário vêm **somente** dos ledgers exatos
(P16 → P18 → P20 → P21, certificados por P23). Uma única função de leitura
transforma o canônico nessa visão; resumo de execução, UI, MCP, CLI e deltas
de versão leem dela e de nenhum outro lugar.

Módulo: `src/concilium/application/scheduling/exact_financial_view.py`
Norma: `docs/product/5-specifications/formulario_longo/P23_CERTIFICACAO_E_CUSTO_EXATO.md` (N8–N10).
Nenhuma fórmula normativa muda aqui: a visão só lê o que o P21 já grava.

## Regras

1. A visão lê `resultado.pricing_diagnostics`, `resultado.pricing_gates`,
   `resultado.markup_layers`, as testemunhas P16 dos contratos de pool e o
   registro P18 (estes dois só para explicar um "não avaliado"), e o
   certificado P23 quando fornecido.
2. **Nunca** lê `resultado.venda`, `resultado.custo`, `resultado_financeiro`,
   `margem_pct` nem `status_margem`. Um canônico com campos legados absurdos
   (ou ausentes) produz a mesma visão — há teste para isso.
3. Valores são textos racionais exatos (`"159/5"`). Float só como aproximação
   de exibição (`display_float`, `format_money`, `format_percent`), derivado na
   borda de apresentação e nunca usado em decisão.
4. Não existe semáforo de margem nem "margem" `(P − C)/P`. O produto modela
   camadas de markup; o mínimo é um critério sobre a participação da camada de
   lucro no preço (`profit_layer_share` × `minimum_profit_margin`).
5. Falha fechada: evidência incompleta ou inexata (float onde deveria haver
   racional, camadas ausentes) ⇒ `NAO_AVALIADO`, sem número algum.

## Contrato — `build_exact_financial_view(canonical, certificate=None)`

Aceita o modelo canônico ou o JSON do canônico. Retorna um dict serializável
(`schema = concilium.exact-financial-view.v1`).

| chave | conteúdo |
|---|---|
| `status` | `AVALIADO` ou `NAO_AVALIADO` |
| `reasons` | lista de `{code, message, action, detail}`; vazia quando avaliado |
| `certificate` | `None` ou `{status, decision, effective_decision, recorded_decision, project_go, scope, reasons, gates[{gate_id, status, reason}]}`; `decision` só é `GO` com `project_go is True`, `status == CURRENT` e `effective_decision == GO` |

Somente quando `AVALIADO` (um "não avaliado" tem apenas as quatro chaves `schema`, `status`, `reasons`, `certificate`):

| chave | origem |
|---|---|
| `currency` | `pricing_diagnostics.currency` |
| `cost.{total,direct,indirect}` | `pricing_diagnostics.{total_cost,direct_cost,indirect_cost}` |
| `price` | `pricing_diagnostics.operational_price` |
| `layers.{cost,overhead,profit,taxes,price}` | `markup_layers.total` |
| `by_category[MO,EQ,MAT,COMB,IND].{cost,overhead,profit,taxes,price}` | `markup_layers.by_category` |
| `profit_layer_share`, `minimum_profit_margin` | `pricing_gates` |
| `catalog_benchmark`, `bdi_on_catalog` | `pricing_diagnostics.{catalog_benchmark,implied_bdi_on_catalog}` |
| `cost_ratio_vs_catalog` | `pricing_diagnostics.cost_ratio_vs_catalog` (custo total ÷ catálogo; critério de campanha, #221) |
| `regulatory_bdi_rate`, `regulatory_bdi_floor` | `pricing_gates` (BDI sobre a base regulatória e piso agregado ponderado) |
| `bdi_rate_by_category`, `bdi_floor_by_category`, `categories_below_floor` | `pricing_diagnostics.bdi_rate_*`, `markup_layers.{bdi_floor_by_category,bdi_below_category_floor}` |
| `site_indirects.{scope_status,cost,source,reference_id}` | `pricing_diagnostics.site_indirects_*` (N10; `cost` é `null` em `NO_SITE_INDIRECTS`) |
| `gates.{status,regulatory_status,profitability_status,certification_intent,reasons[]}` | `pricing_gates` |

`pricing_diagnostics.realized_margin` e `profit_amount` (ambos `P − C`) não entram na visão.

### Motivos de "não avaliado"

Derivados apenas do que o canônico registra, em ordem determinística:

| `code` | derivado de |
|---|---|
| `SEM_CANONICO`, `RESULTADO_AUSENTE` | canônico/`resultado` ausente |
| `SEM_CONTRATOS_DE_POOL` | `contratos_recurso` vazio (N8) |
| `CONTRATO_SEM_TESTEMUNHA_P16` | contratos sem `p16_global_assignment` (N8); `detail` lista os ids; `action` nomeia, por tipo de recurso, o termo declarado em falta gravado em `p16_contrato_desconhecido` (N11.1, #224), ou a causa de catálogo |
| `CONSUMO_P18_AUSENTE` | pool testemunhado, mas `p18_consumption_preview` ausente |
| `ESCOPO_INDIRETOS_CANTEIRO` | `pricing_diagnostics.reason` cita o escopo de indiretos de canteiro (N10) |
| `BDI_PROJETO_NAO_EXATO` | `reason` cita `bdi_projeto_exato` / ponto flutuante (N9.1) |
| `CAMADAS_MARKUP_NAO_DECLARADAS` | `reason` cita as camadas de markup (N9) |
| `LEDGERS_EXATOS_DESATIVADOS` | `reason` cita `p18_consumption_preview_enabled` |
| `P21_NAO_AVALIADO` | qualquer outro `reason` registrado (mostrado literalmente em `detail`) |
| `DECLARACAO_PRECO_AUSENTE` | `reason` genérico "missing p21_pricing_evidence" quando há causa estrutural acima |
| `MOTIVO_NAO_REGISTRADO` | `reason` genérico sem causa estrutural, ou nenhum diagnóstico registrado |
| `EVIDENCIA_EXATA_INCOMPLETA` | diagnóstico presente, mas sem racionais/camadas/gates completos |

O texto registrado pelo P21 é sempre preservado em `detail`; a classificação só acrescenta a norma e a ação corretiva.

**Causa persistida.** Quando a Skill 06 não consegue montar a declaração de preço
(termos faltantes de `precificacao_exata`, perfil de BDI do projeto só em ponto
flutuante, declaração de projeto indisponível), a causa é gravada em
`pricing_diagnostics.reason` — não apenas como aviso da execução — e a vista a
mostra literalmente com a ação corretiva (`TERMOS_DE_PRECO_DO_PERFIL`,
`BDI_PROJETO_NAO_EXATO`). Quando a Skill 06 falha fechada por falta de testemunha
P16 e não registra resultado, a vista lista primeiro os contratos sem testemunha
(`CONTRATO_SEM_TESTEMUNHA_P16`) e depois o resultado ausente.

**Lacuna conhecida.** `VAL-P16-CONTRATO-DESCONHECIDO` (qual termo contratual faltou
ou estava inexato em cada tipo de recurso) não é persistido: a vista diz quais
contratos não têm testemunha e que os termos contratuais devem ser declarados
(N8), mas o campo específico só aparece nos avisos da execução.

## Resumo de execução/versão — `build_summary(canonical)`

```
{
  "financeiro_exato": <visão exata, sem certificado>,
  "pe_deficit_items": int,
  "pe_alerta_items": int
}
```

As chaves legadas `preco_venda_total`, `custo_total`, `resultado_bruto`,
`margem_pct` e `status_margem` **foram removidas** (não reapontadas: uma chave
que muda de significado é uma armadilha). Resumos gravados antes desta visão
só contêm essas chaves; `view_from_summary` os trata como "não avaliado"
(`RESUMO_ANTERIOR_AO_FINANCEIRO_EXATO`) e os números legados não são exibidos.

O certificado não é copiado para o resumo: ele é revalidado a cada leitura e
vive em `run["formalism_certificate"]`. Quem tem a run usa
`with_certificate(view, certificate)`.

## Deltas de versão — `compare_versions`

```
"deltas": {
  "pe_deficit_items": float,
  "financeiro_exato": {
    "schema": "concilium.exact-financial-deltas.v1",
    "status": "AVALIADO" | "NAO_AVALIADO",
    "reasons": [{side: "left"|"right", code, message, action, detail}],
    "deltas": {custo_total, custo_direto, custo_indireto, preco, camada_overhead,
               camada_lucro, camada_tributos, participacao_lucro_no_preco, bdi_sobre_catalogo}
  }
}
```

Cada delta é `direita − esquerda` como racional exato, ou `null` quando algum
lado não foi avaliado — nunca uma diferença contra zero.

## Consumidores nesta fatia

- UI: `presentation/ui/helpers/financeiro_exato.py` (lógica sem Streamlit),
  `organisms/layout/_version_summary_detail.py`, `_ops_audit_compare.py`.
- MCP: `consultar_status` (`resultado_atual.financeiro_exato`), `auditar_plano`
  (`financeiro_exato`), `comparar_planos` (`financeiro_exato` por plano +
  `deltas_financeiro_exato`), `consultar_estrutura_projeto`
  (`planos[].financeiro_exato`, forma compacta), `ResumoProjetoSchema`.
- CLI: `concilium audit`, `concilium validate project` (`text_lines`).
- Serviços: `build_summary` (resumo da run), `compare_versions`.

## Consumidores de decisão (#221, fatia 1 — decisões do proprietário 2026-12-10)

Os critérios são apenas os estados dos gates P21 (`gates.status`,
`profitability_status`, `regulatory_status`), o preço exato e
`profit_layer_share`. Não há faixa de margem nem `(P − C)/P`.

| Consumidor | Regra |
|---|---|
| Aprovação de plano (`assert_pode_aprovar_plano`: MCP `aprovar_versao`, CLI `project approve`) | Libera só com a visão `AVALIADO` e gates `PASS`; `justificativa_override` desbloqueia e vai para o audit trail. `VAL-COB-NEG` (margem por item em float) saiu do conjunto bloqueante. `gerir_escopo(acao="aprovar")` recusa e aponta para `aprovar_versao`. |
| Skill08 (`replan_exato`, schema `concilium.replan-exato.v1`) | `PASS` → `NAO_NECESSARIO`; `FAIL` → `NECESSARIO` com os motivos dos gates; visão não avaliada ou gate `UNKNOWN` → `NAO_AVALIADO` com motivos. Sugestões e alavancas `NOT_EVALUATED` até #229; `replan_suggestions`/`plan_space_result` ficam vazios. |
| Cenários (`ScenarioRunner.compare`) | Elegíveis: visão `AVALIADO` e gates `PASS`. Melhor: maior `profit_layer_share`, desempate pelo menor preço exato. Não avaliado nunca é o melhor. |
| MCP `simular_cenario_replan` / app `diagnostico-pe` | Mostram a visão exata atual; o efeito exato de um lever é `NOT_EVALUATED` (#229). Sem meta de margem. |
| Observabilidade cross-domain (Gold) | Colunas `financeiro_exato`, `custo_direto`, `profit_layer_share`, `gates_p21` (racionais exatos). |
| Benchmark: confronto e quality gates (`ferramenta`) | `custo_direto` = `catalog_benchmark` (PU×Q, comparável à referência), `custo_indireto` = `cost.indirect`, `custo_total` = `cost.total`, `preco_venda` = `price`; `ferramenta["exato"]` guarda os racionais. Deltas e classificação do gate em `Fraction` (`percentual_exato`); floats só para exibição. Sem margem. Ferramenta não avaliada → `EXACT_FINANCIAL_VIEW_NOT_EVALUATED`. |
| Benchmark: auditoria das seis perguntas | Q2 contra o catálogo exato, Q4 contra `cost.indirect`, Q6 contra preço e `cost.total` (sem margem). Sem visão avaliada → `NAO_AVALIADO` com motivos. |
| Benchmark: diffs de etapa (06), `benchmark trace`, reconciliação, comparação de algoritmos | Preço/custo total/indireto exatos da visão; checkpoints 04→06 = catálogo exato vs. subtotal sem BDI e camadas exatas fechando o preço. Sem visão → `NAO_AVALIADO`, nunca o campo legado. |
| Telemetria de negócio | `concilium.project.financeiro_exato` (contador): só status (`AVALIADO`/`NAO_AVALIADO`) e `gates.status`; nenhum valor. O gauge de margem saiu. |

| Campanha GO (classificação EF, Pareto, shortlist, cubo, relatórios) | `vetor_EF` só da visão: gates P21, `profit_layer_share`, preço, custo e `cost_ratio_vs_catalog` exatos em `vetor_EF.exato`. EF: não avaliado/`UNKNOWN` → `NAO_AVALIADO`; `FAIL` → `FORA`; `PASS` → custo/catálogo ≤ 1 `DENTRO`, ≤ 11/10 `ATENCAO`, acima `FORA`. Pareto EF só com `PASS` (maior camada de lucro, menor preço); ranking idem. `meta_margem_pct`/`tolerancia_margem` são recusados (CLI/API/MCP). Relatório `concilium.campaign-report.v2`. |

`cost_ratio_vs_catalog` = custo total ÷ benchmark de catálogo (PU×Q), racional exato.

## Consumidores de documento (#222)

Todo documento monta o financeiro a partir de
`application/scheduling/exact_financial_document.py`, que lê só a visão exata:

- `resultado_section(canonical, benchmark_reference_projection=None)` → bloco
  `RESULTADO` do `relatorio.json` (schema `concilium.resultado-documento.v2`):
  `financeiro_exato` (`AVALIADO`/`NAO_AVALIADO`), `exato` (racionais: preço, custos
  total/direto/indireto, camadas, participação do lucro, mínimo do perfil, catálogo,
  BDI sobre catálogo, piso ponderado), `valores` (aproximações de exibição), `gates`
  P21 e `referencia` (confronto com deltas exatos). Não avaliado → só `motivos`.
- `markdown_lines`, `summary_sentence`, `table_rows`, `gate_line` → markdown, resumo
  executivo, PDF e Excel mostram as mesmas linhas, com o racional exato ao lado.

Não há `preco_venda_total`, `margem_pct`, `status_margem`, `resultado_bruto` nem
semáforo em nenhum documento.

| Documento | Fonte |
|---|---|
| `relatorio.json` `RESULTADO` | `resultado_section` |
| `relatorio.md`, `resumo_executivo.md`, `relatorio.pdf` (e fallback) | `markdown_lines`/`summary_sentence`/`table_rows` |
| Excel `RESULTADO`, `REFERÊNCIA`, KPIs de `INDIRETOS.RES` | `resultado_section` (racional exato na coluna de nota) |
| Compressão de cronograma (custo semanal) | preço exato ÷ makespan; sem visão avaliada a seção não é gerada |
| Tabelas de quantitativos (markdown/PDF), `PLANEJAMENTO` do `relatorio.json` | catálogo s/BDI; subtotais e PUs c/BDI de catálogo saíram |
| `ACTIONABLE_INSIGHTS` | sem `status_margem`, `margem_*`, `delta_margem`, `margem_estimada` (`campos_legados_omitidos`); os modelos são remodelados em #223 |

Análises ainda calculadas sobre os campos legados ficam **não avaliado** (bloco
`analise_nao_avaliada(chave)`: `status`, `motivo`, `rebuild_issue`), sem número:

| Análise | Onde | Reconstrução |
|---|---|---|
| Simulação de cenário sobre o PE | MCP `simular_cenario_replan` (`ponto_equilibrio`) | #267 |
| Alavancas de equilíbrio | `GRAFICOS.nao_avaliados.painel_equilibrio`, resumo executivo, aba `RESULTADO` | #225 |
| Ponte N1→N3 | aba `REFERÊNCIA` | #226 |
| Curva ABC | aba `ANALISE.CURVA_ABC` | #230 |
| Fluxo de caixa / curva S | `GRAFICOS.nao_avaliados.financeiro`, abas `ANALISE.FC_CAIXA`, `ANALISE.S_CURVE`, PNG `scurve_custo` | #231 |
| Cubo analítico e decomposição de pool | `decomposicao_pool`, aba `CUBO.COMP`, faces em R$ (`cube.FACES_NAO_AVALIADAS`), seção de origem da economia do pool | #232 |
| Memorial de BDI | `memorial_bdi.json`/`.md`/`.pdf`, aba `MEMORIAL.BDI` | #233 |

As faces físicas do cubo (diesel/combustível em kL, recursos, utilização de pool,
estoque) continuam. Os construtores analíticos legados permanecem no código só como
entrada das reconstruções W4; nenhum documento os chama. Os subtotais c/BDI de
catálogo nas abas operacionais do Excel (`DIRETOS.DET`, `MEMORIAL.CATALOGO`,
`MEMORIAL.MATERIAIS`) e os preços c/BDI por categoria de `INDIRETOS.RES` são
tabelas de catálogo, ainda não tratadas nesta fatia.

Aceite golden: `tests/integration/pipeline/test_formalism_golden_documents.py`
(`relatorio.json`, markdown e Excel com os racionais do certificado P23).

## Remodelagem do `Resultado` (#223)

`Resultado` não tem mais campos financeiros legados (`venda`, `custo`,
`resultado_bruto`, `margem_pct`, `status_margem`, `balanco_ponto_equilibrio`,
`balanco_controle`, `limitacao_clima_n4`, ...). Ele guarda só a evidência exata:

| Campo | Conteúdo |
|---|---|
| `financeiro_exato` | `AVALIADO` quando o relatório P21 produziu a evidência; `NAO_AVALIADO` caso contrário |
| `motivo_nao_avaliado` | motivo do P21 quando não avaliado |
| `pricing_diagnostics`, `pricing_gates`, `markup_layers`, `pricing_authority`, `p20_financial_reconciliation` | evidência exata (inalterada) |
| `metricas_realizadas_p11` | prévia P11 (entrada de P21) |
| `validacoes` | validações do P21 |

A Skill06 não roda mais o construtor legado (`_build_resultado`): monta um `Resultado`
novo e aplica o relatório P21 sobre ele. `CanonicalModel.resultado_reconciliado` saiu.

Análises legadas: a Skill06 não calcula mais `ponto_equilibrio`, `bridge_analysis`,
`diagnostico_pe`, `backtracking_pe`, `curva_abc_insumo`, `s_curve`, `cubo_analitico`,
`memorial_calculo_bdi`. Os campos ficam vazios e `CanonicalModel.analises_nao_avaliadas`
registra, por campo, o bloco `analise_nao_avaliada`. Canônicos persistidos antes desta
mudança têm essas chaves (e as de `Resultado`) descartadas na leitura.

Consumidores que passam a responder NOT_EVALUATED (sem número):

| Consumidor | Antes | Agora |
|---|---|---|
| MCP `consultar_ponto_equilibrio` | `equipes` (custo de venda/operacional, PUs) | `ponto_equilibrio` NOT_EVALUATED + `financeiro_exato` |
| MCP `simular_cenario_replan` (`lever_adjust`) | `resumo` (frentes, custo estimado), `itens` | `parametros_aplicados`, `ponto_equilibrio` NOT_EVALUATED; app `diagnostico-pe` sem tabela/impacto |
| `build_summary` / deltas de versão | `pe_deficit_items`, `pe_alerta_items` | `ponto_equilibrio` NOT_EVALUATED; delta só exato |
| REST `GET /diagnostico-pe` | relatórios de diagnóstico/backtracking | chaves nulas + `status`, `motivo`, `rebuild_issue` |
| REST cubo `get_cubo_analitico` | cubo reconstruído na leitura | `cubo_analitico: null` + NOT_EVALUATED |
| REST projeção do cubo | todas as faces e `totais` em R$ | só `diesel_temporal` e `recursos_ativos_tempo`; demais faces NOT_EVALUATED; `totais` só diesel; contrato com `status` por face |
| Campanha: vetor O / EF | `fe_nec_medio`, `itens_criticos_pct`, `gap_pool_total`, `share_*`, `concentracao_atividade` | `None` |
| Benchmark Q5 | confronto de PE | `NAO_AVALIADO`; `ponto_equilibrio_ferramenta` saiu do confronto |
| `RelatorioSensibilidade` / `RelatorioIntervencao` | margem, `status_margem`, `repair_viavel`, `delta_margem`... | schema 2.0.0: `financeiro_exato`, `gates_p21`, `efeito_levers` NOT_EVALUATED (#229) |

Norma: P23 N12 (oráculo `resultado_exact_only_reference.py`, vetor
`economic_resultado_exact_only_v1.json`).

Fingerprint do certificado: a fonte `canonical` (dump do canônico inteiro) muda com a
remodelagem; as fontes `pricing` e `ledger` não mudam.

## Catálogo só sem BDI (#223, fatia C)

Decisão do proprietário: o BDI é flexível (por projeto, camada e regime), então preços
de catálogo são representados **puros, sem BDI**. O BDI entra só no preço exato do P21,
pelas camadas de markup declaradas (P23 N9).

| Onde | Antes | Agora |
|---|---|---|
| `Planejamento` | `bdi`, `preco_unitario_com_bdi`, `subtotal.{sem_bdi, com_bdi}` | só `preco_unitario` e `subtotal.sem_bdi` (`SubtotalCatalogo`, ex-`SubtotalSemBdiComBdi`) |
| `CanonicalModel` | `indiretos_com_bdi` (`IndiretoComBdi`) | removido; indiretos só `custo_total` |
| Override `planejamento_item_overrides[item].preco_unitario_com_bdi` | aplicado (`VAL-PLAN-OVR-ITEM-BDI`, `VAL-PLAN-OVR-BDI-DIVERGE`) | recusado: `VAL-PLAN-OVR-COM-BDI-RECUSADO` (`ERRO`), nunca aplicado nem ignorado |
| Cobertura por item (`validador_cobertura_item`, `VAL-COB-*`, `MARGEM_MINIMA`) | margem float sobre o PU c/BDI | removida (margem = gates P21, #221) |
| Excel PLANEJAMENTO, DIRETOS.RES, INDIRETOS.RES, MEMORIAL.CATALOGO, MEMORIAL.MATERIAIS | colunas c/BDI (PLANEJAMENTO por fórmula sobre a aba MEMORIAL.BDI, já só aviso) | só s/BDI; nome `TOTAL_COM_BDI`/`DIRETOS_RES_COM_BDI` saiu |
| Memorial BDI (Markdown) | PU/subtotal c/BDI por item | BDI como taxa + subtotal s/BDI |
| `pipeline_validator`, extração de catálogo | `subtotal_com_bdi_total` / `subtotal_com_bdi` do nosso planejamento | removidos (a referência externa continua lida) |
| Código morto | `MemorialBDIBuilder`, `render_memorial_bdi`, `_build_memorial_bdi`, `_calc_venda_com_bdi`, `_br_build_venda_custo`, `_bvc_*`, `_apply_bdi_to_indiretos` | removido |

As alíquotas declaradas continuam resolvidas e validadas como taxas (`VAL-POL-BDI`).
Canônicos persistidos com as chaves antigas são lidos sem elas.

Norma: P23 N13 (oráculo `catalog_sem_bdi_reference.py`, vetor
`economic_catalog_sem_bdi_v1.json`).

## Memorial de BDI exato (#233, W4)

O memorial de BDI é **derivado sob demanda** do resultado exato
(`application/scheduling/exact_bdi_memorial.build_exact_bdi_memorial(canonical)`) e não é
persistido: o campo legado `CanonicalModel.memorial_calculo_bdi` e o modelo
`MemorialCalculoBDI` saíram (o valor persistido continua descartado na leitura).

Para cada categoria (MO, EQ, MAT, COMB, IND) o memorial traz as taxas declaradas
(AC, R+S+G, DF, L, tributos sobre o preço), o BDI pela fórmula do TCU
`β = (1+AC+RSG)(1+DF)(1+L)/(1−T) − 1`, o piso e os valores do ledger (custo, overhead,
lucro, tributos, preço). Ele só é `AVALIADO` se o resultado exato está avaliado e os
valores reproduzem o preço (`preço = custo·(1+β)` e soma das partes, por categoria e no
total); senão é `NOT_EVALUATED` com motivos (`CAMADAS_AUSENTES`, `MEMORIAL_INCOERENTE` ou
os motivos do resultado exato) e nenhum número. Os gates são copiados de `pricing_gates`.

| Leitor | Agora |
|---|---|
| Skill09 `memorial_bdi.json` (e `memorial_bdi.md`/`.pdf`) | o memorial exato; sem resultado, nenhum arquivo |
| Excel MEMORIAL.BDI | taxas, β, piso, valores e gates, cada valor com o racional exato; ou só o aviso |

Não há encargos sociais, decomposição percentual de custo, aplicação por item nem preço
de catálogo com BDI (N13). Norma: P23 N14 (oráculo `bdi_memorial_reference.py`, vetor
`economic_bdi_memorial_v1.json`); a linha do memorial em N12.3 passa a apontar para N14.

## Curva ABC exata (#230, W4)

`application/scheduling/exact_abc_curve.build_exact_abc_curve(canonical)` deriva a curva ABC
sob demanda dos lançamentos exatos do P20 (`resultado.p20_financial_reconciliation.postings`),
P23 N15. Cada item é um par `(categoria, source)` de custo direto (MO/EQ/MAT/COMB), valorado
pela soma exata dos seus lançamentos; a ordem é por valor decrescente e as classes vêm da
participação acumulada exata (padrão A ≤ 4/5, B ≤ 19/20). Fica `NOT_EVALUATED` se o resultado
exato não estiver avaliado, se faltarem os lançamentos, se a soma não for o custo direto
registrado (`ABC_INCOERENTE`) ou se o custo direto for zero. Consumidores: aba
ANALISE.CURVA_ABC e face `abc_curva` do cubo. O `curva_abc_insumo` legado e o
`CurvaABCBuilder` foram removidos.

## Curva S de custo exata (#231, W4)

`application/scheduling/exact_s_curve.build_exact_s_curve(canonical)` deriva a curva S de custo
sob demanda dos saldos semanais exatos do P20 (`weekly_balances`, `weekly_category_balances`),
P23 N16. A série cobre todas as semanas ISO da primeira à última registrada (lacunas com zero),
com direto, indireto, detalhe por categoria, acumulado e participação acumulada exatos. Fica
`NOT_EVALUATED` se o resultado exato não estiver avaliado, sem saldos semanais, com qualquer
incoerência (semana inválida/repetida, categorias que não somam a semana, totais diferentes do
custo direto/total registrado: `CURVA_S_INCOERENTE`) ou com custo total zero. Consumidores:
aba ANALISE.S_CURVE, face `s_curve_custo` do cubo (`group_s_curve`) e `scurve_custo.png`.
O `SCurveBuilder`/`SCurve` e o campo `s_curve` foram removidos; as contagens físicas da face
`recursos_ativos_tempo` vêm de `build_recursos_ativos_semanais`. O fluxo de caixa
exato está em N17 (abaixo).

## Fluxo de caixa exato (#231, W4)

`application/scheduling/exact_cash_flow.build_exact_cash_flow(canonical)` (P23 N17). Regra de
receita decidida pelo dono do produto em 2026-12-10: parcelas mensais iguais do preço certificado
`M` com um mês de defasagem — `0` no primeiro mês de execução e `M / n` em cada um dos `n` meses
seguintes (`n` = meses civis de execução da curva S, pela segunda-feira ISO, sem lacunas).
Despesa = custo da curva S no mês. Saldos, acumulados, exposição (máxima e mês) e saldo final
exatos. `NOT_EVALUATED` se a curva S não estiver avaliada ou sem preço positivo. Consumidores:
ANALISE.FC_CAIXA e `GRAFICOS.financeiro` do Skill09 (`fluxo_financeiro.png` e o markdown).

## Cubo analítico exato (#232, W4)

`application/scheduling/exact_cube.build_exact_cube(canonical)` (P23 N18) deriva o cubo sob
demanda: uma célula por evento de `p20_financial_reconciliation.event_attribution`
(semana, categoria, escopo dono, atividade), com o custo do evento e as camadas TCU da
categoria (`markup_layers.by_category`: overhead AC/RSG/DF, lucro, tributos) rateadas em
proporção exata ao custo (`valor × camada_c / custo_c`). Como as camadas são lineares por
categoria, o rateio soma de volta exatamente. Custos de pool/instância sem atividade ficam em
`SEM_ATIVIDADE:<escopo>`. Fica `NOT_EVALUATED` se o resultado exato não estiver avaliado, sem
atribuição de eventos (`CELULAS_AUSENTES`), ou com qualquer incoerência (`CUBO_INCOERENTE`): a
atribuição diferente dos lançamentos, custo por categoria diferente do registrado, camada com
custo zero, `Σ preço ≠` preço operacional ou `Σ custo ≠` custo total. `cube_face` projeta as
faces da API (`tempo_natureza`, `tempo_componente`, `categoria_componente`,
`atividade_componente`) e as de gráfico (`direto_temporal_categoria`,
`indireto_temporal_categoria`, `direto_atividade_temporal`). Consumidores: endpoint do cubo
(completo e projeções, com filtros por categoria, componente e atividade; o vocabulário
legado é aceito e mapeado para os códigos exatos), aba CUBO.COMP e os sete PNGs monetários do
cubo. O campo `cubo_analitico` do canônico deixa de existir; o construtor legado só serve a
face física `diesel_temporal` (litros). A decomposição de pool é a N19 (abaixo).

## Decomposição exata do pool (#232, W4)

`application/scheduling/exact_pool.build_exact_pool(canonical)` (P23 N19) decompõe os eventos
atribuídos de escopo `INSTANCE` do mesmo resultado que o cubo (exige o cubo `AVALIADO`): por
instância (o `owner_id` da cadeia P16 — recurso, nível, semanas), estado (`ativo`, `ocioso`,
`mobilizacao`, `desmobilizacao`, pela natureza do evento) e categoria, a custo exato. Fica
`NOT_EVALUATED` sem eventos de pool (`POOL_AUSENTE`) ou com incoerência (`POOL_INCOERENTE`:
natureza fora das quatro, `owner_id` diferente da fonte, evento contratual fora de `INSTANCE`,
dois eventos contratuais da mesma instância na mesma semana). `pool_face` projeta
`custo_estado_componente` e `instancia_ciclo_vida`. Consumidores: projeção do cubo de pool
(API e MCP: as faces monetárias e os totais vêm daqui; as faces físicas — utilização,
atividade↔slot, cadeias — são só contagens), seção `decomposicao_pool` do Skill09 e os PNGs
`pool_custo_estado.png` e `pool_ciclo_vida.png`. Sem testemunha exata e sempre
`NOT_EVALUATED` (N19.5): `economia_pool` (o P16 não registra o contrafactual da execução
autônoma; `pool_economia.png` não é gerado e a "Origem da Economia do Pool" do relatório mostra
o motivo) e `causa_custo` (a imputação do custo da instância às atividades não é registrada).
A baseline homogênea de planejamento e as invariantes em ponto flutuante do cubo de pool legado
foram removidas da projeção.

## Custo exato por atividade (#256, W4)

`application/scheduling/exact_activity_cost.build_exact_activity_costs(canonical)` (P23 N20)
deriva sob demanda o custo de cada atividade: o contratual ativo e o standby/mobilização alocados
da reconciliação P17 (propriedade por cadeia, N4) mais os consumíveis (`MAT`, `COMB`) que a
atividade possui na atribuição de eventos do P20, com a participação exata de cada uma. Fica
`NOT_EVALUATED` se o resultado exato não está avaliado, se o P17 não está `RECONCILED`
(`P17_NAO_RECONCILIADO`), com custo zero (`CUSTO_ATIVIDADES_ZERO`) ou se não fecha
(`CUSTO_ATIVIDADE_INCOERENTE`: atividade repetida, valor negativo, alocação do P17 diferente dos
eventos de instância, evento de atividade fora de `MAT`/`COMB`, atividades + fora de atividades ≠
total do P20). É a base da criticidade de custo do Skill07 (#228) e das análises por item (#227).

## Criticidade de custo exata (#228, W4)

`application/scheduling/exact_cost_criticality.build_exact_cost_criticality` (P23 N21), chamada
pelo Skill07, classifica as atividades em A+/A/B/C com a participação exata de custo da visão
N20 e as dimensões físicas do cronograma (duração em períodos, recurso `CONSTRANGIDO`), escore
`5/9·custo + 5/18·duração + 1/6·recurso` e limites de classe em aritmética inteira. Decisões do
dono (2026-12-10): a sensibilidade de margem foi removida (o P17 não separa MO/EQ por
atividade) e, sem custo exato, a criticidade de custo inteira fica `NOT_EVALUATED` com os
motivos (o caminho crítico físico continua). Nenhum custo de equipe legado (`custo_total`,
`custo_mao_obra_mensal`) é lido. O relatório persistido carrega `schema_exato`; um relatório
sem ele (classificado sobre o custo legado) é descartado na leitura. O `RelatorioCriticidade`
do Skill09 passa a ser montado das `atividades` do relatório exato (antes procurava um campo
`itens` inexistente e saía sempre vazio), com a participação exata ao lado da exibição.

## Envelope de catálogo por item (#255, W4)

O diagnóstico de preço do P21 grava em `resultado.catalog_envelope` o envelope de catálogo
de N2 por item da EAP (`C^cat_i`: contratual `Q·γ^K/ρ` e consumível `Q·Σκ·p`), na ordem da
EAP, com a impressão digital do envelope (P23 N22). Só é gravado o envelope derivado do
catálogo resolvido cujo total é o `catalog_benchmark`; quando o preço não é avaliado o
campo é limpo. `application/scheduling/exact_catalog_envelope.read_catalog_envelope` lê o
envelope e o devolve só se o resultado exato está avaliado e o envelope fecha: cada item
soma contratual + consumível, a soma dos itens é o total, o total é o benchmark e a
impressão digital recalculada confere. Caso contrário, `NOT_EVALUATED` com
`ENVELOPE_AUSENTE` ou `ENVELOPE_INCOERENTE`, sem número. É a base de catálogo das análises
por item do #227; nenhum consumidor muda neste passo.

## Ponto de equilíbrio por item exato (#257, W4)

`application/scheduling/exact_break_even.build_exact_break_even` (P23 N24) deriva sob demanda
o ponto de equilíbrio por item da EAP: o custo exato das atividades do item (N20) contra o
envelope de catálogo do item (N22). Por item: `gap = C_i − C^cat_i` (positivo = mais caro que o
catálogo), `R_i = C_i / C^cat_i` com estado `OK` (≤ 5/4), `AVISO` (≤ 3/2) ou `ERRO`, a
alocação (standby + mob/desmob das atividades) e os PUs de catálogo e operacional; e os
totais. Sem as visões exatas ou com ligação atividade → item incoerente, `NOT_EVALUATED` com
os motivos, sem número. A camada "autônoma" do legado não existe (N23.2). A decomposição do
gap (N23.3) é o #258 e aparece como `NOT_EVALUATED`. O campo `ponto_equilibrio` legado saiu
do canônico (descartado na leitura). Servem a visão: `relatorio.json` (`ponto_equilibrio` e
`ponto_equilibrio_status`), o MCP `consultar_ponto_equilibrio` e o suporte de serviço;
também a seção de viabilidade dos relatórios markdown e PDF, a aba `EQUILIBRIO` (gap e R exatos
ao lado da exibição), o gráfico `bar_atividade_componente.png` (catálogo × custo exato, só com a
visão avaliada) e `PRECO_UNITARIO_TRES_CAMADAS` — agora com duas camadas exatas (`pu_catalogo`,
`pu_operacional`); a camada "operacional autônoma" foi removida (N23.2).

## Decomposição exata do gap do ponto de equilíbrio (#258, W4)

`application/scheduling/exact_break_even_decomposition.build_exact_break_even_decomposition`
(P23 N25) divide o gap de cada item em colunas que somam exatamente `gap_i`: alocação
(standby + mob/desmob), tarifa contratual (`S^K − T^cat Σ m_j`), jornada, calendário, clima
(ordem fixa), fechamento (resíduo exato da última semana cobrada inteira) e consumíveis.
`build_exact_break_even` a anexa como `decomposicao`, com `colunas`, `itens`, `totais` e
`dominante`. Lê só testemunhas exatas: γ^K, ρ e d·h persistidos com o envelope N22; a taxa
por frente `produtividade_por_frente_exata` que o Skill04 grava em cada atividade (decimal do
catálogo ou da derivação do grafo de elementos; nula com grafo de fluxo ou fallback); `m_j`
inteiros; os fatores de calendário e clima, que são decimais de 4 casas na origem e são
conferidos contra ela; e `f^J` exato do regime. A escala é identicamente nula quando avaliada
(sem grafo de fluxo, F é linear) e não aparece. Qualquer testemunha ausente ou divergente deixa
a decomposição `NOT_EVALUATED` com os motivos; o gap continua exato. Servem a decomposição:
`relatorio.json` (`analise_composicional`, `analise_composicional_status` e
`ponto_equilibrio_status.decomposicao`), a aba `EQUILIBRIO`, a seção de viabilidade do
markdown e do PDF.

## Backtracking exato do ponto de equilíbrio (#259, W4)

`application/scheduling/exact_break_even_backtracking.build_exact_break_even_backtracking`
(P23 N26) inverte o gap exato de cada item deficitário com duas inversas fechadas (decisão do
owner no #259), cada uma com roundtrip exato: `ρ*` — a produtividade que o catálogo precisaria
declarar para pagar o custo real (meta de calibração; `fator_rho = ρ*/ρ`) — e `W*` — o máximo
de frente-semanas ativas, à tarifa efetiva do item, com que ele caberia no catálogo (`viavel =
false` quando alocação e consumíveis sozinhos já excedem o catálogo). `build_exact_break_even`
o anexa como `backtracking`. As inversas legadas sobre o preço (L do BDI, `n_max`, timing) não
existem. Servem o backtracking: `relatorio.json` (`ponto_equilibrio_status.backtracking`), a API
`GET /api/projects/{id}/diagnostico-pe` (`backtracking_pe`, com `diagnostico_pe` = decomposição N25),
a aba `EQUILIBRIO` e a seção de viabilidade do markdown e do PDF.

## Remoção das calculadoras legadas do ponto de equilíbrio (#260, W4)

Com o PE exato por item (N24), a decomposição do gap (N25) e o backtracking (N26), as
calculadoras legadas em ponto flutuante saíram do código:

- **Skill06:** `_ponto_equilibrio.py`, `_balanco_pe.py` e `_bridge.py`;
- **builders:** `DiagnosticoPEBuilder` e `BacktrackingPEBuilder`;
- **modelos:** `PontoEquilibrio`, `LeverEquilibrio`, `LimitacaoClimaN4`, `DiagnosticoPERelatorio` e `BacktrackingPERelatorio`;
- **validação:** a razão `R_i` do validador legado de frentes (`exact_operational_to_catalog_ratio`);
- **UI:** os renderizadores e o wizard da UI, que nenhuma página chamava.

`CanonicalModel` perdeu os campos `diagnostico_pe` e `backtracking_pe`. Um canônico persistido
com eles os descarta na leitura (N12.3: derivados sob demanda, N25/N26), e `ANALISES_W4` não
tem mais a entrada `diagnostico_pe`.

A ponte N1→N4 (`bridge_analysis`) continua `NOT_EVALUATED` até o #226.

## Catálogo imutável: N26 sem ρ* e blocos do N25 (#281, W4)

Decisão do owner (#281, #261). Num plano, o cronograma usa o próprio `ρ` do catálogo, e o gap mistura causas estruturais com causas circunstanciais da obra. Levar esse gap ao catálogo enviesaria todos os projetos seguintes.

- **P23 N27:** o catálogo é imutável em toda análise derivada de um plano. Nenhuma análise emite ajuste, meta de calibração ou fator de correção de catálogo. Calibração só sai de produção realizada, normalizada pelas circunstâncias registradas.
- **N26 (backtracking):** perdeu `rho`, `rho_estrela`, `fator_rho` e o motivo `TAXAS_AUSENTES`. Ficou só `W*`, uma alavanca de plano, que dispensa γ^K e ρ do envelope. Oráculo `/2`, vetor `economic_break_even_backtracking_v2.json`.
- **N25.5 (decomposição):** os blocos `estrutural` (tarifa + consumíveis), `circunstancial` (jornada + calendário + clima + fechamento) e `alocacao` saem por item (`blocos`) e no total (`totais_blocos`), e somam exatamente o gap. O markdown, a aba EQUILIBRIO e o PDF mostram a tabela dos blocos, com a nota de que o bloco circunstancial não indica erro de catálogo. Oráculo `/2`, vetor `economic_break_even_decomposition_v2.json`. Um teste confere o bloco circunstancial pela forma fechada `T^cat·Σm − C^{cat,K}`.

## Ponte exata N1→N4 (#226, W4)

`application/scheduling/exact_bridge.bridge_from` (P23 N28) é a cascata, no projeto, dos blocos de N25.5. `build_exact_break_even` a anexa como `ponte`:

- **N1** = catálogo;
- **N2** = N1 + estrutural;
- **N3** = N2 + circunstancial;
- **N4** = N3 + alocação, verificado igual ao custo exato.

Ela sai `NOT_EVALUATED` com os motivos quando o N24 ou o N25 não está avaliado.

`CanonicalModel.bridge_analysis` saiu, e um valor persistido é descartado na leitura (N12.3, derivado sob demanda). Com isso a Skill06 não registra mais nenhuma análise legada em `analises_nao_avaliadas`, e `ANALISES_W4` perdeu a entrada `ponte_n1_n4`.

Consumidores:
- **Artefato executivo `BridgeWaterfall` do Skill09:** schema 2.0.0, com racionais exatos e motivos quando não avaliado.
- **Aba REFERÊNCIA:** níveis e degraus, cada um com o valor aproximado e o racional exato.
- **Seção de viabilidade do markdown e do PDF.**
- **`relatorio.json`:** `ponto_equilibrio_status.ponte`.

## Alavancas exatas e avaliador contrafactual (#261, #262, W4)

**P23 N29 (decisão #261).** São alavancas só os parâmetros do plano: frentes, jornada, janela de início, equipe/alocação e renegociação de tarifa. Catálogo, BDI e camadas de markup não são alavancas. O alvo é gates P21 `PASS` ao menor custo exato. Cada alavanca é avaliada por item e somada no projeto.

**P23 N30 (#262).** `PipelineService.evaluate_counterfactual(project_id, version, alavanca)` faz a avaliação:

1. Lê os inputs do último run concluído da versão.
2. Reexecuta em memória as skills 04 → 05 → 06 (`exact_counterfactual.pipeline_rerunner`) sobre o canônico persistido, para a identidade e para o cenário.
3. Compara as visões exatas (financeira e N24) dos dois lados.

Regras da reexecução:
- **Só leitura:** o projeto é visto só para leitura e fixado na versão; uma escrita é erro.
- **Testemunha de reprodutibilidade:** a identidade tem de reproduzir a versão persistida (senão `REEXECUCAO_DIVERGENTE`), e por isso dá deltas exatamente zero.
- **Declaração P21 religada:** se a evidência P21 é declarada por input, o benchmark de catálogo e a base regulatória são religados ao `C^cat` do cenário, porque o envelope depende da jornada.

Alavancas avaliáveis:
- `jornada` (`horas_dia`, `dias_semana`);
- `inicio` (`deslocamento_dias`).

`frentes`, `equipe` e `tarifa` saem `NOT_EVALUATED` (`ALAVANCA_SEM_TRANSFORMACAO`) até o #263.

A parte pura (`counterfactual_from`) é conferida pelo oráculo `counterfactual_reference.py`, com o vetor `economic_counterfactual_v1.json`. O E2E ouro fixa estes deltas:
- **single:** +1 h/dia dá −433.126,32; +91 dias dá +512.078,00.
- **sharing:** zero nas duas alavancas, porque as atividades de 2 semanas não mudam de semana inteira.

O E2E também confere o `C^cat` do cenário pelo oráculo do envelope.

## Alavancas exatas ordenadas (#263, W4)

`application/scheduling/exact_levers` (P23 N31) gera um conjunto fixo de candidatos a partir dos termos da versão:

- **jornada:** `h±1` e `d±1`, dentro das faixas;
- **início:** ±28, ±56 e ±91 dias.

A identidade é reexecutada uma só vez (`exact_counterfactual.reexecutar_identidade`), e cada candidato é avaliado pelo N30. A ordem é: gates P21 `PASS` primeiro, depois `Δcusto` crescente e, no empate, a ordem dos candidatos. `recomendada` é o primeiro candidato que passa nos gates e reduz o custo; sem nenhum, `motivo_sem_recomendacao` diz por quê.

Entradas:
- `PipelineService.evaluate_levers`;
- `ConciliumService.get_alavancas_exatas`;
- rota `GET /{project_id}/alavancas-exatas`.

O motor é sob demanda (N31.5): cada candidato custa uma reexecução 04 → 06. Por isso o resumo executivo, a aba RESULTADO e a seção `sugestoes` da Skill 08 (`status = SOB_DEMANDA`) só apontam para a rota. `alavancas_equilibrio` saiu de `ANALISES_W4` e foi para `ANALISES_SOB_DEMANDA`.

Ouro: no single, a recomendada é +1 h/dia (−433.126,32). No sharing, nenhum candidato reduz o custo (`SEM_REDUCAO_COM_GATES`). Dois deltas ínfimos (−6,4·10⁻⁹ e +1,9·10⁻¹⁰) são resíduo de ponto flutuante a montante, fixados como saem.

## Simulação MCP exata (#267, W4)

`simular_cenario_replan` (P23 N32) traduz a chamada em uma alavanca de N29 com `exact_counterfactual.alavanca_da_simulacao`:

- **`lever_adjust`, contrato do app `diagnostico-pe`:**
  - `horas_dia`/`dias_semana` ≠ 0 viram a alavanca `jornada`;
  - `fator_equipes` ≠ 1 é a alavanca `equipe`, `NOT_EVALUATED` e nunca combinada com a jornada.
- **Outro `tipo`:** vai sem tradução ao N30.

A ferramenta devolve `alavanca`, `contrafactual` (N30 da versão corrente, via `PipelineService.evaluate_counterfactual`) e `financeiro_exato_atual`. Um canônico de plano ativo, sem versão de run, dá `SEM_RUN`.

Saíram o `prod_factor` linear em float, o bloco de PE legado e `financeiro_exato_estimado`, e `ANALISES_W4` ficou vazio. O app mostra os deltas exatos ou os motivos, sem chamar `render()` com o payload da simulação (que zerava o `project_id`). O E2E ouro confere que a chamada do app reproduz o N30 fixado.

## W5 (#234), PR 1 — reconciliação P17 sem o diagnóstico legado (P23 N33)

Decisão do owner: a P17 não compara mais o custo por atividade com o diagnóstico float da
Skill06. A comparação era circular: a Skill05 grava o custo exato do P16 arredondado em
`custo_inst_*`, a Skill06 o repartia em semanas em float e a P17 o comparava de volta com o
exato (tolerância 1 centavo). Esquema `concilium.p17.skill06-reconciliation.v2`:

- verifica, exato e sem tolerância, que o K ativo por atividade da testemunha P16 fecha no K
  ativo do pool e que a alocação de standby/MOB/DEMOB (N4) fecha no ciclo de vida do P16;
- `activity_costs` publica só `exact_p16_active_k` e `allocated_p16_standby_and_mobility`
  (o que N20 lê); colunas/totais `skill06_*`, `tolerance` e os invariantes de diagnóstico saíram.

Removidos: `CanonicalModel.custos_atividades` (descartado na leitura de canônicos antigos),
os modelos `AtividadeCustoCompleto`/`CustoDiretoSemanalAtividade` e afins, e os helpers
legados da consolidação (`_venda_custo.py`, `_categorial.py`, `_resultado.py`).

## W5 (#234), PR 2a — Skill05 sem a decomposição `custo_inst_*`

Removida a decomposição instancial em float da equipe e da partição do pool:
`EquipeDireta.custo_inst_{mo,eq,comb,mat,mob_demob}`, `CustoParticionadoItem.custo_inst_*`
e `EquipamentoEquipeDireta.custo_mensal_total` (sem leitor). Também saíram os produtores e
checagens:

- o preenchimento F3 (`_fill_custo_inst_sem_pool`) e a cópia/reescala das partições
  (`_enrich_equipe_decomposicao`);
- `aplicar_custo_exato_p16`, que gravava o custo exato do P16 arredondado na equipe (a origem
  da comparação circular do N33), e `exactly_covered_activities`;
- os checkpoints ADR-104 (`VAL-ESTAG1/3/4-*`) e a reconciliação da decomposição sob o teto
  de benchmark (o teto agora só limita `custo_total`).

Leitores: a projeção de benchmark rateia `custo_total` pelas parcelas mensais; o vetor O da
campanha publica `custo_mob_window_total = None` (sem testemunha exata). O custo exato por
atividade continua sendo o N20, derivado das testemunhas P16.

Ficam para o PR 2b os custos mensais e o `custo_total` da equipe, que ainda alimentam a
montagem legada dos contratos de pool.

## W5 (#234), PR 2b-1 — código morto e campos só gravados (sem mudança de resultado)

Removidos, sem nenhum leitor em produção: `_custo_diferenciado_permanencia.py` (Skill05), o
módulo `_b.py` da Skill09 (fluxo mensal legado; o Excel tem o seu), `cubo_pool_real.py`,
`custo_real_instancia.py`, `DirectTeamCostStrategy` e `IndirectTeamCostStrategy`. Campos só
gravados, acrescentados à tabela N34.1 (descartados na leitura): os `gamma_*_catalogo`,
`custo_ocioso_equipamentos`, `custo_operacao_mensal`, `custo_total_autonomo`,
`fracao_atribuicao` e `custo_reconciliado_planejamento` da equipe, e
`FuncaoEquipeDireta.custo_encargos_mensal_unitario`.

Próximo (decisão do owner, opção A): as cadeias de perpetuação e o ciclo de vida legados da
Skill05 passam a usar a tarifa exata declarada do P16 em vez do custo em float da equipe.

## W5 (#234), PR 2b-2 — ociosidade legada pela tarifa P16 declarada (P23 N35)

Decisão do owner (opção A). Com tarifa P16 exata declarada para o tipo, a cadeia de
perpetuação e o ciclo de vida das instâncias mantêm a unidade ociosa num intervalo de `k`
semanas sse `k ≤ min(max_idle_gap, gap_max_viavel)` e `k·idle_week ≤ mobilize + demobilize`
(racional, empate mantém) — `application/scheduling/p16_idle_rule.py`. Antes, o custo em float
da equipe zerava o `gap_max` e nada era perpetuado. No golden de compartilhamento, a usina de
solos passa a ficar ociosa no intervalo (12 → 11 cadeias, sem semana `off`); os ledgers e o
custo exato não mudam. A testemunha P16 deixa de repetir `gap_max_economico_legado`. Tipos
sem tarifa mantêm a regra legada até a remoção do custo da equipe.

## W5 (#234), PR 2b-3 — cubo analítico legado removido; diesel lido da física

O `CuboAnaliticoBuilder` (custo em float da equipe × BDI × escala PUxQ) só servia a face
física `diesel_temporal` desde #232, e mesmo ela dependia do dinheiro: uma semana só tinha
litros se o custo de combustível em float fosse positivo, e as horas eram fixas em 8 × 6.
Agora `domain/services/analytics/diesel_fisico.py` calcula os litros direto da física
(`consumo_litros_hora × num_unidades × horas do regime do projeto × equipes × eficiência`),
para a projeção da API, o total `total_consumo_diesel_L` e o gráfico `bar_diesel_temporal`.
Sem regime de trabalho declarado não há litros. O construtor e o modelo `CuboAnalitico`
foram apagados.

## W5 (#234), PR 2b-4 — vazamentos de dinheiro legado fechados no relatório

- `relatorio.json` (Skill 09): `instancias_recurso` e `resumo_utilizacao_contratos` saem sem
  os campos de dinheiro legado (`CAMPOS_DINHEIRO_LEGADO_INSTANCIA`/`_RESUMO`); o físico
  (ciclo de vida, semanas, utilização) fica e o custo do pool é o exato (`decomposicao_pool`).
- Linhas `EQUIPE`: sem `custo_fixo_total`/`custo_total` (custo em float da equipe).
- PDF, tabela "Ciclo de Vida dos Recursos": sem a coluna "Custo Mob+Desmob".
- Skill 06, `VAL-POL-INDIRETO`: a razão indireto/direto comparava com o custo em float da
  equipe; agora é `INFO` com `NOT_EVALUATED`.

## W5 (#234), PR 2b-5 — compressão de cronograma pela tarifa P16 declarada (P23 N37)

Decisão do owner (opção A). A análise NEP-038 da Skill 09 calcula custo extra, poupança, ROI e
`k` ótimo em racionais, com a tarifa P16 declarada da testemunha
(`p16_global_assignment.tariff`) e o custo semanal `preço exato / makespan`. Sem tarifa declarada
para o recurso gargalo, a física é avaliada e o dinheiro da atividade fica `NOT_EVALUATED`. O
documento traz os valores exatos (`*_exato`) ao lado das aproximações de exibição. No golden,
os resultados não mudam, porque desde N35 o contrato já registrava as taxas da tarifa.

## W5 (#234), PR 2b-6 — planilhas sem dinheiro legado das equipes (P23 N38)

`EQUIPE.DIRETO`, `DIRETOS.DET`, `MEMORIAL.MAO_OBRA`, `MEMORIAL.EQUIPAMENTOS`, as seções de
composição de `MEMORIAL.CATALOGO` e `CAMPANHA.FROTA` imprimiam o custo em float de equipes,
funções e equipamentos. Agora são só físicas (pessoas, unidades, permanência, L/h, semanas).
Saem os subtotais, os totais e o nome `TOTAL_DIRETO` (RESULTADO já lê o ledger exato), além
dos alertas `VAL-CAMP-01`. As abas de equipe indireta seguem no PR 3 (indiretos).

## W5 (#234), PR 2b-7 — cubo de pool sem dinheiro e arquivos mortos

As células do `CuboPoolInstancial` ficam só físicas (estado, atividade, semana). Saem
`custo_mo/eq/comb/mat`, `custo_total`, `group_by` monetário, `custo_por_estado/componente`,
`custo_estado_componente` legado e `validar_invariantes_cubo_pool` (H1 em float). As faces
monetárias do pool já vinham do pool exato (N19); a projeção só lia as contagens. Saem também
as faces mortas `CuboPoolFace`/`CuboCombustivelFace` e os módulos sem chamadores
`cubo_combustivel_builder`, `roster_custo_eq_substituicao`,
`benchmarks/reconciliacao_planejamento` e `benchmarks/comparison/{granular,equipes_detail}`.

## W5 (#234), PR 2b-8 — sem dinheiro de instância nem partição causal (P23 N39)

Saem o `LifecycleEngine` (custo instancial em float, ADR-085/106), a partição causal por
item (`CustoParticionadoItem`, ADR-083/084), a reescrita de `custo_total_contrato` e do
`custo_total` da equipe pelo custo instancial, o teto de benchmark sobre ele e a auditoria
P17-B (`instance_accounting_audit`). A instância guarda só o ciclo de vida físico, ainda
classificado por N35. No golden, só mudam os campos removidos, `custo_total_contrato` e o
`custo_total` legado da equipe; física, cadeias, testemunhas P16 e ledgers exatos ficam
idênticos. A reescrita de MO pelo roster continua: ela alimenta a regra legada de N35.3 e
sai com as taxas de contrato.

### W5 #234 — N40: sem tarifa P16, nenhum intervalo ocioso

Decisão do owner (opção A). Os tipos sem tarifa P16 declarada deixam de usar a regra legada em float (`(MO + ocioso)·k ≤ mob + desmob`, N35.3) e a heurística por tempo (`delta_max`, VAL-POOL-MOB-ZERO). Todo intervalo entre usos encerra a cadeia e, na instância, vira semana `off`; o tipo recebe o aviso `VAL-POOL-SEM-TARIFA-P16`. Os goldens não mudam, porque todos os tipos neles têm tarifa. A remoção dos campos de taxa em float do contrato vem no PR seguinte.

### W5 #234 — N41: sem relatório de oportunidades de compartilhamento

O relatório ADR-078/133 (`RelatorioOportunidades`, com `delta_c_pot`, `eta`, `lambda0` e os pares paralelos `delta_liquido`) era análise em float sem testemunha exata, e nenhuma decisão física o lia. Saem o pré-processamento e a detecção de pares da Skill 05 (`pre_pipeline`, `pre_deteccao_paralelo`, `pre_cpm`, `compartilhamento`), os modelos, o campo canônico, a chave do `relatorio.json` e a seção do relatório Markdown. De `pre_metrics` fica só o `_gap_max_economico`, que sai junto com as taxas em float do contrato.

### W5 #234 — N42: o roster de MO não regrava o contrato de pool

A substituição ADR-156/173 F6 regravava `custo_unit_semanal_mo`, `custo_unit_semanal` e `custo_total_contrato` com o custo real do roster. Essas taxas em float não decidem mais nada (N40) e vão sair, então a substituição sai (`_roster_wiring.py`, `aplicar_roster_custo_real_mo`, `roster_cobre_composicao_mo`, `extrair_composicao_funcoes_mo`). Fica `cobertura_funcao_suficiente`, usado pelos indiretos da Skill 06.

### W5 #234 — N43: sem estágio de indiretos em float na Skill 06

O estágio de custos indiretos da Skill 06 (antiga skill 07: ADM/TOP/LAB/QSMS/MOB em float, com bottom-up por roster, alojamento, a política DV4 e a dedução de MOB do pool) sai inteiro. Os indiretos de canteiro do preço exato vêm só da declaração N10.

Saem:
- os modelos `Indireto`, `Mobilizacao`, `IndirectoCostComponent`, `IndirectoCategoria` e `IndiretoSemanal`, e os campos canônicos `indiretos` e `indiretos_semanal`;
- a DV4, o orçamento de indiretos do otimizador e `calcular_custo_indireto_mob`;
- `INDIRETOS` do `relatorio.json`, as abas `INDIRETOS.DET` e `EQUIPE.INDIRETO.*`, os custos mensais em float do fluxo de caixa e o editor de indiretos da UI;
- a etapa de indiretos da comparação de benchmarks;
- `cobertura_funcao_suficiente`, que ficou sem uso.

A aba `INDIRETOS.RES` fica só com os KPIs do ledger exato. A N36.4 (razão indireto/direto declarada → `VAL-POL-INDIRETO` INFO NOT_EVALUATED) passa para a própria Skill 06.

### W5 #234 — N44: sem resolução de BDI em float na Skill 06

A precificação e a consolidação da Skill 06 resolviam uma tabela de BDI em float (`bdi_aplicado` > `tax_scenario` > `tabela_bdi` > alíquotas da jurisdição sobre `DEFAULT_BDI_TABELA`), validavam a faixa e a margem mínima e gravavam `tabela_bdi_efetiva`. Desde #223 nada disso era aplicado a preço. Saem `_resolve_bdi*`, `_bdi_regime.py`, `_consolidacao/_skill_helpers/_bdi_resolucao.py`, `VAL-POL-BDI`, `VAL-BDI-*`, `VAL-CONSOL-BDI-*`, o campo `tabela_bdi_efetiva`, a injeção de `aliquotas_bdi_jurisdicao` no runtime, o `bdi_aplicado` derivado na referência de benchmark e o `render_bdi` morto. O `PerfilBdiProjeto` em float (CLI/MCP `bdi-update`, congelamento, editor da UI) e `DEFAULT_BDI_TABELA` saem no PR seguinte.

### W5 #234 — N45: sem perfil BDI em ponto flutuante

O `PerfilBdiProjeto` (`tributario` + `lucro`) em float sai, junto com a tabela `TabelaBdi`/`DEFAULT_BDI_TABELA`, os cenários `TaxSimulationScenario`, os resolvedores, os encargos `EncargosRegime`/`DEFAULT_ENCARGOS` sem leitor e o `BDIOverride`. Do pacote `financial.bdi` fica só `DecomposicaoEquipamento`. A CLI `bdi update` e a ferramenta MCP `salvar_perfil_bdi` gravam só a declaração exata N9.1 e recusam `tributario`/`lucro` sem gravar nada. A UI perde o editor float e a seção "Salvar BDI". Um `bdi/perfil_bdi.json` antigo continua só identificado como legado: o preço exato fica não avaliado com motivo e nada é convertido.

### W5 #234 — N46: contrato de pool sem dinheiro em float

O `RecursoContrato` da Skill 05 fica só físico (quantidade contratada, span, demanda física, cadeias). Saem dele:
- a taxa unitária semanal e a sua decomposição;
- o custo total, o mob/desmob e o standby do contrato;
- as taxas de mob/desmob/ociosidade, a unidade de faturamento e o gap econômico.

Também saem o `custo_standby` das cadeias, o `custo_standby_total` do resumo de utilização e o `contrato_tipo_id` das equipes. O contrato não reescreve mais o `custo_total` da equipe pela parcela de machine-weeks: a N39.3 foi substituída. O `resource_costs` do spec RCPSP é ignorado, e `mob_cost` sai da comparação de algoritmos. A ociosidade entre usos continua decidida só pela tarifa P16 exata (N35/N40), e o dinheiro do pool é o da testemunha P16 (N19).

### W5 #234 — N47: sem análise de campanhas por dinheiro na Skill 04

O construtor de campanhas ADR-059 saiu: ele agrupava os usos de cada equipamento com um limite de gap derivado do `custo_mensal` em float da equipe. Saíram também `analise_campanhas` e `VAL-CAMP-01`. Esse era o único ponto em que o dinheiro legado da equipe decidia física. A aba `CAMPANHA.FROTA` agora lista as instâncias do contrato de pool da Skill 05 (entrada, saída, semanas ativas e ociosas, atividades), que seguem a tarifa P16 exata (N35) ou nenhuma ociosidade (N40). A campanha ADR-070 (exploração de configurações) não muda.

### W5 #234 — N48: cubo de roster real sem custo em float

O cubo de roster real (ADR-174) calculava em float o custo semanal de cada indivíduo e ativo real: salário, encargos, benefícios, insumos de RH do catálogo e aluguel. Não há livro exato para isso. Toda face da projeção (API `GET /cubo-roster-real/projecao`, MCP `explorar_roster_real`) responde agora `NOT_EVALUATED` com o motivo `ROSTER_SEM_LIVRO_EXATO`, sem linhas e com `totais` nulo. Saíram o construtor, o modelo do cubo e os cálculos `roster_custo_mo`, `roster_custo_equipamento` e `rh_custo_catalogo`. O roster continua no escopo como dado de entrada.

### W5 #234 — N49: equipes diretas sem dinheiro em float

A Skill 05 grava só a equipe física:
- funções (id, descrição, pessoas);
- equipamentos (id, descrição, unidades, consumo L/h, combustível);
- frentes, permanência, produtividade e regime.

Saíram salário, encargos, horas extras, aluguel, manutenção, diesel em R$, material, mob/desmob, `custo_total` e os agregados. Os canônicos antigos os descartam na leitura. Saiu também a reconciliação ADR-107 com o planejamento (`VAL-PLANEJAMENTO-OVERRIDE`).

Decisões do owner:
- **D5:** `VAL-MOB-LEADTIME-01` avisa sempre que falta `leadtime_mob_semanas`, sem teto em R$.
- **D6:** `TipoRecurso.custo_unitario_dia` é opcional e fica nulo nos tipos `FUNC-*`/`EQUIP-*` derivados.

Os leitores de benchmark (detalhamento direto, diffs, integridade, consolidação e resumo de discrepâncias) e o delta de custo dos cenários não leem mais esse dinheiro.

### W5 #234 — N50: consumo de combustível declarado e sem P_canonico

**Consumo (decisão D2).** O consumo em L/h de um equipamento da equipe vem só de declaração, nesta ordem:
- override do projeto;
- override da CPU;
- `consumo_litros_hora` do insumo no catálogo.

Ele não é mais derivado de `decomposicao_equip.custo_diesel_h / preco_diesel`, e `VAL-EQUIP-COMB-04` saiu. Sem declaração, o consumo fica nulo (não avaliado), com o aviso `VAL-EQUIP-COMB-03`, e o diesel físico desse equipamento é zero litro.

**P_canonico.** Saiu o diagnóstico da Skill 04 (NEP-029 D2), que calculava `custo_hora_equipe / PU_sbdi` em float. Com ele saíram `VAL-PROD-CANONICO`, `VAL-PROD-INCONSISTENCIA` e o input `taxa_encargos_mo`. O catálogo é imutável (N27), e o cronograma já usava o `valor_horario` declarado.

### W5 #234 — N51: referências de benchmark sem dinheiro em float

Os `benchmarks/data/*/referencia.json` ficaram físicos (decisão D3). Saíram:
- as taxas de BDI;
- os salários e custos dos indiretos;
- o preço unitário e os subtotais do planejamento;
- o snapshot venda/custo/margem do GOLDEN e as suas derivações.

Ficam os quatro totais do orçamento externo em `resultado.benchmark_confronto_referencia` (decisão D7). O gate do benchmark (#221) compara esses totais com a visão exata.

O loader não injeta mais `tabela_bdi`, `bdi_lucro_impostos` nem `categorias_config` na Skill 06, que já os ignorava. A projeção de referência vem só dos totais.

As análises de benchmark não comparam contra referência ausente:
- o confronto de etapas pula o campo sem valor;
- a pergunta Q3 da auditoria é `NAO_AVALIADO`.

### W5 #234 — N52: tipos e pools de recurso sem dinheiro em float

Saíram `TipoRecurso.custo_unitario_dia` e `RecursoPool.custo_aquisicao_total`, que nenhum leitor usava. Os canônicos antigos os descartam na leitura.

A Skill 03 não resolve mais o preço do insumo (`×8` por hora, `÷30` por mês) para o custo diário do tipo. A derivação de inputs do MCP grava só id, nome e categoria. O custo do pool é o da testemunha P16 (N19).

### W5 #234 — N53: planejamento físico, sem preço de catálogo em float

O `planejamento` da Skill 06 grava só item, CPU, quantitativo, ρ_i e β_i. O preço unitário de catálogo em float e o subtotal sem BDI saíram, junto com toda a resolução de preço do estágio: insumo, diesel regional, encargos, decomposição de equipamento e overrides de preço. Um override de preço é ignorado com `VAL-PLAN-OVR-IGNORADO`.

Mudanças de comportamento:
- A presença do item não depende mais de preço.
- β_i não divide mais preço nenhum.

O custo de catálogo por item é só o envelope exato do P21 (N22).

Leitores ajustados:
- Relatório da Skill 09: linha física; PDF e markdown mostram quantitativos.
- Excel: `PLANEJAMENTO` e `MEMORIAL.CATALOGO` mostram ρ_i e β_i; saem `DIRETOS.RES`, `MEMORIAL.MATERIAIS` e o nome `TOTAL_SEM_BDI`.
- Benchmark: a etapa 04 do diff é `NAO_AVALIADO`, e o checkpoint 04 → 06 sai.
- Extração de referências de catálogo: repassa só os campos físicos.

### W5 #234 — aceite

- **Inputs mortos removidos (D11).**
  - O contrato da Skill 05 não declara mais `preco_diesel`, `percentual_encargos` nem `percentual_encargos_mensalista`.
  - O runtime não injeta mais os defaults de encargos da jurisdição na Skill 05.
  - As fixtures do golden RFP (`spec.json` e `spec_sharing.json`) não trazem mais `custo_unitario_dia`, que a Skill 03 ignorava desde a N52.
- **Mudança de fingerprint.** As impressões digitais das entradas mudam: a dos dois cenários golden e a dos inputs normalizados de qualquer execução da Skill 05. Nenhum valor físico ou exato muda. O canônico golden é idêntico ao da N53, exceto ids e timestamps de execução, e os certificados golden seguem GO.
- **Resíduos.** Nenhum símbolo removido na W5 tem uso em código. Restam só menções históricas em docstrings e comentários.
- **Fora da W5, por decisão do owner:**
  - #314 (D9): o custo de mob em R$ do `MatchingOracle`, dormente porque os chamadores passam `mob_costs={}`.
  - #315 (D10): as ferramentas de autoria de catálogo com PU em float, incluindo o `geo_diesel_resolver`, sem leitor de produção desde a N53.

## LNS sem custo de mobilização (P23 N55, #314)

O `MatchingOracle` da ADR-075 §4.2, com seus custos de mobilização em R$ float, saiu, junto com `ActivityPlan` e `PerpetuationSolution`. Em produção ele sempre era construído sem custos: `C_mob` era 0, nenhum par concorrente era reportado, λ não passava de λ₀ e a segunda iteração lagrangiana repetia a primeira. O `LnsScheduler` agora faz explicitamente essa passada única de SSGS, priorizada por λ₀. Cronograma, makespan e viabilidade são idênticos: há paridade em 80 instâncias aleatórias contra o oráculo `lns_schedule_reference.py` e na linha de base anterior. O CP-SAT não muda.

## Autoria de catálogo sem PU em float (P23 N56, #315)

O calculador de PU em float (`pu_calculator`) saiu, junto com:
- a simulação CLT/PJ (`SimuladorEngenharia`, `catalog simulate`);
- o diesel regional (`geo_diesel_resolver`, `FuelPriceClient`);
- o modelo `DecomposicaoEquipamento` e o pacote `domain.models.financial`;
- a ferramenta MCP `calcular_pu_producao`;
- os parâmetros `alpha_clt`, `alpha_pj` e `preco_diesel` do `auditar_catalogo`;
- as colunas de custo simulado do exportador Excel;
- a re-conclusão de preço dos scripts de usinagem.

Fica a integridade física das composições, em `application/catalog/composition_integrity.py`. Ela checa as referências de funções, equipamentos e materiais, a presença de equipe e a produção horária positiva. O `merge --verify-pu` do CLI e o modo `integridade` do MCP a usam. Ela é idêntica à parte física do cálculo antigo, com paridade contra o oráculo `composition_integrity_reference.py`. O catálogo não muda: `decomposicao_equip` continua no dado e o modelo o ignora.

## Consumíveis pelo escopo exato Q (P23 N57, #288)

O preview P18C não soma mais o `qtd_executada` float semanal. O custo de cada consumível `PER_DELIVERED_UNIT` é `Q·coef·preço` sobre o quantitativo exato do item. O rateio semanal, que dá o tempo para a curva S e o caixa, entrega `Q·q_w/Σq` em racionais e soma `Q` por construção. A tolerância de fechamento continua apenas validando a saída do Skill04 e nunca chega ao ledger.

Efeito: uma alavanca sem mudança física dá delta exatamente 0. Nos RFPs golden, os resíduos ~10⁻⁹ do ranking N31 sumiram. No single, "+1 h/dia" e "7 dias/semana" empatam em −433126,32, e a ordem da N31.1 mantém "+1 h/dia" como recomendada. Os fingerprints P18/P20 mudam, e os certificados golden são reemitidos e seguem GO.
