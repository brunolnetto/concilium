# Execução das ondas do formalismo como DAG verificável

**Programa:** [epic #8](https://github.com/brunolnetto/concilium/issues/8).
**Manifesto:** [formalism_execution_dag.json](formalism_execution_dag.json).
**Validador:** [scripts/formalism_wave_dag.py](../../scripts/formalism_wave_dag.py).

## Decisão de execução (2026-10-24 UTC)

A execução foi paralelizada incorretamente: muitos PRs de ondas 1–3 foram integrados antes que a Onda 0 estivesse aceita. **Preservamos código e evidência já mergeados**, mas não tratamos essa antecipação como liberação da onda seguinte. Daqui em diante, um PR de onda futura pode permanecer como histórico, porém não se abre nova frente de implementação de produto enquanto a onda corrente não alcançar seu gate, salvo reparo crítico para restaurar CI que proteja a própria onda corrente.

Existem três relações diferentes:

- **Dependência de código**: pode permitir que infraestrutura preliminar de outra onda seja construída antecipadamente, mas ela não autoriza certificação.
- **Contexto de sequenciamento**: predecessores e ondas anteriores são sinais de ordem/relação técnica. Não são pré-condições administrativas para executar ou fechar outra issue. Se uma dependência técnica concreta afetar o critério local, ela deve aparecer como critério/teste da própria issue.
- **Dependência de PR**: o pacote indicado é trabalho necessário, mas não suficiente. Os PRs precisam estar **merged** na branch canônica com testes e revisão; seus critérios de aceite são conferidos separadamente, manualmente.

Assim, `merged(PR) != accepted(issue) != certified(project)`. O indicador de PRs preparados **não** é percentual de certificação.

## DAG

```mermaid
flowchart TD
    I9["#9 Notação e dimensões"] --> I10["#10 F(m) ✅"]
    I9 --> I12["#12 Calendário/Q–FS ✅"]
    I10 --> I11["#11 Identidades K/V, ζ/π"]
    I12 --> I11
    I9 --> I11
    I11 --> I13["#13 Regimes econômicos"]
    I9 --> W0["Gate Onda 0"]
    I10 --> W0
    I12 --> W0
    I11 --> W0
    I13 --> W0
    W0 --> I22["#22 Oráculo"]
    I22 --> I25["#25 CI de conformidade"]
    I22 --> W1["Gate Onda 1"]
    I25 --> W1
    W1 --> I14["#14 Fechamento físico"]
    I14 --> I15["#15 RCPSP validado"]
    I15 --> I16["#16 Pool"]
    W1 --> I18["#18 Consumo físico"]
    I16 --> I17["#17 K/V em Skill06"]
    I18 --> I17
    I18 --> I19["#19 Estoque"]
    I17 --> I20["#20 Diário financeiro"]
    I19 --> I20
    I20 --> I21["#21 Preço e BDI"]
    I21 --> W2["Gate Onda 2"]
    I14 --> W2
    I15 --> W2
    I16 --> W2
    I17 --> W2
    I18 --> W2
    I19 --> W2
    I20 --> W2
    W2 --> I23["#23 Certificado V1–V6"]
    I23 --> I24["#24 E2E diferencial"]
    I24 --> I26["#26 Anti-drift"]
    I26 --> W3["Gate Onda 3 / epic #8"]
```

A visualização é intencionalmente simplificada; o **JSON é a fonte de verdade** para todas as arestas e pacotes. Não criar dependências reversas da onda 0 para certificação global #23/#26: cada issue fecha seu contrato **local** com provas locais; o certificado de projeto completo pertence às ondas posteriores.

## Gates por onda e próxima fila executável

| Onda | Abertura | Gate de conclusão | Pacotes a concluir |
| --- | --- | --- | --- |
| **0 — formalismo matemático** | imediata | **#9, #10, #11, #12, #13 todas concluídas** | P09-C [#86](https://github.com/brunolnetto/concilium/pull/86) já integrado; P09-D [#87](https://github.com/brunolnetto/concilium/pull/87) integrado; P09-E [#88](https://github.com/brunolnetto/concilium/pull/88) exige proveniência de aliases e paridade semântica, P11-A → P11-B, P13-A → P13-B |
| **1 — oráculo e CI** | paralela | #22 e #25 avaliadas localmente | P22-B → P22-C → P25-C; #25 não congela outras issues |
| **2 — execução física/econômica** | paralela, respeitando dependências técnicas reais nos testes | aceite independente de cada #14–#21 | re-resolução #15, paridade #16/#18, P17-C e P19-C → P20-B/C → P21-A/B |
| **3 — certificado e regressões** | paralela quando houver insumos suficientes | #23/#24/#26 aceitas localmente; certificado global somente em #23 | P23-B/C → P24-A/B → P26-A/B; fechar epic sob prova E2E |

### Definição precisa do próximo vértice

**Fila sugerida (não exclusiva): #15**. #15 [#28](https://github.com/brunolnetto/concilium/pull/28), P09-B [#43](https://github.com/brunolnetto/concilium/pull/43) e P09-C [#86](https://github.com/brunolnetto/concilium/pull/86) estão mergeados; P09-D [#87](https://github.com/brunolnetto/concilium/pull/87) integrado e P09-E [#88](https://github.com/brunolnetto/concilium/pull/88) **pendente e obrigatório** no manifesto. Falta o aceite dimensional *completo*: inventário versionado **símbolo → unidade → fonte → saída**, classificação de equações normativas x hipóteses x pendências, contraprovas e paridade MD/RESUMIDO/TeX. Uma equação ainda inválida deve permanecer explicitamente pendente em #11/#13 e fora do universo declarado como **normativo válido**. Não satisfazer #9 por alterar somente um checklist.

**Outras frentes podem avançar em paralelo.** #11: provar as identidades econômicas e desempenho para semana parcial, múltiplas semanas, custo por presença K e por consumo V; executar falsificadores incluindo `F(m)` saturado e BDI por categoria. Não iniciar P13-B antes de fechar o contrato matemático #11.

#13: separar baseline de standby integral, variante idle/off com tarifa e variante de consumo ocioso/desperdício, selecionadas explicitamente; ausência/incompatibilidade não implica custo zero. Fechar W0 só com os três critérios localmente demonstrados e #10/#12 já concluídas.

## Uso do validador e limites

```bash
python scripts/formalism_wave_dag.py
GH_TOKEN="$(gh auth token)" python scripts/formalism_wave_dag.py --live
GH_TOKEN="$(gh auth token)" python scripts/formalism_wave_dag.py --live --require-close 9
```

- **Primeira chamada:** valida esquema, 18 nós, 65 pacotes, direção das arestas e aciclicidade sem rede.
- **Segunda:** consulta as issues e os PRs reais; informa onda ativa, nós executáveis e bloqueios. Requer autenticação para repositório privado. Falha de autenticação/snapshot incompleto não se converte em PASS.
- **Terceira:** falha se os pacotes obrigatórios da issue não estiverem *merged*. Predecessores e ondas anteriores são reportados como contexto, nunca como bloqueio. Mesmo preflight positivo **não fecha issue automaticamente**: os critérios de aceite, checks do HEAD e revisão têm de ser avaliados por quem integra.
- Fechamentos em qualquer ordem são preservados. A ordem histórica é informativa e não cria bloqueio retroativo.
- A DAG **não** substitui o validador numérico nem um certificado GO; esses dependem de #22/#23. #25/#26 seguem como tarefas de governança independentes; indisponibilidade de CI hospedado ou credenciais externas não congela o trabalho local validável.

Mudanças posteriores na matriz exigem PR de governança, teste de aciclicidade e atualização simultânea da epic.


## Cumulative PR integration and branch ancestry

A package's `packages[].prs` may include both its implementation PR and a cumulative
integration PR when the implementation was merged into a predecessor feature branch
rather than directly into `main`. For the 29–30 October stack, PR #151 is the
required main-branch integration for P14-F, P15-E/F, P16-F, P18-D/E and P19-C.
The source PRs remain listed as historical package evidence; PR #151 prevents a
feature-branch merge from being mistaken for delivery on `main`. P14-D also
requires its merged manual-scope correction PR #146, and P18-C3 requires merged
hardening PR #147.

The retired plan-only PRs #108–#119 remain historical planning records only.
They must not be reopened or reused as implementation PRs. P23-B/C were later
bound to PR #192 and P24-A/B to PRs #199/#205 (both merged; #24 closed on
2026-11-14). Only P26-A/B remain empty until actual implementation PRs are
created and merged.


## Política vigente — execução sem bloqueios rígidos (2026-10-31)

Esta seção prevalece sobre qualquer texto histórico acima que condicione uma onda ao fechamento de outra.

1. `blocked_by` registra relação técnica/sequenciamento e produz avisos; não impede iniciar, validar ou fechar issue.
2. O fechamento local exige: critérios da própria issue demonstrados; pacotes de implementação obrigatórios integrados à branch canônica; testes pertinentes e revisão satisfatórios; evidência registrada na issue.
3. Um preflight positivo confirma somente que os pacotes registrados estão integrados. Não substitui aceite humano nem prova numérica.
4. #25 permanece aberta até cumprir seu próprio contrato. CI hospedado indisponível por billing e deployment dependente de identidade externa não congelam outras issues.
5. #23 é o contrato separado para certificado global V1–V6. Fechar #14–#21 individualmente não declara PROJECT_GO.

O validador reporta predecessores/ondas abertas como contexto consultivo. `ready_to_execute` considera toda issue aberta executável; `closure_preflight` verifica apenas a integração dos pacotes da própria issue. A aceitação permanece deliberadamente `null` no relatório automático e exige revisão independente.


## Epic de continuidade fora das ondas — #206 (2026-12-03)

Por decisão do proprietário (2026-12-03), [#206](https://github.com/brunolnetto/concilium/issues/206)
(remoção do caminho financeiro legado) é sub-issue nativa de #8: a epic #8 só fecha
depois de #206, além de #25 e #26. #206 **não** é uma onda desta DAG e não é verificada por
`scripts/formalism_wave_dag.py`; o manifesto só a registra em `follow_on_epics`. Seu
acompanhamento (W3–W5) está nas sub-issues nativas do GitHub (#221–#234).
