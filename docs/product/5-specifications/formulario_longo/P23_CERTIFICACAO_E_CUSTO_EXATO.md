# Certificação P23 e custo contratual exato por atividade (normas complementares)

**Estado:** decisões normativas aprovadas pelo proprietário em 2026-11-13 (#23), registradas como suplemento de §XIII/§XIV sem alterar o texto de `FORMALISMO_LONGO.md`. Exigem revisão no PR que as introduz. Oráculos independentes: `tests/reference_formalism/catalog_envelope_reference.py`, `tests/reference_formalism/activity_cost_reference.py`; vetores: `catalog_envelope_v1.json`, `activity_cost_reconciliation_v1.json`.

## N1 — [V6] calendário viável

[V6] de §XIV.9 ("a busca de \(N_i\) convergiu sem sinalização de inviabilidade") é satisfeita por **uma** testemunha P15 auditada (status e auditoria PASS, ao menos uma tentativa) vinculada à impressão digital do cronograma corrente. A exaustão do domínio de inícios declarado é exigida **somente** para provar inviabilidade: busca inviável incompleta é UNKNOWN; busca inviável exaurida é FAIL; testemunha não vinculada ao cronograma corrente é UNKNOWN.

## N2 — [V2] base do BDI é \(C^{cat}\) derivado

\(\mathrm{BDI}=P/C^{cat}-1\) (§XIV.8) é taxa derivada. \(C^{cat}=\sum_i Q_i\gamma_i^{cat}/\rho_i\) é calculado do catálogo resolvido:

\[
c_r=\frac{V_r^{mensal}}{s_{mes}\,d_i\,h_i}\ \ (\text{EQ/MO mensal}),\qquad c_r=\text{preço horário}\ \ (\text{EQ/MO por hora}),\qquad s_{mes}=\tfrac{1461}{336},
\]
\[
C_i^{cat}=\frac{Q_i}{\rho_i}\sum_{r\in\text{equipe}} c_r n_r\;+\;Q_i\sum_g \kappa_g^{out}p_g ,
\]

com a equipe e \(\rho_i\) do registro de produção e \(\kappa_g^{out}\) por unidade entregue da CPU. Bases declaradas (catálogo e regulatória) devem ser **iguais** a \(C^{cat}\); qualquer diferença rejeita a evidência de preço (fail closed). O piso regulatório permanece entrada explícita com fonte.

## N3 — GO exige execução sem erro

Um certificado só é GO se, além de todos os gates PASS e fontes presentes em escopo RFP, a execução avaliada não tiver habilidade em ERRO/EXCEPTION. Erros de habilidade não provam violação formal: o resultado é NOT_CERTIFIABLE, com os erros como razões incluídas na impressão digital. FAIL comprovado permanece NOGO.

## N4 — custo contratual exato por atividade

Quando **toda** a equipe padrão de uma atividade (equipamentos e funções) está coberta por contratos com testemunha P16 exata, o custo contratual da atividade por categoria \(k\in\{MO,EQ\}\) é

\[
C_i^{K,k}=\sum_{c:\,cat(c)=k}\Big(\tau_c^{ativo}\cdot\big|\{j:\ \text{semana ativa de }c\text{ possuída por }i\}\big|\;+\;\sum_{h\in H_c}L_h\,\frac{n_{hi}}{\sum_{i'}n_{hi'}}\Big),\qquad L_h=\tau_c^{ocioso}\,s_h+c_c^{mob}+c_c^{demob},
\]

onde \(\tau_c^{ativo}\) e \(\tau_c^{ocioso}\) são as tarifas semanais ativa e ociosa, \(H_c\) as cadeias da testemunha P16 (cada cadeia = uma contratação de uma unidade), \(s_h\) as semanas ociosas da cadeia, \(n_{hi}\) as semanas ativas que a cadeia trabalhou para \(i\) (`activity_by_week`) e \(L_h\) o custo de ciclo de vida da cadeia. **Propriedade por cadeia (#206):** o standby e a mobilização/desmobilização de cada contratação vão às atividades que ela serviu, na proporção das semanas trabalhadas — evidência tipada instância/atividade (P11B), sem partições de custo persistidas. As cadeias devem reproduzir exatamente \(S_c=\sum_h\tau_c^{ocioso}s_h\) e \(M_c=|H_c|(c^{mob}+c^{demob})\) da testemunha; caso contrário a atividade não é avaliável. A alocação conserva o total do pool (\(\sum_i C_i^{K}=C^{pool}\)). Evidência: oráculo `activity_cost_reference.py` (protocolo `formalism-activity-cost/2`) e vetor `activity_cost_reconciliation_v2.json`, com paridade de produção. É a grandeza reconciliada pelo P17-C. O resumo de utilização do contrato reporta as semanas-máquina ativas e de standby e o custo de standby da testemunha (auditados por [V3]). Cobertura parcial **não** é completada nem zerada: a atividade mantém o modelo legado e o P17-C permanece NOGO.

## N5 — diagnóstico [D2] sobre razões exatas

Para atividades cobertas por N4, \(R_i=C_i^{op}/C_i^{cat}\) usa \(C_i^{op}=C_i^{K}\) (N4) \(+\) custo exato de consumo P18 da atividade, e \(C_i^{cat}\) de N2. O alerta de "frentes necessárias" usa \(R_i\) com os mesmos limiares (AVISO > 1,25; ERRO > 1,5); a estimativa legada "autônoma" só vale para atividades não cobertas.

## N6 — atividade sem consumíveis (P18)

O custo variável exato \(C_i^{V,op}=\sum_{g,j}p_gU_{gij}\) exige evidência por bem. Uma atividade **sem** linhas de consumo por unidade entregue só é certificável se a CPU declarar explicitamente `consumiveis_declarados = {status: "NENHUM", justificativa, fonte}`; então \(C_i^{V,op}=0\) por declaração auditável (registrada em `declared_no_consumables` do registro P18 e usada em \(R_i\), N5). A declaração é rejeitada se contradita por linhas de consumo da CPU ou por consumo horário (`consumo_litros_hora`) ou materiais na equipe da produção. Ausência de BOM sem declaração permanece fail closed: "não informado" nunca equivale a "não consome".

Consumo **horário** continua exigindo horas de operação observadas (`OBSERVED_OPERATION`, §IX): não se converte L/h em coeficiente por unidade via \(q/\rho\) nem pelo tempo inferido de \(F(m)\). Em planejamento (RFP), CPUs com consumo só horário não são certificáveis até que o catálogo traga coeficientes por unidade entregue com fonte.

## N7 — frentes a partir da composição da equipe

Com a composição de **uma** frente conhecida (equipe padrão da produção, \(a_{ig}^{front}\)), o número de frentes que uma alocação \(x_g\) sustenta é \(m=\min_g\lfloor x_g/a_{ig}^{front}\rfloor\) sobre os recursos da equipe presentes na alocação, coerente com \(a_{ig}(m)=m\,a_{ig}^{front}\) e \(d_{gj}=\sum_i a_{ig}(m_{ij})\) (CAPACIDADE_E_RECURSOS). Somar unidades heterogêneas (ex.: 1 usina + 2 carregadeiras + 1 gerador + 3 serventes = 7) é proibido: programaria a vazão de sete frentes sobre uma usina contratada (capacidade fictícia). Recursos fixos da atividade (infraestrutura compartilhada) não escalam com \(m\). Sem composição conhecida mantém-se o legado (tipos-equipe somados). Evidência: vetor `per_front_team_units_scale_with_fronts` em `physical_calendar_v1.json`; o E2E ouro verifica \(m_{ij}\,a_{ig}^{front}=d_{gj}\) contra a testemunha P16.

**N7.1 — a mesma regra a jusante do cronograma (#206).** O número de frentes de uma atividade fora do Skill04 é o pico \(\max_j m_{ij}\) materializado no cronograma (semanas de rampa com \(n_{max}\cdot f\) arredondam para \(n_{max}\)); nunca \(\sum_g x_g\) das unidades atribuídas. Isso vale para o dimensionamento do Skill05 (`num_equipes_base`) e para a inferência de pool do Skill04 (\(e_{ir}=m_i\,a_{ir}^{front}\), ADR-091 D4), cuja demanda era inflada por \(\sum_g a_g^{front}\) (ex.: 7 usinas para uma frente). A demanda do pool é \(d_{gj}=\sum_i m_{ij}\,a_{ig}^{front}\) por tipo. Evidência: vetor `pool_demand_from_fronts_v1.json` (oráculo independente `pool_demand_reference.py`) com paridade de produção. Pendente sob #206: o fallback do Skill04 que soma tipos-equipe quando a composição da produção é desconhecida — pela decisão de não manter legado, passa a não avaliável.

## N8 — tarifa P16 de todo projeto: taxa de catálogo + termos contratuais declarados (#206)

Não existe caminho financeiro estimado: o custo contratual de um recurso só existe pela testemunha P16, e a tarifa dessa testemunha tem duas origens, nunca misturadas com inferência.

**Taxa ativa (derivada, exata).** \(\tau_g^{ativo}=c_g\,d\,h\), com \(c_g\) a mesma taxa horária de catálogo do envelope \(C^{cat}\) (§XIV.2): preço mensal \(V_g^{mensal}/s_{mes}\) (\(s_{mes}=1461/336\)) ou preço horário \(\times\,d\,h\). É um racional exato; **não** se arredonda a centavos antes da agregação (CONVENCOES §5) — as tarifas P16 aceitam decimal finito ou racional `a/b`, nunca ponto flutuante. Unidade de preço diferente de `mes`/`h`, recurso ausente do catálogo ou tipo não contratual (≠ EQ/MO) ⇒ contrato desconhecido.

**Termos contratuais (declarados).** Regime de standby, mobilização, desmobilização e gap ocioso máximo não constam do catálogo e não se inferem (P13-A). O projeto declara um **padrão** e, onde diferir, **sobreposições por tipo de recurso**, mescladas campo a campo: `regime` ∈ {`FULL_RATE_STANDBY` (\(\tau^{ocioso}=\tau^{ativo}\)), `DISCOUNTED_STANDBY` (exige `idle_week` declarada \(<\tau^{ativo}\))}, `mobilize`, `demobilize` (racionais exatos; zero só quando declarado), `max_idle_gap` (inteiro ≥ 0) e `source` (procedência). Uma sobreposição pode declarar `active_week` (tarifa contratada), que substitui a taxa de catálogo com sua procedência. `EXPLICIT_OFF_HIRE` ainda não é suportado ⇒ desconhecido.

**Falha fechada.** Qualquer campo ausente, inexato (float) ou inconsistente torna o recurso `UNKNOWN_CONTRACT`: não se produz tarifa, e toda grandeza que dependa do custo desse recurso é `NOT_EVALUATED` — nunca zero, nunca estimativa.

Evidência: oráculo independente `contract_tariff_reference.py` e vetor `pool_contract_tariff_v1.json`; paridade de produção (`p16_tariff_derivation.py`); as tarifas declaradas à mão nos projetos ouro são exatamente o arredondamento a centavos (half-even) da taxa derivada, para os 9 recursos.

**N8.1 — `rcpsp_spec` por recurso derivado dos dados do projeto (#206).** Quando o chamador não fornece `rcpsp_spec` (nem contagens manuais de equipes), os Skills 04 e 05 derivam a especificação por tipo de recurso do que o projeto já declara: `required_resources` de cada atividade = equipe padrão da produção por frente (\(a_{ig}^{front}\), N7); `duration_weeks` = duração nominal de uma frente \(\lceil Q_i/(\rho_i\,d\,h)\rceil\); `resource_pool` = disponibilidade física **explicitamente configurada** (Skill03), restrita aos tipos usados, que deve cobrir ao menos uma frente de cada atividade. As precedências vêm da EAP. As tarifas P16 dessa especificação são as de N8 (taxa de catálogo + `contract_terms` declarados do projeto). Nada é inferido: CPU, produção, composição, taxa ou cobertura de pool ausentes impedem a derivação (motivos reportados em `VAL-RCPSP-NAO-DERIVAVEL`); tipos sem termos contratuais completos ficam sem tarifa (`VAL-P16-CONTRATO-DESCONHECIDO`) e o custo não é avaliado. Enquanto o caminho legado existir, a derivação por "família de equipe" só permanece quando a derivação por recurso não é possível.

Evidência: oráculo `pool_spec_reference.py` e vetor `pool_spec_from_project_v1.json` com paridade de produção; a especificação derivada é idêntica à escrita à mão nos dois projetos ouro (equipe por frente, durações, pool); E2E `test_formalism_golden_derived_inputs.py`: com os termos declarados o projeto ouro certifica GO sem `rcpsp_spec` escrito à mão e com todas as fases conferidas pelos oráculos; com tarifas só derivadas certifica com racionais exatos; sem termos declarados nada é estimado.

## N9 — preço exato de todo projeto: camadas de markup declaradas no perfil (#206)

O P21 precifica o livro exato P20 apenas com entradas declaradas. Quando o projeto não fornece `p21_pricing_evidence`, a declaração vem do bloco `precificacao_exata` do perfil da construtora (padrão do projeto) e do envelope de catálogo derivado.

**Camadas, não uma taxa.** Cada linha da `tabela_bdi` declara, em decimais exatos, as três camadas do markup da sua categoria e a sua `natureza` (`servico` ou `fornecimento`): *overhead* (\(AC\), \(R{+}S{+}G\), \(DF\)), *lucro* (\(L\)) e *tributos* sobre o preço (\(t_x\), \(T=\sum_x t_x<1\)). O preço de um custo \(C\) segue a estrutura do Acórdão TCU 2622/2013-Plenário,
\[
P=\frac{C\,\big(1+(AC+R{+}S{+}G)\big)(1+DF)(1+L)}{1-T},
\]
e decompõe-se exatamente, na ordem em que a fórmula o constrói:
\[
O^{AC}=C\,AC,\quad O^{RSG}=C\,(R{+}S{+}G),\quad O^{DF}=C\,(1+AC+R{+}S{+}G)\,DF,\quad
\Lambda=C\,(1+AC+R{+}S{+}G)(1+DF)\,L,\quad \Theta_x=t_x\,P,
\]
com a identidade \(C+O^{AC}+O^{RSG}+O^{DF}+\Lambda+\sum_x\Theta_x=P\). O markup da categoria é consequência das camadas, \(\beta=P/C-1\); `bdi_by_category` deve coincidir exatamente com ele. **As camadas são obrigatórias em toda declaração P21** — a do perfil e a escrita à mão (`p21_pricing_evidence.markup_layers`, as cinco categorias): uma taxa plana `bdi_by_category` sem camadas não é uma declaração de preço e nada é precificado. Linhas: MO ← `mao_obra`; EQ ← `servicos` (equipamento operando dentro de um serviço recebe as camadas do serviço — não há mistura locação/manutenção; BDI reduzido só para mero fornecimento, Súmula TCU 253); MAT ← `material`; COMB ← `diesel`; IND ← `indireto`.

**Instancial e agregado.** Todas as parcelas são lineares em \(C\): as mesmas taxas decompõem um lançamento do livro P20 (nível instancial) ou qualquer agregado de lançamentos — contrato, atividade, semana, categoria, projeto — por simples soma. O resultado traz a decomposição por categoria e total em `resultado.markup_layers`, e ela deve reconstruir o custo P20 e o preço P21.

**Margem mínima como critério construtivo.** \(P-C\) contém overhead, tributos e lucro; compará-lo a uma margem mínima mistura camadas. Com as camadas identificadas, o mínimo do perfil (`faixa_margem_aceitavel.min`) é um critério sobre a **contribuição da camada de lucro ao preço**, \(\Lambda^{tot}/P\ge m_{min}\), com \(\Lambda^{tot}\) somado sobre o custo operacional direto e indireto. Como o preço só existe construído por camadas, o gate PROFITABILITY tem **um único critério**: exige \(P>C\) e, havendo mínimo declarado, \(\Lambda^{tot}/P\ge m_{min}\). A razão \((P-C)/P\) é apenas reportada (`realized_margin`) e nunca é comparada ao mínimo; duas declarações com o mesmo \(\beta\) e camadas diferentes têm o mesmo preço e resultados diferentes neste gate (ex.: \(AC=10\%,\ L=2/11\) e \(AC=25\%,\ L=4\%\) dão ambos \(\beta=3/10\); a camada de lucro é \(2/13\) do preço no primeiro e \(1/26\) no segundo).

**Piso de BDI por categoria e agregado ponderado.** O perfil declara o piso por natureza, com fonte — no perfil Mendes Lobo, o 1º quartil da Tabela 2 do Acórdão 2622/2013: serviços por tipo de obra (rodovias e ferrovias 19,60%; saneamento 20,76%) e mero fornecimento 11,10% — política da empresa que referencia o TCU; o acórdão define faixas referenciais, não mínimo legal. Cada categoria é comparada ao piso da sua natureza (categorias abaixo do piso são reportadas em `bdi_below_category_floor`), e o piso agregado do gate V2 é a média ponderada pela composição de catálogo,
\[
\underline{\beta}=\frac{K^{cat}\,\underline{\beta}^{MO/EQ}+V^{cat}\,\underline{\beta}^{MAT/COMB}}{C^{cat}},
\]
com \(K^{cat}\) e \(V^{cat}\) os blocos contratual e consumível do envelope (N2); MO/EQ e MAT/COMB devem partilhar o piso, pois o envelope não os separa.

**Demais termos.** Escopo de estoque: `escopo_estoque` (`NO_INVENTORY` no perfil Mendes Lobo: material orçado como consumido). Base de catálogo e base regulatória: \(C^{cat}\) derivado, com a impressão digital do envelope como base comum. O livro de consumo exato (P18) roda sempre que todo contrato do pool tem testemunha P16 (um booleano explícito do chamador é respeitado).

**Falha fechada.** Bloco ausente, declaração sem `markup_layers` (taxa plana), linha, camada ou natureza faltando, taxa de camada negativa, número em ponto flutuante, tipo de obra sem piso declarado, \(T\ge1\), markup diferente do das camadas, camadas que não reconstroem custo e preço, ou \(C^{cat}\) não derivável ⇒ o preço fica não avaliado (`VAL-P21-NAO-AVALIADO`), nunca estimado. Não há tabela padrão no código para o caminho exato.

Evidência: oráculos `bdi_tcu_reference.py` / `economic_bdi_tcu_v1.json` (fórmula, incluindo o caso que distingue soma de produto) e `markup_layers_reference.py` / `economic_markup_layers_v1.json` (decomposição, participação do lucro, piso ponderado; o conjunto de camadas dos projetos ouro — suposição de fixture, \(\beta=3/10\), lucro \(2/13\) do preço —, o mesmo \(\beta\) com lucro \(1/26\), e custo sem camadas declaradas ⇒ sem preço), com paridade de produção e a prova de linearidade (instancial = agregado); testes do gate para o critério da camada de lucro (único; sem camada de lucro o gate não é avaliado); falsificadores E2E dos projetos ouro (declaração sem camadas ⇒ sem preço, nunca GO; mesmo \(\beta\) com camada de lucro abaixo do mínimo ⇒ NOGO só por PROFITABILITY); E2E `test_profile_prices_the_exact_ledger_with_nothing_hand_written`: o projeto ouro sem nada escrito à mão chega a uma decisão exata e atribuível por camada — com as camadas declaradas (material e diesel: só 4% de lucro) o preço é 94,23% custo, 0,62% overhead, 4,14% lucro e 1,02% tributos; MAT e COMB ficam abaixo do piso de fornecimento, o BDI (9,35%) abaixo do piso ponderado (≈11,6%) e a camada de lucro abaixo de 6%: NOGO só por V2 e PROFITABILITY.

**N9.1 — declaração do projeto sobre as camadas do perfil: tributos e lucro (#206).** A `tabela_bdi` do perfil é o padrão da construtora; a incidência tributária e o lucro são do **projeto** (ADR-023 §D6–D7: regime, município, negociação comercial). O projeto pode declarar, em decimais exatos, a entrada `bdi_projeto_exato` do Skill06:

```json
{"schema": "concilium.projeto.bdi-exato.v1",
 "fonte": "perfil BDI do projeto v2 — ISS 2% (lei municipal)",
 "linhas": {"mao_obra": {"l": "0.08",
                         "tributos": {"iss": {"aplicavel": true, "aliquota": "0.02"},
                                      "cofins": {"aplicavel": false}}}}}
```

*Fusão campo a campo.* Para cada linha \(r\) da `tabela_bdi` e cada campo declarado pelo projeto,
\[
L_r^{ef}=\begin{cases}L_r^{proj} & \text{se o projeto declara } l\\ L_r^{perfil} & \text{caso contrário}\end{cases}
\qquad
t_{x,r}^{ef}=\begin{cases}0 & \text{se o projeto declara } x \text{ não aplicável}\\ t_{x,r}^{proj} & \text{se o projeto declara } x \text{ aplicável}\\ t_{x,r}^{perfil} & \text{caso contrário,}\end{cases}
\]
e \(AC\), \(R{+}S{+}G\), \(DF\) e a `natureza` são **sempre os do perfil**: overhead é da empresa e o piso segue a natureza da linha, nenhum dos dois é sobreponível por projeto. A declaração é esparsa — só os campos nomeados mudam; uma linha ou tributo não nomeado permanece o do perfil, e as linhas são independentes (declarar `mao_obra` não altera `servicos`, logo não altera EQ). O perfil deve estar completo por si: o projeto substitui campos, não preenche lacunas.

*Consequências, não novas entradas.* As camadas efetivas por categoria são as de N9 calculadas sobre as linhas fundidas; `markup_layers`, `bdi_by_category` (\(\beta=P/C-1\) das camadas efetivas), a decomposição instancial/agregada e o critério da camada de lucro derivam delas sem outra regra. Os pisos por categoria e o piso agregado ponderado não mudam com a declaração do projeto.

*Proveniência.* A declaração P21 registra em `markup_layers_provenance`, para cada categoria e cada campo de camada (`ac`, `rsg`, `df`, `l` e cada tributo), a origem `profile` ou `project`, a referência da tabela do perfil e, havendo declaração do projeto, a sua `fonte` e a impressão digital SHA-256 do JSON declarado; o resultado a expõe em `resultado.markup_layers.provenance`. Um campo atribuído ao projeto sem referência do projeto (ou o inverso) é inconsistente.

*Falha fechada.* Linha ou tributo desconhecidos, campo que a linha do perfil não tem, tentativa de sobrepor overhead ou `natureza`, número em ponto flutuante, valor negativo, `aplicavel` não booleano, tributo aplicável sem alíquota, tributo não aplicável com alíquota (seria ignorada), declaração ou linha vazia, `fonte` ausente ou \(T^{ef}\ge 1\) ⇒ não há declaração e o preço fica não avaliado (`VAL-P21-NAO-AVALIADO`, com o motivo). O `PerfilBdiProjeto` legado (ADR-023), que guarda alíquotas e lucro em ponto flutuante, **não é convertido**: se o chamador o fornece (`bdi_perfil`/`perfil_bdi`) sem `bdi_projeto_exato`, o projeto tem termos próprios que o caminho exato não pode ler e o preço exato fica não avaliado, em vez de ser calculado com o padrão da empresa. `bdi_projeto_exato` junto de um `p21_pricing_evidence` escrito à mão (que já declara as suas camadas) ou sem os livros exatos habilitados também é reportado e não é usado.

*Persistência e injeção.* A declaração do projeto é salva em decimais exatos (strings), ao lado do perfil legado e com o mesmo esquema de versões: `bdi/perfil_bdi_exato.json` (cabeça), `bdi/perfil_bdi_exato_v{NNN}.json` (retrato imutável de cada versão, com `versao`, `content_hash` = SHA-256 do JSON declarado, `confirmado_por`, `confirmado_em`, `motivo_revisao`) e, da versão 2 em diante, `bdi/perfil_bdi_exato_diff_v{NNN}.json` (campos alterados; `motivo_revisao` obrigatório). Gravam-na a ferramenta MCP `salvar_perfil_bdi` (parâmetro `declaracao_exata`) e o comando `concilium bdi update --from-file` (arquivo com o schema `concilium.projeto.bdi-exato.v1`), ambos validando com o mesmo código da fusão antes de gravar: declaração inválida não é salva e o motivo é devolvido; a cabeça adulterada (hash divergente) não é sobrescrita e um retrato existente nunca é substituído. O arquivo exato **só** é escrito a partir de strings exatas — nunca a partir do modelo em ponto flutuante (`tributario`/`lucro`), que continua servindo apenas ao estágio legado. Ao preparar as entradas do Skill06, o runtime carrega a cabeça e a entrega como `bdi_projeto_exato`; uma entrada explícita do run (`bdi_projeto_exato` ou um `p21_pricing_evidence` escrito à mão) prevalece. Se o projeto tem apenas o perfil legado em ponto flutuante (`bdi/perfil_bdi.json`), ou se o arquivo exato salvo está danificado, **nada é convertido nem suposto**: o preço exato fica não avaliado (`VAL-P21-NAO-AVALIADO`) com o motivo, que pede para salvar de novo o perfil em forma exata — nunca é calculado com o padrão da empresa. A impressão digital registrada em `markup_layers_provenance.project` coincide com o `content_hash` da versão salva.

*Interfaces.* Toda interface que mostra o BDI do projeto mostra o que o preço exato lê, a partir de um único status (`project_bdi_exact_status.exact_project_bdi_status`, sem regra nova: o estado e o motivo são os de `load_exact_project_bdi`, as camadas as de `profile_effective_layers`, a mesma função que `profile_pricing_terms` usa): `EXATO` (versão, `confirmado_por`, data, `content_hash`, campos declarados e, por categoria, as camadas fundidas com a origem `profile`/`project` de cada campo e o markup resultante), `SOMENTE_LEGADO` e `DANIFICADO` (preço exato não avaliado, com o motivo e a instrução para salvar de novo em forma exata) ou `NENHUM` (valem as camadas do perfil). São elas o comando `concilium bdi show`, as rotas `GET`/`POST /api/projects/{id}/bdi-exato` e o editor de BDI da UI, que lê e grava por essas rotas com campos de texto — nenhum widget numérico, nenhum valor passa por ponto flutuante —, exige `confirmado_por` e, a partir da versão 2, `motivo_revisao`, e devolve o motivo de toda recusa. Ao gravar pela API a declaração é validada já fundida sobre as linhas do perfil do contexto do projeto, quando ele é resolvível e completo (senão vale a verificação estrutural e exata do armazenamento). Valores exatos são exibidos como decimal finito ou `p/q`; a única aproximação é a percentagem do markup, sempre rotulada como aproximada e nunca reutilizada. Os valores em ponto flutuante do perfil legado não são exibidos por `bdi show`; o editor em ponto flutuante da UI permanece apenas para o estágio legado (overrides `bdi_aplicado`/`tabela_bdi`/`tax_scenario` do Skill06), rotulado como legado e não usado pelo preço exato, e não escreve o arquivo exato.

Evidência: oráculo independente `project_markup_merge_reference.py` e vetor `economic_project_markup_merge_v1.json` (ISS negociado de 5% para 2%: \(T\) 9,73% → 6,73%, preço de 100 de 1172731/9027 para 1172731/9327; lucro negociado com ISS não aplicável; linha de fornecimento que passa a ter COFINS/PIS; ausência de declaração = perfil; agregação por soma; casos de falha), com paridade de produção em `test_project_markup_merge.py` (fusão, proveniência, consistência `bdi_by_category` = \(\beta\) das camadas fundidas, transporte no Skill06) e em `test_project_bdi_exact_store.py` (validação ao salvar, versões e diff, precedência da injeção, projeto só com perfil em ponto flutuante ⇒ não avaliado, e a declaração salva alterando o resultado por camadas através do Skill06).
## N10 — indiretos de canteiro: diário exato de linhas declaradas (#206)

Administração local, topografia, laboratório, QSMS e mobilização de canteiro (Parte XII) são custo real do projeto. No caminho exato eles só existem quando **declarados**: o dimensionamento legado (faixas de valor de venda, proporções por frente ou por efetivo, verbas fixas no código, valores em ponto flutuante) não é fonte de nenhum número exato, e nada é estimado na sua ausência.

**Escopo obrigatório.** Todo projeto declara `site_indirects_scope` = {`status`, `source`, `reference_id`, `fingerprint`}, nas mesmas convenções do escopo de estoque (`inventory_scope`): `DECLARED` — o projeto tem indiretos de canteiro e o bloco `site_indirects` os traz; ou `NO_SITE_INDIRECTS` — o projeto declara, com fonte, que não os tem, e o bloco é proibido. Não há padrão: a declaração é do projeto (entrada do Skill06 ou dentro de `p21_pricing_evidence` escrito à mão — nunca nos dois); o perfil da construtora **não** a fornece. O escopo não é inferido da presença ou ausência de linhas.

**Declaração.** Sob escopo `DECLARED`, o bloco `site_indirects` (mesmo transporte do escopo) declara, com procedência (`source`, `reference_id`) e moeda igual à do catálogo resolvido:

- `mobilised_weeks` = {`first`, `last`}: semanas ISO, contíguas, em que o canteiro está mobilizado. A janela é declarada; ela deve conter toda semana com atividade programada (qualquer leitura do makespan de §XII.1 a contém), e pode ser maior;
- `lines`: o conjunto \(\mathcal{L}\) (extensível), cada linha com identidade, `source` e exatamente um driver (§XII.1–XII.2):
  - `perm`: `monthly` = \(\Gamma_l^{k,\text{mensal}}\) para **todas** as subcategorias \(k\in\{MO, EQ, COMB, VM\}\) (zero só quando declarado);
  - `onetime`: `mobilize` = \(c_l^{mob}\) e `demobilize` = \(c_l^{demob}\).

Todos os valores são decimais finitos ou racionais `a/b` em texto; equipes, salários e encargos não são deduzidos — o custo mensal declarado já é o custo.

**Lançamentos (§XII.3).** Com \(W\) a lista ordenada das semanas mobilizadas e \(s_{mes}=1461/336\):
\[
\gamma_l^{k,\text{sem}}=\frac{\Gamma_l^{k,\text{mensal}}}{s_{mes}}\ \ \text{em cada } j\in W\ (\texttt{perm}),\qquad
\gamma_l^{VM,\text{sem}}(j)=c_l^{mob}\,\mathbb{1}[j=W_{1}]+c_l^{demob}\,\mathbb{1}[j=W_{|W|}]\ (\texttt{onetime}),
\]
sem arredondamento a centavos (CONVENCOES §5). A verba mensal \(\Gamma_l^{VM,\text{mensal}}\) de uma linha `perm` segue a mesma conversão mensal→semanal das demais subcategorias. Cada parcela não nula é **um** lançamento do livro P20, de identidade `("SITE_INDIRECT", linha, subcategoria, semana)` ou `("SITE_INDIRECT", linha, "MOB"|"DEMOB")`, origem `SITE_INDIRECT:<linha>`; com \(|W|=1\), mobilização e desmobilização são dois lançamentos na mesma semana.

**Natureza e categoria (§XII.4).** Todo lançamento tem natureza `INDIRECT`: soma em \(C^{ind}\), nunca no \(K\) contratual nem no \(V\) adquirido, e o custo direto não se altera. A categoria do lançamento é a **categoria de markup** da subcategoria: MO→MO, EQ→EQ, COMB→COMB, VM e eventos únicos→IND. Assim o P21 aplica, sem regra nova, \(\Gamma_l^{MO}(1+\beta^{MO})+\Gamma_l^{EQ}(1+\beta^{EQ})+\Gamma_l^{COMB}(1+\beta^{COMB})+\Gamma_l^{VM}(1+\beta^{IND})\), e as camadas de N9 decompõem cada parcela pela linha da sua categoria. Só a natureza `INDIRECT` admite MO/EQ/COMB; mobilização/desmobilização do pool e holding continuam IND, e `INDIRECT` nunca é MAT. Os indiretos de canteiro não entram em \(C^{cat}\) (envelope por atividade, N2).

**Reconciliação P20.** O diário é o livro anterior (P17→P18→P19) inalterado mais exatamente os lançamentos que a declaração justifica; o P20 os reconstrói da declaração e compara identidade, natureza, categoria, valor, origem e semana — lançamento forjado, omitido, deslocado ou duplicado, ou base diferente, falha. A atribuição é `SOURCE` (a linha declarada), nunca rateio por atividade. O testemunho persistido traz a declaração, as semanas e \(C_l^{ind,o}\) por linha e categoria.

**Falha fechada.** Escopo ausente, com status diferente dos dois, sem `source`/`reference_id`/`fingerprint` ou com campo desconhecido; `DECLARED` sem o bloco `site_indirects`; `NO_SITE_INDIRECTS` com o bloco; bloco incompleto ou inexato — campo ausente ou desconhecido, número em ponto flutuante, valor negativo, driver desconhecido, linha duplicada, lista vazia, semana inválida, janela invertida ou que não cobre as semanas programadas, moeda divergente; declaração em dois lugares ⇒ o livro exato não é construído e o preço fica não avaliado (`UNKNOWN`), nunca parcial e nunca um total que omite os indiretos em silêncio. Sob `NO_SITE_INDIRECTS` o diagnóstico traz custo de canteiro `null` (não há grandeza), não um zero calculado.

**Certificado (P23).** O escopo recebe o mesmo tratamento do escopo de estoque, no gate `FINANCIAL_COST_RECONCILIATION` e sem gate novo: lido do diagnóstico P21 (`site_indirects_scope_*`) e confrontado com o livro P20 persistido. Escopo ausente ou inválido ⇒ `UNKNOWN`; `DECLARED` sem o testemunho do diário de canteiro ⇒ `UNKNOWN`; `NO_SITE_INDIRECTS` com testemunho ou com lançamentos `SITE_INDIRECT` no livro ⇒ `FAIL`. Sem `PASS` nesse gate não há GO.

**Fora desta norma.** Derivar linhas ou janela mobilizada de catálogo/perfil: os valores são declarados por projeto até existir dado calibrado.

Evidência: oráculo independente `site_indirects_reference.py` e vetor `economic_site_indirects_v1.json` (conversão mensal→semanal, racional não arredondado, eventos únicos, semana única, ano de 53 semanas, preço por categoria, casos de falha; e os casos do escopo obrigatório em `scope_vectors`), com paridade de produção (`site_indirect_journal.py`, `parse_site_indirects_scope`); testes de integração P20 (totais, custo direto inalterado, atribuição, adulterações rejeitadas), P21 (markup e camadas por subcategoria) e da fronteira JSON do Skill06, incluindo a reexecução do livro persistido pelo avaliador P23; testes do avaliador para escopo ausente, inválido e contraditório; os projetos ouro declaram `NO_SITE_INDIRECTS` com fonte, e os E2E cobrem escopo omitido (nunca GO, sem preço), `DECLARED` sem linhas e uma execução com indiretos declarados conferida pelo diferencial independente.

## N11 — financeiro não avaliado: causa persistida e classificada (#206)

"Não avaliado" nunca é um estado mudo. Quando o preço exato não é avaliado, a causa é **persistida com o resultado** em `pricing_diagnostics.reason` (estado `UNKNOWN`) — não apenas como aviso da execução — inclusive quando a Skill 06 não consegue sequer montar a declaração de preço (termos do perfil incompletos, perfil de BDI do projeto só em ponto flutuante, declaração de projeto indisponível). Todo leitor do resultado (resumo, telas, MCP, CLI, documentos) mostra o texto registrado literalmente e, quando o texto nomeia a causa, a norma e a ação corretiva correspondentes. A classificação é uma tabela ordenada (vale a primeira linha cujo marcador ocorre no texto, sem distinção de maiúsculas):

| Ordem | Marcadores no texto registrado | Código | Norma |
|---|---|---|---|
| 0 | `missing p21_pricing_evidence` | `DECLARACAO_PRECO_AUSENTE` se há contratos sem testemunha P16; senão `MOTIVO_NAO_REGISTRADO` | — |
| 1 | `site_indirects`, `site-indirects`, `site indirects` | `ESCOPO_INDIRETOS_CANTEIRO` | N10 |
| 2 | `bdi_projeto_exato`, `floating point`, `exact form` | `BDI_PROJETO_NAO_EXATO` | N9.1 |
| 3 | `precificacao_exata`, `tabela_bdi`, `piso_bdi_regulatorio`, `escopo_estoque`, `faixa_margem_aceitavel`, `regulatory BDI floor`, `work type` | `TERMOS_DE_PRECO_DO_PERFIL` | N9 |
| 4 | `markup layers`, `markup_layers` | `CAMADAS_MARKUP_NAO_DECLARADAS` | N9 |
| 5 | `p18_consumption_preview_enabled` | `LEDGERS_EXATOS_DESATIVADOS` | N8 |
| — | qualquer outro texto | `P21_NAO_AVALIADO` (texto literal) | — |

Causas estruturais são lidas do próprio canônico, antes do texto registrado: contratos de pool sem testemunha P16 (`CONTRATO_SEM_TESTEMUNHA_P16`, N8), e, quando a Skill 06 falha fechada sem registrar resultado, essa causa precede `RESULTADO_AUSENTE`. Nenhum número — exato ou legado — acompanha um estado não avaliado. Não se inventa motivo: se o canônico não registra a causa, o estado é `MOTIVO_NAO_REGISTRADO`.

Evidência: oráculo `not_evaluated_reason_reference.py` e vetor `economic_not_evaluated_reasons_v1.json`, construído com os textos reais gravados pela produção; paridade com a visão financeira exata; E2E ouro para contratos sem testemunha e escopo de canteiro ausente.

**N11.1 — termo contratual ausente, por recurso (#224).** Um contrato sem testemunha P16 porque o recurso é `UNKNOWN_CONTRACT` (N8) grava, junto do contrato, **qual termo declarado está em falta** (`p16_contrato_desconhecido`: `origem` ∈ {`DECLARACAO`, `CATALOGO`}, `termos`, `motivo` literal). Os termos seguem a ordem de N8 e vale a primeira falha: (1) campos obrigatórios ausentes — `regime`, `mobilize`, `demobilize`, `max_idle_gap`, `source`, todos se o projeto não declara `contract_terms`; (2) `regime` fora de {`FULL_RATE_STANDBY`, `DISCOUNTED_STANDBY`}; (3) `max_idle_gap` não inteiro ≥ 0; (4) `source` vazio; (5) `active_week` declarada inexata; (6) `idle_week` — ausente ou não menor que a tarifa ativa em `DISCOUNTED_STANDBY`, diferente da ativa em `FULL_RATE_STANDBY`; (7) `gap_max_viavel` não inteiro ≥ 0; (8) `mobilize`/`demobilize` inexatos. Causas do catálogo (recurso ausente, tipo não contratual, unidade de preço) não nomeiam termo declarado (`origem = CATALOGO`). A causa estrutural `CONTRATO_SEM_TESTEMUNHA_P16` da visão exata nomeia, por tipo de recurso, esses termos na sua `action`; um canônico anterior, sem a causa gravada, mantém a ação genérica — nada se infere.

Evidência: oráculo `missing_contract_terms` (`not_evaluated_reason_reference.py`) e vetor `economic_missing_contract_terms_v1.json`; paridade da derivação P16 de produção e da `action` da visão; E2E ouro com nenhum termo declarado (todos os termos, por recurso) e com um único recurso sem `idle_week`.

## N12 — resultado só com a evidência exata; análises legadas não avaliadas (#223)

**N12.1 — estado do resultado.** O resultado financeiro (`Resultado`) é exclusivamente a evidência exata do P21 (`pricing_diagnostics`, `pricing_gates`, `markup_layers`, `pricing_authority`, `p20_financial_reconciliation`, `catalog_envelope` (N22), prévia P11, validações) mais o estado explícito `financeiro_exato`:

| `pricing_diagnostics` | `financeiro_exato` | `motivo_nao_avaliado` |
|---|---|---|
| `status = UNKNOWN` | `NAO_AVALIADO` | o texto de `pricing_diagnostics.reason`, literal (N11) |
| sem `status UNKNOWN`, com `operational_price` exato (preço, custo e camadas produzidos) | `AVALIADO` | nulo |
| nenhum dos dois | rejeitado — não há estado por omissão | — |

`AVALIADO` não significa aprovado: os estados dos gates P21 (`PASS`/`FAIL`) ficam em `pricing_gates`. Sem resultado registrado, não há estado (N11, `RESULTADO_AUSENTE`).

**N12.2 — nada legado em ponto flutuante.** O resultado não tem venda, custo, resultado, margem, semáforo de margem, balanços nem limitação climática em ponto flutuante. Um canônico persistido antes desta norma que traga essas chaves é lido **sem elas** (descartadas, nunca convertidas); o estado lido é `NAO_AVALIADO` até que o P21 registre evidência.

**N12.3 — análises sobre os campos legados.** As análises abaixo eram calculadas sobre os campos financeiros legados. Elas não são calculadas: o campo fica vazio e o canônico registra, em `analises_nao_avaliadas[campo]`, o bloco `NOT_EVALUATED` com a análise e a issue da reconstrução sobre os ledgers exatos. Canônicos persistidos com esses campos preenchidos são lidos com eles vazios. Nenhum leitor (relatório, MCP, REST, UI, campanha, benchmark) exibe número derivado deles.

| Campo | Vazio | Análise | Reconstrução |
|---|---|---|---|
| `ponto_equilibrio` | `[]` | ponto de equilíbrio por item | #257 — reconstruído (N24), derivado sob demanda e nunca persistido |
| `bridge_analysis` | nulo | ponte N1→N4 | #226 — reconstruída (N28), derivada sob demanda e nunca persistida; campo removido do canônico |
| `diagnostico_pe` | nulo | diagnóstico de PE | #258 — reconstruído (N25), derivado sob demanda e nunca persistido; campo removido do canônico (#260) |
| `backtracking_pe` | nulo | backtracking de PE | #259 — reconstruído (N26), derivado sob demanda e nunca persistido; campo removido do canônico (#260) |
| `curva_abc_insumo` | nulo | curva ABC | #230 — reconstruída (N15), derivada sob demanda e nunca persistida |
| `s_curve` | nulo | curva S de custo e fluxo de caixa | #231 — reconstruídos (N16, N17), derivados sob demanda e nunca persistidos |
| `cubo_analitico` | nulo | cubo analítico (custos e camadas de preço) | #232 — reconstruído (N18), derivado sob demanda e nunca persistido |
| `memorial_calculo_bdi` | nulo | memorial de BDI | #233 — reconstruído (N14), derivado sob demanda e nunca persistido |

**N12.4 — faces do cubo.** Só as faces físicas são avaliadas: `diesel_temporal` (litros) e `recursos_ativos_tempo` (contagens). As faces monetárias são `NOT_EVALUATED`, sem linhas nem totais, e não reconstroem o cubo: `tempo_natureza`, `tempo_componente`, `categoria_componente` e `atividade_componente` → #232 (reconstruídas: N18.4); `abc_curva` → #230 (reconstruída: N15.4); `s_curve_custo` → #231 (reconstruída: N16.4). Uma face fora do contrato é rejeitada.

Evidência: oráculo `resultado_exact_only_reference.py` e vetor `economic_resultado_exact_only_v1.json`; paridade com o modelo `Resultado`, a leitura do canônico, o adaptador P21, a Skill 06 e o contrato de projeção do cubo; E2E ouro do canônico persistido.

## N13 — preço de catálogo puro: só sem BDI (#223, fatia C)

O BDI é flexível (declarado por projeto, por camada, por regime) e por isso não é propriedade do catálogo. Preços de catálogo são representados **sem BDI**; o BDI entra só no preço exato do P21, pelas camadas de markup declaradas no perfil (N9).

**N13.1 — preço de catálogo do item.** Para o item com quantitativo `q` e preço unitário de catálogo `pu[c]` por categoria `c ∈ {material, diesel, mao_obra, equipamentos}`, o planejamento registra só:

| Campo | Valor |
|---|---|
| `preco_unitario[c]` | `pu[c]`, arredondado a 4 casas |
| `preco_unitario.total` | `Σ_c pu[c]`, arredondado a 4 casas |
| `subtotal.sem_bdi[c]` | `pu[c] · q`, arredondado a 2 casas |
| `subtotal.sem_bdi.total` | `(Σ_c pu[c]) · q`, arredondado a 2 casas |

Não existem `bdi`, `preco_unitario_com_bdi` nem `subtotal.com_bdi`. Os custos indiretos de catálogo são só `custo_total` (sem BDI); não existe `indiretos_com_bdi`. Um canônico persistido antes desta norma com essas chaves é lido **sem elas** (descartadas, nunca convertidas nem reaplicadas).

**N13.2 — override de preço por item.** `planejamento_item_overrides[item]`:

| Chave | Efeito |
|---|---|
| `preco_unitario` com alguma categoria ≠ 0 | substitui `pu` (categoria ausente = 0); validação `VAL-PLAN-OVR-ITEM` (`INFO`) |
| `preco_unitario_com_bdi` (qualquer valor) | **recusado**: validação `VAL-PLAN-OVR-COM-BDI-RECUSADO` (`ERRO`); nunca aplicado e nunca ignorado em silêncio; não altera `pu` |

**N13.3 — sem margem de catálogo.** Não há margem por item sobre um preço "com BDI" de catálogo (as antigas `VAL-COB-*`). Margem e aprovação são só os estados dos gates P21 (N9, N12.1).

**N13.4 — alíquotas declaradas.** As alíquotas de BDI declaradas continuam resolvidas e validadas como taxas (`VAL-POL-BDI`), sem produzir preço de catálogo.

Evidência: oráculo `catalog_sem_bdi_reference.py` e vetor `economic_catalog_sem_bdi_v1.json`; paridade com a construção do planejamento da Skill 06, o override, a leitura do canônico e os indiretos da Skill 06.

## N14 — memorial de BDI exato (#233)

O memorial de BDI é derivado **sob demanda** do resultado exato (`markup_layers`, `pricing_gates`); não é persistido no canônico (o `memorial_calculo_bdi` legado continua descartado na leitura, N12.3). Ele explica o preço exato: as taxas declaradas por camada, o BDI resultante pela fórmula do TCU e os valores do ledger por categoria.

**N14.1 — estado.** O memorial é `AVALIADO` somente se o resultado exato está `AVALIADO` (N12.1) **e** `markup_layers` traz taxas (`rates`) e valores (`by_category`) para cada categoria `c ∈ {MO, EQ, MAT, COMB, IND}`. Caso contrário é `NOT_EVALUATED`, com os motivos do resultado exato (N11) ou, se o resultado está avaliado mas faltam as camadas, o motivo `CAMADAS_AUSENTES`. Nenhum valor é exibido fora do estado `AVALIADO`.

**N14.2 — por categoria.** Com as taxas declaradas `AC`, `RSG` (R+S+G), `DF`, `L` e os tributos `t_i` sobre o preço de venda (`T = Σ t_i`):

| Campo | Valor |
|---|---|
| `bdi` | `β_c = (1 + AC + RSG)(1 + DF)(1 + L)/(1 − T) − 1` (TCU, Acórdão 2622/2013) |
| `custo`, `overhead`, `lucro`, `tributos_valor`, `preco` | os valores do ledger (`by_category[c]`), sem recálculo |
| `piso` | `bdi_floor_by_category[c]` (nulo se não declarado) |
| `abaixo_do_piso` | `β_c < piso` (falso se não há piso) |

Coerência exigida, em racionais exatos: `preco = custo + overhead + lucro + tributos_valor` e `preco = custo · (1 + β_c)`. Qualquer violação torna o memorial `NOT_EVALUATED` com o motivo `MEMORIAL_INCOERENTE` e a categoria — nunca é exibido um memorial que não reproduz o preço.

**N14.3 — total.** `custo`, `overhead`, `lucro`, `tributos_valor`, `preco` são as somas por categoria e devem ser iguais a `markup_layers.total` (senão `MEMORIAL_INCOERENTE`). O BDI agregado é `preco/custo − 1` quando `custo > 0` (nulo caso contrário). Os gates (`regulatory_status`, `regulatory_bdi_rate`, `regulatory_bdi_floor`, `profitability_status`, `profit_layer_share`, `minimum_profit_margin`) são copiados de `pricing_gates`, sem reavaliação.

**N14.4 — o que não existe.** O memorial não tem encargos sociais, decomposição percentual de custo, aplicação por item nem preço de catálogo com BDI (N13). Valores são racionais canônicos (`"159/5"`); ponto flutuante só na borda de exibição.

Evidência: oráculo `bdi_memorial_reference.py` e vetor `economic_bdi_memorial_v1.json`; paridade com `build_exact_bdi_memorial` sobre resultados avaliados pelo adaptador P21 real.

## N15 — curva ABC exata (#230)

A curva ABC é derivada **sob demanda** dos lançamentos exatos do P20 registrados no resultado (`p20_financial_reconciliation.postings`); não é persistida (o `curva_abc_insumo` legado continua descartado na leitura, N12.3).

**N15.1 — estado.** A curva é `AVALIADO` somente se o resultado exato está `AVALIADO` (N12.1) e o P20 registra os lançamentos. Caso contrário é `NOT_EVALUATED` com os motivos do resultado exato (N11) ou `LANCAMENTOS_AUSENTES`. Com custo direto zero não há curva: `NOT_EVALUATED` com `CUSTO_DIRETO_ZERO`.

**N15.2 — itens.** Só lançamentos de custo **direto** entram (`category ∈ {MO, EQ, MAT, COMB}`; `IND` fica fora). Um item é o par `(categoria, source)` — `source` é o insumo/recurso do lançamento — com `valor` = soma exata dos seus lançamentos (todas as naturezas: ativo, ocioso, aquisição) e `naturezas` = conjunto ordenado das naturezas. Itens com `valor = 0` não entram. O total `D = Σ valor` deve ser igual a `pricing_diagnostics.direct_cost`; senão `NOT_EVALUATED` com `ABC_INCOERENTE` (nenhum lançamento é perdido nem inventado).

**N15.3 — ordenação e classes.** Ordem: `valor` decrescente; empate por `(categoria, source)` crescente. Para o item `k`: `participacao_k = valor_k / D` e `acumulada_k = Σ_{j≤k} participacao_j` (exatos; `acumulada` do último item é `1`). Com os limiares `a < b` (padrão `a = 4/5`, `b = 19/20`, racionais em `(0, 1]`): classe `A` se `acumulada_k ≤ a`, `B` se `a < acumulada_k ≤ b`, `C` caso contrário. Limiares fora de `0 < a < b ≤ 1` são rejeitados.

**N15.4 — face `abc_curva` do cubo.** A face é a mesma curva (mesmos itens, ordem, participações e classes, com os limiares pedidos convertidos exatamente do texto decimal), truncada nos `top_n` primeiros; fora do estado `AVALIADO` volta sem linhas, com os motivos.

Evidência: oráculo `abc_curve_reference.py` e vetor `economic_abc_curve_v1.json`; paridade com `build_exact_abc_curve` sobre os lançamentos reais do adaptador P21 e E2E ouro.

## N16 — curva S de custo exata (#231)

A curva S de custo é derivada **sob demanda** dos saldos semanais exatos do P20 registrados no resultado (`p20_financial_reconciliation.weekly_balances` e `weekly_category_balances`); não é persistida (o `s_curve` legado continua descartado na leitura, N12.3). As contagens físicas de recursos por semana (face `recursos_ativos_tempo`) não fazem parte da curva S e continuam inteiras (#121/#123).

**N16.1 — estado.** A curva é `AVALIADO` somente se o resultado exato está `AVALIADO` (N12.1) e o P20 registra os saldos semanais. Caso contrário é `NOT_EVALUATED` com os motivos do resultado exato (N11) ou `SALDOS_SEMANAIS_AUSENTES`. Com custo total zero não há curva: `NOT_EVALUATED` com `CUSTO_TOTAL_ZERO`.

**N16.2 — semanas.** Cada saldo é uma semana ISO `AAAA-Www` válida, registrada uma única vez, com `direto = contractual_k + consumable_v` e `indireto = indirect`; `custo = direto + indireto`. A série cobre **todas** as semanas ISO da primeira à última registrada; uma semana sem saldo entra com valores zero. O detalhe por categoria de cada semana vem de `weekly_category_balances` e soma o `custo` da semana. São incoerências — `NOT_EVALUATED` com `CURVA_S_INCOERENTE`, sem número algum: semana inválida ou repetida; detalhe por categoria que não soma o custo da semana (ou categoria em semana sem saldo); `Σ direto ≠ pricing_diagnostics.direct_cost`; `Σ custo ≠ pricing_diagnostics.total_cost`.

**N16.3 — acumulados.** Para a semana `k` na ordem cronológica: `acumulado_k = Σ_{j≤k} custo_j` e `pct_acumulado_k = acumulado_k / total` (exatos; o último é `1`, e a sequência é não decrescente).

**N16.4 — face `s_curve_custo` do cubo.** A face agrupa as semanas da curva em períodos (`semana`, `mes`, `bimestre`, `trimestre`, `semestre`, `ano`), cada semana no período que contém a sua segunda-feira ISO; por período `custo` é a soma exata e `acumulado`/`pct_acumulado` são os da última semana do período. Os primeiros `top_n` períodos são listados; fora do estado `AVALIADO` a face volta sem linhas, com os motivos.

Evidência: oráculo `s_curve_reference.py` e vetor `economic_s_curve_v1.json`; paridade com `build_exact_s_curve` sobre os saldos reais do adaptador P21 e E2E ouro.

## N17 — fluxo de caixa exato (#231)

O fluxo de caixa é derivado **sob demanda** da curva S exata (N16) e do preço certificado; não é persistido. Regra de receita (decisão do dono do produto, 2026-12-10): **parcelas mensais iguais do preço exato**, com um mês de defasagem — a regra legada de parcelas sobre o preço com BDI, agora sobre o preço certificado e sem arredondamento.

**N17.1 — estado.** O fluxo é `AVALIADO` somente se a curva S está `AVALIADO` (N16.1) e o resultado registra o preço `M = pricing_diagnostics.operational_price > 0`. Caso contrário é `NOT_EVALUATED` com os motivos da curva S ou `PRECO_AUSENTE`.

**N17.2 — meses.** Os meses de execução são os meses civis `AAAA-MM` da primeira à última semana da curva S, cada semana no mês da sua segunda-feira ISO (N16.4), sem lacunas; `n` é o número desses meses. O fluxo tem `n + 1` meses: os `n` de execução e o mês seguinte ao último.

**N17.3 — receita e despesa.** Receita: `0` no mês 1 e `M / n` em cada mês de `2` a `n + 1` (exato; `Σ receita = M`). Despesa: a soma exata do `custo` das semanas da curva S no mês; `0` no mês `n + 1` (`Σ despesa = custo total`).

**N17.4 — saldos e exposição.** Por mês: `saldo = receita − despesa`, `receita_acumulada`, `despesa_acumulada`, `saldo_acumulado = receita_acumulada − despesa_acumulada` e `exposicao = despesa_acumulada − receita_acumulada`. Métricas: `parcela = M / n`; `exposicao_maxima = max(0, max exposicao)` e o primeiro mês em que ocorre (nulo se nunca positiva); `saldo_final = M − custo total`.

Evidência: oráculo `cash_flow_reference.py` e vetor `economic_cash_flow_v1.json`; paridade com `build_exact_cash_flow` e E2E ouro.

## N18 — cubo analítico exato (#232)

O cubo é derivado **sob demanda** dos eventos exatos do P20 com a sua atribuição (`p20_financial_reconciliation.event_attribution`) e das camadas de preço do P21 (`markup_layers`); não é persistido (o `cubo_analitico` legado continua descartado na leitura, N12.3). A decomposição de pool (custos por instância e estado) é a N19.

**N18.1 — estado.** O cubo é `AVALIADO` somente se o resultado exato está `AVALIADO` (N12.1) e o resultado registra a atribuição dos eventos e as camadas por categoria. Caso contrário é `NOT_EVALUATED` com os motivos do resultado exato (N11) ou `CELULAS_AUSENTES`.

**N18.2 — células.** Há uma célula por evento atribuído `e`, com as coordenadas `semana = e.week`, `categoria = e.category`, `natureza` (`indireto` se a categoria é `IND`, senão `direto`), `escopo = e.owner_scope`, `atividade = e.activity_id` (nula fora do escopo `ACTIVITY`), `source` e `natureza_evento = e.nature`. Os componentes da célula são `custo = e.amount` e, para cada camada `X` da categoria `c` (`overhead_ac`, `overhead_rsg`, `overhead_df`, `lucro` = `profit`, e `tributo:<nome>` para cada tributo), `X_célula = e.amount × X_c / cost_c` — as camadas do TCU são proporcionais ao custo da categoria, então cada parte do custo carrega a mesma fração exata. O `preco` da célula é a soma dos seus componentes.

**N18.3 — coerência.** São incoerências — `NOT_EVALUATED` com `CUBO_INCOERENTE`, sem número algum: a atribuição não reproduz os lançamentos (mesmo multiconjunto de `(event_id, category, amount, week)`); `Σ custo` das células de uma categoria ≠ `cost` dessa categoria nas camadas; uma categoria com `cost = 0` e alguma camada ≠ 0; `Σ preco` das células ≠ `pricing_diagnostics.operational_price`; `Σ custo` ≠ `pricing_diagnostics.total_cost`.

**N18.4 — faces.** Uma face soma exatamente as células filtradas, agrupadas por chave, e lista os componentes na ordem `custo, overhead_ac, overhead_rsg, overhead_df, lucro, tributo:*` (tributos por nome):
- `tempo_natureza`: `(período, natureza)` → `Σ custo`;
- `tempo_componente`: `(período, componente)`;
- `categoria_componente`: `(categoria, componente)`, categorias na ordem `MO, EQ, MAT, COMB, IND`;
- `atividade_componente`: `(atividade, componente)`, atividades em ordem crescente e, depois delas, as células sem atividade agrupadas como `SEM_ATIVIDADE:<escopo>`;
- `direto_temporal_categoria`: `(período, categoria)` → `Σ custo` das células diretas;
- `indireto_temporal_categoria`: `(período, natureza_evento)` → `Σ custo` das células `IND`;
- `direto_atividade_temporal`: `(período, atividade)` → `Σ custo` das células diretas, com a mesma convenção `SEM_ATIVIDADE:<escopo>`.

As três últimas faces alimentam só os gráficos do cubo (não fazem parte do contrato navegável da API).

O período de uma semana segue N16.4. Os filtros são `categoria`, `componente` e `atividade` (igualdade exata, aplicada às células antes de agrupar). Componentes com soma zero não são listados, e só as primeiras `top_n` linhas aparecem. Fora do estado `AVALIADO` a face volta sem linhas, com os motivos.

Evidência: oráculo `cube_reference.py` e vetor `economic_cube_v1.json`; paridade com `build_exact_cube` e E2E ouro.

## N19 — decomposição exata do pool (#232)

A decomposição do pool é derivada **sob demanda** dos mesmos eventos atribuídos do P20 que o cubo (N18) e não é persistida. Só custo: as camadas de preço não entram. O cubo de pool legado (custos de instância e de contrato gravados em ponto flutuante, baseline homogênea de planejamento) não é lido para nenhum valor monetário.

**N19.1 — estado.** A decomposição é `AVALIADO` somente se o cubo exato está `AVALIADO` (N18.1, N18.3) e há ao menos um evento de escopo `INSTANCE`. Caso contrário é `NOT_EVALUATED` com os motivos do cubo ou `POOL_AUSENTE`.

**N19.2 — instâncias e estados.** Os eventos do pool são os eventos atribuídos de escopo `INSTANCE`. A instância é o `owner_id` do evento (no P16: recurso, nível, semana inicial e final da cadeia), identificada por `instancia = ":".join(owner_id)`, com `recurso = owner_id[0]`. O estado do evento vem da sua natureza: `CONTRACTUAL_ACTIVE` → `ativo`, `CONTRACTUAL_IDLE` → `ocioso`, `MOBILIZATION_EVENT` → `mobilizacao`, `DEMOBILIZATION_EVENT` → `desmobilizacao`. Para cada instância: `Σ custo` por estado e por categoria, o total, `semanas_ativas` e `semanas_ociosas` (número de eventos ativos e ociosos), e a primeira e a última semana com evento. As instâncias são ordenadas pelas partes de `owner_id`, comparando as partes numéricas como números. Os totais são `total_pool`, `Σ custo` por estado e por `(estado, categoria)`.

**N19.3 — coerência.** São incoerências — `NOT_EVALUATED` com `POOL_INCOERENTE`, sem número algum: um evento `INSTANCE` com natureza fora das quatro de N19.2; `owner_id` vazio ou `owner_id[0] ≠ source`; um evento `CONTRACTUAL_ACTIVE` ou `CONTRACTUAL_IDLE` fora do escopo `INSTANCE`; dois eventos ativos/ociosos da mesma instância na mesma semana.

**N19.4 — faces.** Fora do estado `AVALIADO` as faces voltam sem linhas, com os motivos.
- `custo_estado_componente`: `(estado, categoria)` → `Σ custo`, estados na ordem de N19.2 e categorias na ordem `MO, EQ, MAT, COMB, IND`; somas zero não são listadas;
- `instancia_ciclo_vida`: uma linha por instância (ordem de N19.2) com recurso, primeira e última semana, semanas ativas e ociosas, custo por estado e total.

Os filtros são `instancia` e `recurso` (igualdade exata, aplicada às instâncias antes de agregar); só as primeiras `top_n` linhas aparecem.

**N19.5 — sem testemunha exata.** Duas faces do pool não têm testemunha nos ledgers exatos e são sempre `NOT_EVALUATED`, sem linhas: `economia_pool` (o P16 exato não registra o custo contrafactual da execução autônoma; `CONTRAFACTUAL_AUTONOMO_AUSENTE`) e `causa_custo` (o resultado exato não registra a imputação do custo de cada instância às atividades; `IMPUTACAO_NAO_REGISTRADA`). As faces físicas (`utilizacao_temporal`, `atividade_instancia`, `cadeia_perpetuacao`) são contagens e não trazem valor monetário.

Evidência: oráculo `pool_reference.py` e vetor `economic_pool_v1.json`; paridade com `build_exact_pool` e E2E ouro.

## N20 — custo exato por atividade (#256)

O custo de cada atividade é derivado **sob demanda** da reconciliação P17 (`p17_cost_reconciliation.activity_costs`, propriedade por cadeia de N4) e dos eventos atribuídos do P20 de escopo `ACTIVITY`; não é persistido. É a base exata das análises por item (#227) e da criticidade de custo (#228).

**N20.1 — estado.** A visão é `AVALIADO` somente se o resultado exato está `AVALIADO` (N12.1) e o P17 está `RECONCILED` com a lista `activity_costs`. Caso contrário é `NOT_EVALUATED` com os motivos do resultado exato (N11) ou `P17_NAO_RECONCILIADO` (com os motivos do P17 no detalhe).

**N20.2 — composição.** As atividades são as de `activity_costs` e as que possuem eventos de escopo `ACTIVITY`, em ordem crescente de identificador. Para cada atividade `i`: `contratual_ativo_i = exact_p16_active_k`; `standby_mobilizacao_i = allocated_p16_standby_and_mobility` (zero se a atividade não está no P17); `consumiveis_i` = `Σ amount` dos eventos `ACTIVITY` da atividade, por categoria (`MAT`, `COMB`); `C_i` = a soma dos três. A participação é `C_i / Σ_j C_j`. Os totais são `total_atividades = Σ_i C_i`, `fora_de_atividades` = `Σ amount` dos eventos de escopo diferente de `ACTIVITY` e `INSTANCE`, e `total = total_atividades + fora_de_atividades`.

**N20.3 — coerência.** São incoerências — `NOT_EVALUATED` com `CUSTO_ATIVIDADE_INCOERENTE`, sem número algum: atividade repetida no P17; valor negativo; `Σ_i (contratual_ativo_i + standby_mobilizacao_i)` ≠ `Σ amount` dos eventos `INSTANCE`; evento `ACTIVITY` de categoria fora de `MAT`/`COMB`; `total` ≠ `p20_financial_reconciliation.totals.total`. Com `Σ_j C_j = 0` a visão é `NOT_EVALUATED` com `CUSTO_ATIVIDADES_ZERO`.

Evidência: oráculo `activity_cost_view_reference.py` e vetor `economic_activity_cost_v1.json`; paridade com `build_exact_activity_costs` e E2E ouro.

## N21 — criticidade de custo exata (#228)

O Skill 07 classifica as atividades em `A+`/`A`/`B`/`C` sobre o custo exato por atividade (N20) e as dimensões físicas do cronograma; nenhum custo de equipe legado é lido. Decisões do dono do produto (2026-12-10): a dimensão de sensibilidade de margem (fração de mão de obra) é removida — o P17 registra MO e EQ somados por atividade — e, sem custo exato, a criticidade de custo inteira não é avaliada.

**N21.1 — estado.** A criticidade de custo é `AVALIADO` somente se a visão de custo por atividade (N20) está `AVALIADO`. Caso contrário é `NOT_EVALUATED` com os motivos da visão, sem classe alguma. A duração do projeto e o caminho crítico (físicos) são produzidos em qualquer caso. Um relatório de criticidade de custo persistido sem o esquema exato é descartado na leitura.

**N21.2 — dimensões.** As atividades são as da visão N20, em ordem crescente de identificador. Para cada atividade `i`: `custo_i` = a participação `C_i / Σ_j C_j` de N20; `duracao_i = d_i / D`, com `d_i` o número de períodos do primeiro ao último período com execução da atividade no cronograma (zero sem execução) e `D` o mesmo para o projeto; `recurso_i = 1` se a alocação da atividade é `CONSTRANGIDO`, senão `0`. Todas são racionais exatos.

**N21.3 — escore e classes.** `escore_i = 5/9·custo_i + 5/18·duracao_i + 1/6·recurso_i` (os pesos 0,50/0,25/0,15 renormalizados após a remoção da sensibilidade). O rank lexicográfico ordena por escore decrescente e, no empate, por identificador crescente. Com `n` atividades e rank `r`: `A+` se `r ≤ ⌈n/5⌉` (fronteira de Pareto), `A` se `r ≤ ⌈2n/5⌉`, `B` se `r ≤ ⌈7n/10⌉`, senão `C` — limites em aritmética inteira exata. Por dimensão, o rank é a posição na ordem decrescente do valor (empates pela ordem das atividades) e o percentil é `p / max(n − 1, 1)`, com `p` a primeira posição (base zero) do valor na ordem crescente.

Evidência: oráculo `cost_criticality_reference.py` e vetor `economic_cost_criticality_v1.json`; paridade com o Skill 07 e E2E ouro.


## N22 — envelope de catálogo por item persistido (#255)

O envelope de catálogo de N2 é calculado por item da EAP (`C^cat_i = C_i^{cat,K} + C_i^{cat,V}`, com `C_i^{cat,K} = Q_i γ_i^K / ρ_i` e `C_i^{cat,V} = Q_i Σ_g κ_g^{out} p_g`), mas só o total `catalog_benchmark` era persistido. É a base de catálogo das análises por item (#227).

**N22.1 — persistência.** Quando o diagnóstico de preço do P21 é produzido, o resultado persiste `catalog_envelope = {schema: "concilium.catalog-envelope.v1", fingerprint, total, itens}`. Cada item é `{item, contratual, consumivel, total}` em racionais exatos, na ordem da EAP; `fingerprint` é o SHA-256 do JSON canônico (chaves ordenadas, separadores `,` e `:`) de `{schema, activities: [{id, K, V}], total}` com os itens nessa ordem — a mesma impressão digital do envelope em N2. Sem diagnóstico de preço, `catalog_envelope` é nulo. Cada item também persiste, quando conhecidas, as taxas exatas por trás de `contratual = Q_i γ_i^K / ρ_i`: `taxa_contratual_horaria` (`γ_i^K`), `produtividade_horaria` (`ρ_i`) e `horas_semana` (`d·h`); elas não entram na impressão digital nem na leitura de N22.2 e servem à decomposição (N25).

**N22.2 — leitura.** O envelope por item é `AVALIADO` somente se o resultado exato está `AVALIADO` (N12.1) e o envelope persistido é coerente: esquema exato; ao menos um item; identificadores não vazios e sem repetição; valores não negativos; `contratual + consumivel = total` em cada item; `Σ total_i = total = pricing_diagnostics.catalog_benchmark`; e a impressão digital recalculada igual à persistida. Sem envelope persistido é `NOT_EVALUATED` com `ENVELOPE_AUSENTE`; com o resultado exato não avaliado, com os motivos de N11; qualquer incoerência é `NOT_EVALUATED` com `ENVELOPE_INCOERENTE` (o detalhe nomeia a condição), sem número algum.

Evidência: oráculo `catalog_envelope_items_reference.py` e vetor `economic_catalog_envelope_items_v1.json`; paridade com o leitor e E2E ouro (os itens persistidos são os do oráculo independente de N2, `catalog_envelope_reference.py`, sobre os registros de catálogo do cenário).

## N23 — ponto de equilíbrio por item exato (decisão, #254)

O ponto de equilíbrio legado comparava a venda de catálogo sem BDI com o custo de equipe legado, em ponto flutuante, com uma camada "autônoma" contrafactual. Decisões do dono do produto (2026-12-10, registradas no #254) para a reconstrução sobre os ledgers exatos (#257–#259); esta cláusula fixa as grandezas, não a implementação.

**N23.1 — gap e razão.** Para cada item `i` da EAP: `C_i` é a soma, sobre as atividades do item, do custo exato por atividade de N20; `C^cat_i` é o envelope de catálogo por item de N22. O gap é o custo acima do catálogo, `gap_i = C_i − C^cat_i` (positivo = mais caro que o catálogo), e a razão é `R_i = C_i / C^cat_i` (N5), com estado `OK` se `R_i ≤ 5/4`, `AVISO` se `R_i ≤ 3/2`, senão `ERRO`. `R_i` substitui as "frentes equivalentes necessárias". Ambos são racionais exatos e só existem se N20 e N22 estão `AVALIADO`; caso contrário o item é `NOT_EVALUATED` com os motivos deles.

**N23.2 — camada autônoma removida.** O custo da execução autônoma (a equipe do item contratada isoladamente, fora do pool), o `gap_pool` e as grandezas derivadas não existem: são contrafactuais que nenhum ledger registra (como N19.5). O custo do pool aparece exatamente na coluna de alocação (N23.3).

**N23.3 — decomposição.** O catálogo paga apenas as horas produtivas nominais; o gap mostra a logística de alocação e as ineficiências. Com `T^cat = γ_i^K·d·h` (custo semanal de catálogo da equipe padrão), `T^K = Σ_r n_r τ_r^{ativo}` (custo semanal ativo contratado da mesma equipe, P16), `m_j` as frentes na semana `j`, `g_j = F(m_j)/F(1)`, `f^J_j`, `f^C_j`, `f^P_j` os fatores de jornada (ociosidade diária), calendário (dias trabalhados) e praticabilidade (clima), e `φ_j` a fração de fechamento:

- **alocação** = `standby_mobilizacao_i` de N20 (standby alocado + mobilização/desmobilização);
- **tarifa contratual** = `Σ_j m_j (T^K − T^cat)` — diferença de preço contrato × catálogo, nula sem tarifa ativa declarada;
- **escala** = `T^cat Σ_j (m_j − g_j)` — só com grafo de fluxo declarado e mais de uma frente; sem grafo é identicamente nula e não é exibida; nada é inferido;
- **jornada** = `T^cat Σ_j g_j (1 − f^J_j)`;
- **calendário** = `T^cat Σ_j g_j f^J_j (1 − f^C_j)`;
- **clima** = `T^cat Σ_j g_j f^J_j f^C_j (1 − f^P_j)`;
- **fechamento** = `T^cat Σ_j g_j f^J_j f^C_j f^P_j (1 − φ_j)` — a última semana parcial cobrada inteira (granularidade semanal da contratação, não perda de produtividade);
- **consumíveis** = `C_i^V − C_i^{cat,V}` — nula quando os preços do P18 são os do catálogo.

Os três fatores multiplicativos são atribuídos na ordem fixa jornada → calendário → clima (sequencial, exata e conferível à mão; não Shapley). As colunas somam exatamente `gap_i`.

**N23.4 — pré-condições da decomposição.** A decomposição só é `AVALIADO` se: os fatores `f^J`, `f^C`, `f^P`, `φ` e `g` são lidos como racionais exatos da testemunha do cronograma (fatores persistidos arredondados não servem); a produtividade física por frente é igual ao `ρ_i` do catálogo; o custo contratual ativo do item é `Σ_j m_j T^K`; e as colunas somam `gap_i`. Qualquer falha deixa a decomposição `NOT_EVALUATED` com o motivo, sem coluna estimada; o gap, `R_i` e a coluna de alocação continuam exatos.

**N23.5 — diagnóstico.** Os únicos fatores causais do gap são os de N23.3; o diagnóstico textual nomeia as colunas dominantes e nenhum outro fator.

## N24 — visão exata do ponto de equilíbrio por item (#257)

A visão do ponto de equilíbrio de N23.1 é derivada **sob demanda** da visão de custo por atividade (N20) e do envelope de catálogo por item (N22); não é persistida (o `ponto_equilibrio` legado continua descartado na leitura, N12.3). A decomposição de N23.3 é a de N25 (#258): `build_exact_break_even` a anexa como `decomposicao`; a função pura de N24 (`break_even_from`) a deixa `NOT_EVALUATED` com `DECOMPOSICAO_PENDENTE`.

**N24.1 — estado.** A visão é `AVALIADO` somente se N20 e N22 estão `AVALIADO` e a ligação atividade → item é coerente (N24.2). Caso contrário é `NOT_EVALUATED` com os motivos de N20 e, em seguida, os de N22 (cada um uma vez) ou com `PE_INCOERENTE` (o detalhe nomeia a condição), sem número algum.

**N24.2 — ligação atividade → item.** Cada atividade de N20 pertence ao item da EAP de mesmo identificador; se não há tal item, ao `eap_item_id` da atividade em `atividades`. São incoerências: atividade sem item; item de atividade fora do envelope N22; item do envelope sem atividade; `C^cat_i = 0`; quantitativo do item não positivo.

**N24.3 — linhas.** Os itens são os do envelope N22, na mesma ordem. Para cada item `i`, com `Q_i` o quantitativo da EAP como racional exato (decimal da sua representação):
`custo = C_i = Σ C_a` das atividades do item (N20); `catalogo = C^cat_i` (N22); `gap = C_i − C^cat_i`; `razao = R_i = C_i / C^cat_i` e `estado` (`OK` se `R_i ≤ 5/4`, `AVISO` se `R_i ≤ 3/2`, senão `ERRO`); `alocacao = Σ standby_mobilizacao_a` das atividades do item (N20); `pu_catalogo = C^cat_i / Q_i`; `pu_operacional = C_i / Q_i`. Os totais são `custo = Σ C_i`, `catalogo = Σ C^cat_i`, `gap = Σ gap_i`, `alocacao = Σ alocacao_i` e `razao = custo / catalogo` com o mesmo critério de estado. O custo fora de atividades de N20 (indiretos, estoque) não entra no ponto de equilíbrio por item.

Evidência: oráculo `break_even_reference.py` e vetor `economic_break_even_v1.json`; paridade com `build_exact_break_even` e E2E ouro.

## N25 — decomposição exata do gap do ponto de equilíbrio (#258)

**N25.1 — testemunhas exatas.** A decomposição de N23.3 lê somente racionais exatos:

- do envelope por item (N22.1): `γ_i^K`, `ρ_i` e `d·h`; `T^cat_i = γ_i^K·d·h`;
- do cronograma, por atividade, `produtividade_por_frente_exata` — a taxa física horária por frente `F(1)` que o cronograma usou: o decimal declarado da `producao_horaria` do catálogo (taxa por frente assumida) ou a derivação do grafo de elementos, arredondada a 6 casas como o cronograma a usa (ADR-130). Com grafo de fluxo (`F(m)` é razão de fluxos máximos em ponto flutuante) ou produtividade de fallback, a testemunha é nula — nunca uma estimativa;
- por semana `j` da atividade: `m_j` (inteiro, `num_equipes`), `f^C_j` e `f^P_j` (os fatores de calendário e de clima persistidos, que são decimais de 4 casas já na origem — calendário operacional e Skill02 — e portanto exatamente os valores usados) e `f^J = (h − h_imp)/h` do regime de trabalho, exato (o valor persistido por semana é só o seu arredondamento).

Como a testemunha por frente só existe sem grafo de fluxo, `F` é linear sempre que a decomposição é avaliada: `g_j = m_j` exatamente e a coluna de escala é identicamente nula — não é exibida (N23.3). A escala com grafo de fluxo exige uma testemunha exata de `F(m)` e fica para depois, com cautela.

**N25.2 — pré-condições.** Por item `i` (atividades ligadas como em N24.2), a decomposição é `AVALIADO` somente se: a visão N24 está `AVALIADO`; o item do envelope traz `γ_i^K`, `ρ_i` e `d·h` positivos com `Q_i γ_i^K / ρ_i = contratual_i` (`TAXAS_AUSENTES` / `TAXAS_INCOERENTES`); `d·h` é o do regime de trabalho; cada atividade do item está no cronograma com `produtividade_por_frente_exata` não nula (`TAXA_SEM_TESTEMUNHA`) e igual a `ρ_i` (`PRODUTIVIDADE_DIVERGENTE`); em cada semana `m_j ≥ 0` é inteiro, `f^C_j` e `f^P_j` estão em `[0,1]` e são iguais às suas origens no canônico (`fator_calendario_semanal[j]`; `praticabilidade.percentual_produtivo_semanal[j]`, senão o mensal do mês da segunda-feira da semana, senão 1) e o `f^J` persistido é o arredondamento a 4 casas do `f^J` exato (`FATOR_SEM_TESTEMUNHA`); e o fechamento (N25.3) está entre 0 e a capacidade de catálogo da última semana de cada atividade do item, `Σ_a T^cat m_{a,ú} f^J f^C_{a,ú} f^P_{a,ú}` (`FECHAMENTO_FORA_DA_SEMANA_FINAL`). Qualquer falha deixa a decomposição inteira `NOT_EVALUATED` com os motivos (o detalhe nomeia o item e a condição), sem coluna; o gap, `R_i` e a alocação de N24 continuam exatos.

**N25.3 — colunas.** Com `S^K_i` o custo contratual ativo das atividades do item (N20 `contratual_ativo`), `C^V_i` os seus consumíveis (N20) e as somas em `j` sobre as semanas das atividades do item:
`alocacao = Σ standby_mobilizacao` (N20); `tarifa = S^K_i − T^cat Σ m_j`; `jornada = T^cat Σ m_j (1 − f^J)`; `calendario = T^cat Σ m_j f^J (1 − f^C_j)`; `clima = T^cat Σ m_j f^J f^C_j (1 − f^P_j)`; `fechamento = T^cat Σ m_j f^J f^C_j f^P_j − C_i^{cat,K}`; `consumiveis = C^V_i − C_i^{cat,V}`. As colunas somam exatamente `gap_i` (identidade telescópica; verificada). O fechamento é o resíduo exato da última semana cobrada inteira: com produtividade por frente `ρ_i`, `Q_i = ρ_i·d·h·Σ m_j f^J f^C_j f^P_j φ_j`, logo `fechamento = T^cat Σ m_j f^J f^C_j f^P_j (1 − φ_j)` com os `φ_j` exatos implícitos — nenhum `φ` em ponto flutuante é lido. Os totais são as somas das colunas.

**N25.4 — diagnóstico.** `dominante` é a coluna de maior valor positivo do total (empate pela ordem fixa alocação, tarifa, jornada, calendário, clima, fechamento, consumíveis); nula se nenhuma é positiva. O texto do diagnóstico nomeia só colunas de N25.3 (N23.5).

**N25.5 — blocos estrutural, circunstancial e alocação (#281).** As colunas agrupam-se em três blocos fixos, por item e no total:

- `estrutural = tarifa + consumiveis`: contratos e insumos contra o catálogo;
- `circunstancial = jornada + calendario + clima + fechamento`: a janela, o local e o regime desta obra;
- `alocacao = alocacao`: standby e mob/desmob do pool.

Os três somam exatamente `gap_i` (verificado). Publicam-se `blocos` por item e `totais_blocos`. O bloco circunstancial não é evidência sobre o catálogo (N27): nenhum leitor o apresenta como erro de catálogo.

Evidência: oráculo `break_even_decomposition_reference.py` e vetor `economic_break_even_decomposition_v2.json`; paridade com `build_exact_break_even_decomposition` e E2E ouro.

## N26 — backtracking exato do ponto de equilíbrio (#259)

Decisão do owner (#259, revista no #281): o backtracking inverte o gap de N24 (custo exato × catálogo; o preço de venda não entra) dos itens deficitários com uma inversa fechada de **parâmetro de plano**, `W*`, que ajusta as frente-semanas até `gap_i = 0`, com roundtrip exato (o gap recalculado com o parâmetro invertido é 0, sem tolerância). As inversas do legado sobre o preço (L do BDI, `n_max`, timing) não existem.

**N26.1 — escopo e estado.** Derivado sob demanda da visão N24 quando ela está `AVALIADO` (senão, os motivos dela) e anexado como `backtracking`. Itens com `gap_i > 0`, na ordem do envelope; os demais são listados em `sem_deficit`. O backtracking é `AVALIADO` somente se, para todo item deficitário, as atividades do item estão no cronograma com `W_i = Σ m_j > 0` frente-semanas e custo contratual ativo `S^K_i > 0` (N20; senão `FRENTES_AUSENTES`); qualquer falha deixa o backtracking inteiro `NOT_EVALUATED` com os motivos (o detalhe nomeia o item), sem número.

**N26.2 — sem inversa de produtividade (#281).** Não há `ρ*`. No plano, o cronograma usa o próprio `ρ_i` do catálogo, então uma produtividade "que fecharia o gap" apenas traduz as circunstâncias e a alocação desta obra (N25.5) em produtividade. Não é evidência sobre o catálogo e não pode ajustá-lo (N27).

**N26.3 — W\* (frente-semanas).** Com a tarifa efetiva do item `t_i = S^K_i / W_i`, o máximo de frente-semanas ativas com que o item caberia no catálogo: `W*_i = (C^cat_i − alocacao_i − C^V_i) / t_i`, com `alocacao_i` e `C^V_i` de N20. Roundtrip: `alocacao_i + t_i W*_i + C^V_i − C^cat_i = 0`. Se `W*_i < 0`, alocação e consumíveis sozinhos já excedem o catálogo: `viavel = false` e `frente_semanas_estrela` é nulo; senão `viavel = true`. `W*` é um limite contínuo (as frente-semanas reais são inteiras). Publica-se `frente_semanas` (`W_i`), `frente_semanas_estrela`, `tarifa_efetiva` e `viavel`.

Evidência: oráculo `break_even_backtracking_reference.py` e vetor `economic_break_even_backtracking_v2.json`; paridade com `backtracking_from` e E2E ouro.

## N27 — catálogo imutável nas análises W4 (#281)

Decisão do owner (#281, #261). O catálogo (`ρ`, `γ`, `κ`, preços de insumo) é referência estrutural e **imutável** em toda análise derivada de um plano: ponto de equilíbrio (N24), decomposição (N25), backtracking (N26), ponte N1→N4 e alavancas.

- **Saídas proibidas:** nenhuma dessas análises emite ajuste, meta de calibração ou fator de correção de parâmetro de catálogo.
- **Motivo:** o gap de um plano mistura causas estruturais e circunstanciais (N25.5). Levá-lo ao catálogo faria as circunstâncias de uma obra enviesarem todas as seguintes (ADR-172; #124, alternativa A3 rejeitada).
- **Única fonte de calibração:** produção **realizada**, normalizada pelas circunstâncias registradas. É um fluxo próprio, fora destas análises.

## N28 — ponte exata N1→N4 (#226)

Reconstrução da ponte do ADR-039 sobre os ledgers exatos. É a cascata, no projeto, dos blocos de N25.5, do custo de catálogo ao custo exato. O catálogo é a referência imutável do ponto de partida (N27).

**N28.1 — escopo e estado.** Derivada sob demanda da visão N24 e anexada como `ponte`. É `AVALIADO` somente se N24 e a decomposição N25 estão `AVALIADO`; senão fica `NOT_EVALUATED` com os motivos da visão que falhou, sem número. A ponte não lê campo legado: `bridge_analysis` foi removido do canônico, e um valor persistido é descartado na leitura (N12.3).

**N28.2 — níveis.** Com `T` os totais de N24 e `B` os `totais_blocos` de N25.5:

- `N1 = T.catalogo = Σ C^cat_i`, o custo de catálogo;
- `N2 = N1 + B.estrutural`, que soma tarifa e consumíveis contra o catálogo;
- `N3 = N2 + B.circunstancial`, que soma jornada, calendário, clima e fechamento desta obra;
- `N4 = N3 + B.alocacao = T.custo = Σ C_i`, o custo exato.

A igualdade `N4 = T.custo` é verificada exatamente; uma divergência é erro de implementação, nunca um resultado. Publicam-se:

- `niveis` (N1–N4);
- `degraus`, os três blocos, cada um com as suas colunas de N25.3;
- `razao = N4/N1`;
- `estado`, com as faixas de N24.

**N28.3 — leitura.** A ponte separa o que é da obra (circunstancial) e do pool (alocação) do que é de contrato e insumo (estrutural). Nenhum degrau é um ajuste de catálogo (N27). O antigo "delta real" de gestão (N4 − N3 com custo medido) exige execução realizada e não existe no plano.

Evidência: oráculo `bridge_reference.py` e vetor `economic_bridge_v1.json`; paridade com `bridge_from`; E2E ouro.

## N29 — catálogo de alavancas exatas e alvo (decisão, #261)

Decisão do owner (#261). Substitui as alavancas legadas, que se mediam contra a venda e as faixas de margem legadas.

**N29.1 — alavancas.** São alavancas apenas os parâmetros do plano:

- `frentes` — frentes e frente-semanas;
- `jornada` — horas/dia e dias/semana;
- `inicio` — janela de início (calendário e clima);
- `equipe` — composição de equipe e alocação (standby, mobilização);
- `tarifa` — renegociação de tarifa, alavanca de contrato.

Não são alavancas o catálogo (N27) nem o BDI e as camadas de markup: o preço é certificado por P21, e ajustá-lo contornaria o gate.

**N29.2 — alvo.** Gates P21 `PASS` ao menor custo exato. Os gates são restrições; o gap por item contra o catálogo (N24) é só diagnóstico, nunca o alvo.

**N29.3 — granularidade.** Cada alavanca é avaliada por item, e os efeitos são somados exatamente no projeto.

**N29.4 — onde tentar.** As colunas de N25 ordenam as tentativas: as colunas circunstanciais apontam para alavancas de plano; a tarifa aponta para renegociação de contrato. Nenhuma coluna aponta para o catálogo.

## N30 — avaliador contrafactual exato (#262)

Avalia uma alavanca de N29 sobre uma versão já executada e devolve os deltas exatos dos fatos que ela altera. Não lê campo nem calculadora legada. É a base de #263 (motor de alavancas) e #267 (MCP).

**N30.1 — reexecução, não fórmula.** O cenário é o canônico persistido da versão com a alavanca aplicada. A partir dele reexecutam-se, em memória, as skills 04 → 05 → 06 com os mesmos inputs do último run concluído que produziu a versão (sem ele, `SEM_RUN`) e o catálogo do projeto resolvido como no run (imutável, N27; qualquer deriva é recusada por N30.2). Valem estas regras:

- **Nada é persistido:** a reexecução vê o projeto só para leitura, fixado na versão avaliada; uma escrita é erro da reexecução.
- **Clima e calendário:** vêm do canônico e dos snapshots da versão; nenhuma fonte externa é consultada.
- **Fórmula fechada:** só é permitida quando provada igual à reexecução.

**N30.2 — testemunha de reprodutibilidade.** A identidade (o canônico sem alavanca) também é reexecutada. A sua visão financeira exata e a sua visão N24 têm de ser iguais às da versão persistida; senão o avaliador fica `NOT_EVALUATED` com `REEXECUCAO_DIVERGENTE`. Os deltas medem cenário menos identidade reexecutada, logo a identidade dá deltas exatamente zero.

**N30.3 — alavancas avaliáveis.** Cada alavanca é uma transformação tipada do canônico, com parâmetros validados:

- `jornada`: `horas_dia` inteiro em 1..24 e `dias_semana` inteiro em 1..7, que substituem os do regime de trabalho;
- `inicio`: `deslocamento_dias` inteiro, que desloca o início e o término juntos.

`frentes`, `equipe` e `tarifa` ainda não têm transformação exata (#263) e ficam `NOT_EVALUATED` com `ALAVANCA_SEM_TRANSFORMACAO`. Parâmetro inválido dá `PARAMETRO_INVALIDO`. Nada é estimado no lugar.

**N30.4 — catálogo do cenário.** O envelope `C^cat` depende da jornada (a taxa horária do catálogo é o preço ÷ `S_mes·d·h`) sem que o catálogo mude. Quando a versão declara a evidência P21 por input, o benchmark de catálogo e a base regulatória são valores derivados (FORMALISMO_LONGO §XIV.8), não termos livres. Por isso, o seu montante e a sua impressão digital (também a operacional) são religados ao `C^cat` derivado do cenário, e os demais termos declarados ficam como estão. Sem declaração por input, a Skill 06 já deriva a declaração do cenário. Publica-se `declaracao_p21` = `religada`, `derivada` ou `invalida` (declaração que não é objeto: fica intacta e a Skill 06 a recusa).

**N30.5 — estado e fatos.** O avaliador é `AVALIADO` somente se identidade e cenário reexecutam sem `ERRO` de validação e as duas visões, financeira exata e N24, estão `AVALIADO`. Senão fica `NOT_EVALUATED`:

- `CENARIO_COM_ERRO` traz as mensagens das skills;
- `BASE_NAO_AVALIADA` ou `CENARIO_NAO_AVALIADO` trazem os motivos da visão.

Nenhum número é publicado nesse caso. Os fatos de cada lado são:

- `custo` (total, direto, indireto), `preco` e `gates` (P21);
- `catalogo`, o total de N24;
- `itens`, com `custo` e `catalogo` de N24 por item.

**N30.6 — deltas e meta.** Publicam-se:

- `deltas.custo`, `deltas.preco` e `deltas.catalogo`;
- `deltas.itens[i].custo` e `deltas.itens[i].catalogo`.

`Σ_i deltas.itens[i].custo = Δ totais.custo de N24` é verificado exatamente; divergência é erro de implementação. Os itens são os do envelope, na ordem dele, e precisam ser os mesmos nos dois lados (senão `CENARIO_NAO_AVALIADO`). A `meta` traz `gates_pass` (gates do cenário `PASS`) e `reduz_custo` (`deltas.custo < 0`), e atende N29.2 quando ambos são verdadeiros. Ordenar candidatos é de #263.

Evidência: oráculo `counterfactual_reference.py` e vetor `economic_counterfactual_v1.json`. O vetor cobre deltas, identidade, soma por item e as transformações de alavanca. Há paridade com `counterfactual_from` e E2E ouro: identidade com deltas zero; `jornada` e `inicio` com números fixados; e o `C^cat` do cenário de jornada conferido pelo oráculo independente do envelope com o regime alterado.

## N31 — alavancas exatas ordenadas (#263)

Motor de alavancas sobre o avaliador N30. Substitui as alavancas legadas (`levers_equilibrio`) e o pacote ADR-005, já removidos (#260, #268).

**N31.1 — candidatos.** Um conjunto fixo e pequeno, gerado dos termos da versão (horas/dia `h`, dias/semana `d`), nesta ordem:

1. `jornada` com `h+1`, `h−1`, `d+1` e `d−1`, omitidos os que saem das faixas de N30.3;
2. `inicio` com deslocamento de `+28`, `−28`, `+56`, `−56`, `+91` e `−91` dias.

`frentes`, `equipe` e `tarifa` entram quando tiverem transformação exata (N30.3).

**N31.2 — avaliação.** A identidade é reexecutada uma só vez e serve a todos os candidatos, cada um avaliado por N30. Se a identidade não é avaliável (erro, visão não avaliada ou `REEXECUCAO_DIVERGENTE`), o motor inteiro fica `NOT_EVALUATED` com esses motivos, sem candidato. Um candidato `NOT_EVALUATED` não derruba os demais: vai para `nao_avaliados` com os seus motivos.

**N31.3 — ordenação.** Os candidatos `AVALIADO` são ordenados por:

1. gates P21 do cenário `PASS` antes dos demais (N29.2: os gates são restrição);
2. `deltas.custo` crescente;
3. ordem de N31.1, em caso de empate.

`recomendada` é o primeiro candidato com `meta.atende_alvo`; sem nenhum, é nula e `motivo_sem_recomendacao` diz por quê:

- `SEM_REDUCAO_COM_GATES`: algum candidato passa nos gates, mas nenhum reduz o custo;
- `GATES_NAO_ATENDIDOS`: nenhum candidato passa nos gates.
- `SEM_CANDIDATO_AVALIADO`: nenhum candidato foi avaliado.

Cada candidato publica a alavanca, `deltas` (com os itens, N29.3), os `gates` do cenário e a `meta`.

**N31.4 — leitura.** O ranking mede efeitos de plano sobre o custo exato. Nenhum candidato altera o catálogo, o BDI ou as camadas de markup (N27, N29.1). O efeito pode ser exatamente zero quando o cronograma, em semanas inteiras, não muda. Os deltas são exatos sobre os ledgers que as skills produzem. Um resíduo de ponto flutuante a montante aparece como um delta ínfimo, que não é arredondado nem filtrado por tolerância.

**N31.5 — consumidores.** O motor é sob demanda, como N24–N28: `PipelineService.evaluate_levers` e a rota `alavancas-exatas`. Os documentos do run (resumo executivo, relatório) e a Skill 08 não executam o motor durante o pipeline, porque cada candidato custa uma reexecução 04 → 06. Eles apontam para a avaliação sob demanda e não exibem número de alavanca.

Evidência: oráculo `levers_reference.py` e vetor `economic_levers_v1.json` (geração dos candidatos, ordenação, recomendação e falha da identidade); paridade com `candidatos` e `ranking_from`; E2E ouro com o ranking fixado nos dois RFPs.

## N32 — simulação MCP sobre o avaliador contrafactual (#267)

`simular_cenario_replan` devolve o efeito exato de N30 no lugar do fator de produtividade linear em ponto flutuante (removido). A simulação nada persiste.

**N32.1 — tradução da chamada.** A ferramenta traduz `tipo` e `parametros` em uma alavanca de N29:

- **`lever_adjust`** (contrato do app `diagnostico-pe`):
  - `fator_equipes` é um número; ausente vale 1. Um fator diferente de 1 é a alavanca `equipe`, que ainda não tem transformação exata (`ALAVANCA_SEM_TRANSFORMACAO`, N30.3). Ela não é combinada com a jornada, porque um efeito parcial seria enganoso.
  - `horas_dia` e `dias_semana` ausentes ou `0` não mudam o regime (contrato legado do app). Os demais valores entram como a alavanca `jornada`, validada por N30.3.
  - Sem nenhum parâmetro alterado, a chamada é `PARAMETRO_INVALIDO`.
- **Outro `tipo`:** é a própria alavanca de N29, com `parametros` sem tradução. Um tipo fora de N29.1 é `PARAMETRO_INVALIDO`.

**N32.2 — resposta.** A resposta traz:

- `alavanca`, a alavanca traduzida (nula quando a tradução recusa);
- `contrafactual`, o resultado N30 da versão corrente do projeto;
- `financeiro_exato_atual`, a visão exata compacta.

Uma recusa de tradução é `NOT_EVALUATED` com o motivo, sem reexecução. Um projeto sem run concluído da versão é `SEM_RUN` (N30.1). Não há estimativa linear nem ponto de equilíbrio legado.

Evidência: oráculo `mcp_simulation_reference.py` e vetor `economic_mcp_simulation_v1.json` (tradução); paridade com `alavanca_da_simulacao`; E2E ouro da ferramenta sobre o RFP de referência, que reproduz o delta fixado de N30.

## N33 — reconciliação P17 sem o diagnóstico legado (#234)

Decisão do owner (#234, W5). A reconciliação P17 (`concilium.p17.skill06-reconciliation.v2`) não compara mais o custo por atividade com o diagnóstico em ponto flutuante da Skill 06 (`custos_atividades`, removido do canônico).

**N33.1 — motivo.** A comparação era circular:

- nas atividades cobertas, a Skill 05 grava o próprio custo exato do P16 arredondado a centavos;
- a Skill 06 reparte esse valor por semana em ponto flutuante;
- o P17 o comparava de volta com o exato, com tolerância de um centavo.

Não havia fonte independente, só arredondamento, que podia dar um NOGO falso na borda da tolerância. O diagnóstico vazio, por sua vez, derrubava o portão da Skill 06.

**N33.2 — o que o P17 verifica.** Tudo é exato, sem tolerância:

- o P18 preserva os lançamentos, o K contratual e o MOB/DEMOB do pool reconstruído da Skill 05;
- a moeda do P18 é a das testemunhas P16;
- o K ativo por atividade da testemunha P16 fecha no K ativo do pool;
- a alocação de standby/MOB/DEMOB por cadeia (N4) fecha nos custos de ciclo de vida do P16.

Qualquer falha dá `NOGO` com os motivos. Cada linha de `activity_costs` publica só `exact_p16_active_k` e `allocated_p16_standby_and_mobility`, que N20 lê. As colunas e os totais do diagnóstico, os invariantes `activity_diagnostics_match_p16_active_k` e `pool_covers_activity_k` e a `tolerance` saíram.

**N33.3 — consequência.** O custo por atividade exato é o de N20. Nenhum custo de atividade em ponto flutuante é calculado ou persistido.

## N34 — campos de custo em ponto flutuante removidos da equipe (#234)

Decisão do owner (#234, W5). O custo por atividade exato é o de N20, derivado das testemunhas P16. Nenhuma decomposição de custo em ponto flutuante por equipe ou por partição é calculada ou persistida.

**N34.1 — campos removidos.** São descartados na leitura de canônicos antigos, nunca convertidos:

| modelo | campos |
|---|---|
| `EquipeDireta` | `custo_inst_mo`, `custo_inst_eq`, `custo_inst_comb`, `custo_inst_mat`, `custo_inst_mob_demob`; `gamma_mao_obra_catalogo`, `gamma_equipamentos_catalogo`, `gamma_material_catalogo`, `gamma_combustivel_catalogo`, `custo_ocioso_equipamentos`, `custo_operacao_mensal`, `custo_total_autonomo`, `fracao_atribuicao`, `custo_reconciliado_planejamento` (só gravados, sem leitor) |
| `FuncaoEquipeDireta` | `custo_encargos_mensal_unitario` (só gravado, sem leitor) |
| `CustoParticionadoItem` | `custo_inst_mo`, `custo_inst_eq`, `custo_inst_comb`, `custo_inst_mat` |
| `EquipamentoEquipeDireta` | `custo_mensal_total` |
| `CanonicalModel` | `custos_atividades` (N33) |

Os demais campos do registro são preservados sem alteração.

**N34.2 — sem regravação do exato.** A Skill 05 não grava mais o custo exato do P16, arredondado, de volta na equipe. Essa regravação era a origem da comparação circular de N33. O custo MO/EQ exato por atividade só existe na forma racional de N20.

**N34.3 — leitores.** Um leitor que dependia desses campos não recebe substituto em ponto flutuante:

- o vetor O da campanha publica `custo_mob_window_total = None` (sem testemunha exata, nunca zero);
- a projeção de benchmark rateia o `custo_total` legado pelas parcelas mensais da equipe. Esses custos mensais e o `custo_total` da equipe saem em etapa posterior do #234.

Evidência: oráculo `team_cost_fields_reference.py` e vetor `economic_team_cost_fields_v1.json`; paridade com os modelos `EquipeDireta`, `CustoParticionadoItem`, `EquipamentoEquipeDireta` e `CanonicalModel` (`test_team_cost_fields_parity.py`).

## N35 — ociosidade legada da Skill 05 pela tarifa P16 declarada (#234)

Decisão do owner (#234, W5, opção A). As cadeias de perpetuação (ADR-073) e o ciclo de vida das instâncias (ADR-085) da Skill 05 deixam de decidir com o custo em ponto flutuante da equipe. Para um tipo de recurso com tarifa P16 exata declarada (`p16_exact_tariffs`, N8), a decisão usa essa tarifa.

**N35.1 — regra.** Seja `k ≥ 1` o número de semanas de um intervalo entre dois trechos de uso de uma unidade. A unidade é mantida ociosa durante o intervalo se, e somente se:

```
k ≤ min(max_idle_gap, gap_max_viavel)   e   k · idle_week ≤ mobilize + demobilize
```

O cálculo é racional e exato. No empate, a unidade é mantida. O teto é o mesmo que a testemunha P16 aplica (`max_idle_gap_effective`). Na cadeia, a regra só vale se a demanda nas duas bordas do intervalo for positiva; caso contrário, a unidade não é mantida.

**N35.2 — onde se aplica.**
- Na cadeia de perpetuação: manter ociosa une os dois trechos na mesma cadeia; caso contrário, a cadeia termina e outra começa.
- No ciclo de vida da instância: o intervalo é classificado como ocioso ou desmobilizado (`off`). Com tarifa declarada, a classificação sempre ocorre, mesmo com `idle_week` nulo.
- No contrato: `gap_max_economico` passa a ser o teto de N35.1, e as taxas registradas de mobilização, desmobilização e ociosidade são as da tarifa.

**N35.3 — sem tarifa declarada.** Tipos sem tarifa P16, ou seja, com contrato desconhecido (`UNKNOWN_CONTRACT`) ou vindos do caminho legado, mantêm a regra legada até a remoção do custo da equipe (#234).

**N35.4 — testemunha.** A testemunha P16 não repete mais o limite legado (`gap_max_economico_legado`). Suas tarifas, cadeias e custos não mudam.

**N35.5 — consequência.** Em projetos com tarifa declarada, as cadeias, o `n_cadeias`, a mobilização por instância, as semanas `off` e os segmentos ociosos podem mudar. As impressões digitais dos certificados mudam com eles. Os ledgers exatos e o custo exato não mudam, porque não leem esses campos.

Evidência: oráculo `p16_idle_rule_reference.py` e vetor `economic_p16_idle_rule_v1.json`; paridade com `p16_idle_rule.regra_ociosidade`, com a cadeia de perpetuação e com o ciclo de vida das instâncias (`test_p16_idle_rule_parity.py`).

## N36 — dinheiro legado fora dos documentos (#234)

Os campos em float de instâncias, contratos e equipes ainda existem no modelo enquanto os produtores da Skill 05 não forem removidos, mas nenhum documento os serve.

**N36.1 — instâncias e resumo de utilização.** No `relatorio.json`, cada registro de `instancias_recurso` omite `custo_standby`, `economia_desmobilizacao_antecipada`, `semanas_antecipacao_possivel` (derivado de dinheiro), `custo_ativo_mo`, `custo_ativo_eq`, `custo_ativo_comb`, `custo_ativo_mat`, `custo_idle_mo`, `custo_idle_eq`, `custo_mob_instancia`, `custo_demob_instancia` e `custo_instancia_total`. Cada registro de `resumo_utilizacao_contratos` omite `custo_standby_total`. Os demais campos (ciclo de vida, semanas, utilização) são servidos inalterados. O custo do pool é o exato (N19).

**N36.2 — linhas EQUIPE.** Cada linha traz apenas `equipe_id`, `item_id`, `cpu_id` e `permanencia_meses`.

**N36.3 — tabela de ciclo de vida do PDF.** As colunas são Frente/Recurso, Tipo, Mob., Desmob., Sem. Ativas e Utiliz.; não há coluna de custo.

**N36.4 — razão indireto/direto.** Quando o perfil declara `razao_indireto_direto_alvo` e há equipes, a Skill 06 registra `VAL-POL-INDIRETO` com status `INFO` e `NOT_EVALUATED` na mensagem. Sem política declarada ou sem equipes, não registra nada. O dinheiro legado nunca é comparado.

Evidência: oráculo `legacy_money_documents_reference.py`, vetor `economic_legacy_money_documents_v1.json`, paridade `test_legacy_money_documents_parity.py`.

## N37 — compressão de cronograma pela tarifa P16 declarada (#234)

Decisão do owner (#234, W5, opção A). A análise de compressão por k-scaling (NEP-038, Skill 09) deixa de usar as taxas legadas em float do contrato. Seu dinheiro passa a ser exato.

**N37.1 — fontes.** A tarifa de um tipo de recurso `r` é a tarifa P16 declarada na testemunha do contrato (`p16_global_assignment.tariff`), com `mobilize`, `demobilize` e `idle_week` em decimal exato. O custo semanal do projeto é `C = preço exato / makespan`, calculado só quando a visão financeira exata está `AVALIADO` e `preço > 0`; caso contrário a análise não é produzida.

**N37.2 — dinheiro de um fator k.** Para uma atividade com gargalo `r`, `n` unidades base, duração nova `d' = ⌈d/k⌉` e ganho de makespan `Δ` (física inalterada), com `ι = 1/5`:

```
custo_extra = n · (k − 1) · (mobilize + demobilize + idle_week · d' · ι)
poupanca    = Δ · C
roi         = poupanca / custo_extra              se custo_extra > 0 e Δ > 0
            = 0                                   se custo_extra > 0 e Δ ≤ 0
            = infinito                            se custo_extra = 0 e Δ > 0
            = indefinido (não viável)             se custo_extra = 0 e Δ ≤ 0
```

Tudo racional; nenhum arredondamento antes da exibição.

**N37.3 — sem tarifa.** Se `r` não tem tarifa declarada, a física (γ, makespan, classe de criticidade) é avaliada, mas `custo_extra`, `poupanca` e `roi` da atividade ficam `NOT_EVALUATED`, com o motivo, e ela não tem `k` ótimo.

**N37.4 — k ótimo.** Um fator é viável se o dinheiro é avaliado, `Δ > 0` e (`roi` infinito ou `roi > 1`). O `k` ótimo é o de maior `roi` entre os viáveis (infinito acima de qualquer valor); no empate, o menor `k`.

**N37.5 — documento.** `COMPRESSAO_CRONOGRAMA` traz, por item e por `k`, os valores exatos (`*_exato`/`*_exata`, frações em texto), `roi_infinito`, `status_monetario` e `motivos`; os números sem sufixo são aproximações de exibição. O relatório em markdown mostra "não avaliado" no ROI dos itens sem tarifa.

Evidência: oráculo `compression_money_reference.py`, vetor `economic_compression_money_v1.json`, paridade `test_compression_money_parity.py`.

## N38 — planilhas sem dinheiro legado das equipes (#234)

As abas da planilha de resultado que imprimiam o custo em float da equipe (função, equipamento, combustível, material, custo fixo e custo total) passam a ser só físicas. O custo direto exato está em RESULTADO (ledger exato) e nas análises exatas (N18, N20).

**N38.1 — colunas.** Cada aba tem exatamente estas colunas de cabeçalho:

| Aba | Colunas |
|---|---|
| `EQUIPE.DIRETO` | Item ID, CPU ID, Nome / Tipo, Papel, Qtd, Perm. (m), Nº Eq. |
| `DIRETOS.DET` | Tipo, Código, Descrição, Papel, Qtd, Perm. (meses) |
| `MEMORIAL.MAO_OBRA` | Funcao ID, Descricao, Papel, Qtd Base |
| `MEMORIAL.EQUIPAMENTOS` | Equip ID, Descricao, Qtd Base, Consumo (L/h) |
| `MEMORIAL.CATALOGO`, seção 2 | Item ID, CPU ID, Função ID, Descrição, Num. Pessoas, Cat. Sindical |
| `MEMORIAL.CATALOGO`, seção 3 | Item ID, CPU ID, Equip. ID, Descrição, Num. Unidades, Consumo (L/h) |
| `CAMPANHA.FROTA` | Instancia, Tipo Equip., Sem. Entrada, Sem. Saida, Sem. Ativas, Sem. Standby, Atividades |

Na seção 1 de `MEMORIAL.CATALOGO` sai a coluna "Custo Fixo/Mês". Os preços unitários de catálogo dessa seção não são dinheiro da equipe e ficam fora deste item.

**N38.2 — sem totais legados.** `EQUIPE.DIRETO` e `DIRETOS.DET` não têm linhas de subtotal ou total. O nome definido `TOTAL_DIRETO` não existe. A linha de combustível de `DIRETOS.DET` aparece quando o equipamento declara consumo (`consumo_litros_hora > 0`) e traz esse consumo; não depende de custo.

**N38.3 — campanhas.** `CAMPANHA.FROTA` mostra o número de campanhas e declara custos e economia como não avaliados. Não há alertas `VAL-CAMP-01`, que comparavam custos em float de standby e dispensa.

**N38.4 — fechamento.** Nenhuma célula dessas abas contém um valor lido de um campo de dinheiro legado da equipe, da função ou do equipamento.

Evidência: oráculo `legacy_money_sheets_reference.py`, vetor `economic_legacy_money_sheets_v1.json`, paridade `test_legacy_money_sheets_parity.py`.

## N39 — sem dinheiro de instância nem partição causal na Skill 05 (#234)

A Skill 05 deixa de calcular o custo em ponto flutuante por instância (ADR-085, `LifecycleEngine`) e a partição causal desse custo por item (ADR-083/084). O dinheiro do pool é o da decomposição exata (N19) e dos ledgers exatos, que não leem esses campos.

**N39.1 — instância.** `InstanciaRecurso` não tem os campos `custo_standby`, `economia_desmobilizacao_antecipada`, `semanas_antecipacao_possivel`, `custo_ativo_mo`, `custo_ativo_eq`, `custo_ativo_comb`, `custo_ativo_mat`, `custo_idle_mo`, `custo_idle_eq`, `custo_mob_instancia`, `custo_demob_instancia` e `custo_instancia_total`. Ao ler um canônico persistido, esses campos são descartados e os demais ficam como estão.

**N39.2 — partição.** O modelo `CustoParticionadoItem` deixa de existir, e `RecursoContrato` perde `particao_por_item`, que é descartado na leitura. A linha de `CustoParticionadoItem` em N34.1 fica substituída por esta cláusula.

**N39.3 — sem reescrita.** A Skill 05 não reescreve mais `custo_total_contrato` nem o `custo_total` da equipe com o custo instancial, e não aplica o teto de benchmark sobre esse custo. Esses dois campos legados ficam como saem da construção do contrato (quantidade × custo unitário × semanas) e da atribuição por machine-weeks, até a sua remoção (#234). A atribuição de cada item continua sendo a soma, sobre os contratos que o cobrem, da parcela do contrato, `round(custo_total_contrato · round(mw/Σmw, 6), 2)`. Percorrendo os contratos na ordem, o tipo do contrato do item passa a ser o do contrato cuja parcela é maior ou igual à soma acumulada até ali.

**N39.4 — física preservada.** O ciclo de vida da instância continua: semana de mobilização, semana de desmobilização, semanas `off`, desmobilização antecipada aplicada e segmentos ociosos. A classificação de cada intervalo segue N35 (tarifa P16 declarada; sem ela, a regra legada de N35.3). As cadeias de perpetuação, as testemunhas P16 e os ledgers exatos não mudam.

**N39.5 — auditoria.** As validações `VAL-P17-*` da Skill 05, que auditavam o dinheiro instancial legado, deixam de ser emitidas.

Evidência: oráculo `instance_money_reference.py`, vetor `economic_instance_money_v1.json`, paridade `test_instance_money_parity.py`.

## N40 — ociosidade sem tarifa P16: nenhum intervalo fica ocioso (#234)

Decisão do owner (#234, W5, opção A). Para um tipo de recurso sem tarifa P16 exata declarada, a física da Skill 05 não usa mais custo em ponto flutuante nem a heurística por tempo (`delta_max`). Nenhum intervalo entre usos é mantido ocioso. Esta cláusula substitui N35.3; com tarifa declarada, N35 continua valendo.

**N40.1 — cadeia.** Os itens que se sobrepõem ou se tocam formam um trecho contínuo. Sem tarifa, cada trecho é uma cadeia: todo intervalo `k ≥ 1` entre dois trechos encerra a cadeia e abre outra, com nova mobilização. O tipo que tem dois ou mais trechos recebe uma única validação `VAL-POOL-SEM-TARIFA-P16` (AVISO). A validação `VAL-POOL-MOB-ZERO` deixa de existir.

**N40.2 — ciclo de vida da instância.** Sem tarifa, toda instância usada tem ciclo de vida. Sejam `a₁ < … < aₙ` as semanas em que ela produz e `[c₀, c₁]` o intervalo do contrato:
- semana de mobilização: `a₁`;
- semanas `off`: `(a₁ − c₀) + (c₁ − aₙ)`, mais o tamanho de cada intervalo interno;
- desmobilização antecipada aplicada: `c₁ > aₙ`;
- semana de desmobilização: `aₙ` se houver desmobilização antecipada, senão `c₁`;
- segmentos ociosos: nenhum.

Uma instância nunca usada não tem ciclo de vida: mobilização e desmobilização vazias, zero semanas `off`. Antes, sem tarifa e sem taxa de ociosidade em float, a instância cobria o contrato inteiro sem ciclo de vida. Agora o ciclo é sempre calculado.

**N40.3 — alcance.** Nos cenários golden todos os tipos têm tarifa declarada; nada muda neles. Sem tarifa, o contrato é desconhecido (`UNKNOWN_CONTRACT`) e o resultado financeiro exato já é não avaliado. Esta cláusula muda só a física desses tipos: cadeias, `n_cadeias`, mobilização por instância, semanas `off` e segmentos ociosos.

Evidência: oráculo `p16_no_tariff_reference.py`, vetor `economic_p16_no_tariff_v1.json`, paridade `test_p16_no_tariff_parity.py`.

## N41 — sem relatório de oportunidades de compartilhamento (#234)

O relatório de oportunidades de compartilhamento (ADR-078 e ADR-133) é uma análise em ponto flutuante: economia potencial `delta_c_pot`, eficiência `eta`, penalidade `lambda0`, viabilidade por `gap_max` em float e o balanço `delta_custo_frota − delta_indiretos` dos pares paralelos. Ele não tem testemunha exata e nenhuma decisão física o lê: o `lambda0` nunca chegou ao escalonador. Pela norma da W5, sai.

**N41.1 — modelo canônico.** O canônico não tem o campo `relatorio_oportunidades`. Os modelos `RelatorioOportunidades`, `OportunidadeCompartilhamento` e `OportunidadeCompartilhamentoParalelo` deixam de existir. Um canônico persistido com essa chave é lido normalmente e a chave é ignorada.

**N41.2 — Skill 05.** A Skill 05 não faz o pré-processamento de compartilhamento nem a detecção de pares paralelos. Por isso:
- não emite `VAL-PRE-PROCESSAMENTO-OK`, `VAL-PRE-PROCESSAMENTO-SKIP`, `VAL-OPT-INVIAVEL` nem `VAL-OPP-PARALELO-OK`;
- não regrava os campos de taxa do contrato depois de construí-lo.

**N41.3 — documentos.** O `relatorio.json` não tem a chave `relatorio_oportunidades`. O relatório Markdown não tem a seção "Oportunidades de Compartilhamento de Recursos", mesmo que o payload de entrada traga a chave antiga.

**N41.4 — alcance.** Nenhum número exato muda. Os campos de taxa em float do contrato continuam até o PR que os remove. O valor deles no canônico pode mudar, porque o pré-processamento deixa de regravá-los, mas nenhuma decisão física os lê.

Evidência: oráculo `sharing_report_reference.py`, vetor `economic_sharing_report_v1.json`, paridade `test_sharing_report_parity.py`.

## N42 — o roster de MO não regrava o contrato de pool (#234)

A substituição do custo de MO do contrato de pool pelo roster real (ADR-156, ligada na Skill 05 pela ADR-173 F6) regravava três campos em float do contrato: `custo_unit_semanal_mo`, `custo_unit_semanal` e `custo_total_contrato`. Desde a N40, nenhuma decisão física lê essas taxas. Elas não têm testemunha exata e vão ser removidas. Pela norma da W5, a substituição sai.

**N42.1 — contrato.** O contrato de pool que a Skill 05 produz é o mesmo com ou sem `inputs["roster_mo"]`, campo a campo. Cobertura parcial ou total do roster não muda nada.

**N42.2 — o que fica.** O critério de cobertura de uma função continua: o número de indivíduos distintos do roster com aquele `funcao_id` deve ser `≥ necessário`. Ele é usado pelos indiretos da Skill 06 (ADR-173 D9/D10/F7), que saem no PR dos indiretos.

**N42.3 — alcance.** Nenhum número exato muda. Os goldens não declaram roster.

Evidência: oráculo `roster_contract_reference.py`, vetor `economic_roster_contract_v1.json`, paridade `test_roster_contract_parity.py`.

## N43 — sem estágio de custos indiretos em float na Skill 06 (#234)

O estágio de custos indiretos da Skill 06 (a antiga skill 07) calculava ADM, TOP, LAB, QSMS e MOB em ponto flutuante. Ele usava bottom-up por roster, dimensionamento, alojamento, a política DV4 e a dedução de MOB do pool, e gravava `indiretos` e `indiretos_semanal` no canônico. Os indiretos de canteiro do preço exato vêm só da declaração exata N10 (P20). Nenhum gate do certificado e nenhuma decisão física lê o estágio em float. Pela norma da W5, ele sai inteiro.

**N43.1 — modelo canônico.** O canônico não tem os campos `indiretos` nem `indiretos_semanal`. Os modelos `Indireto`, `Mobilizacao`, `IndirectoCostComponent`, `IndirectoCategoria` e `IndiretoSemanal` deixam de existir. Um canônico persistido com essas chaves é lido normalmente e as chaves são ignoradas. Isto estende a N13.1: das chaves `planejamento`, `indiretos`, `indiretos_semanal` e `indiretos_com_bdi`, só `planejamento` fica.

**N43.2 — Skill 06.** A Skill 06 tem dois estágios: precificação e consolidação. Ela não emite `VAL-IND-OK`, `VAL-IND-PRECONDICAO`, `VAL-IND-POL-01` nem `VAL-INDIR-MOB-BLOQUEADO`. A regra N36.4 continua e passa para a própria Skill 06: se o perfil declara `razao_indireto_direto_alvo` e há equipes diretas, ela registra um único `VAL-POL-INDIRETO` INFO marcado `NOT_EVALUATED`; nos outros casos, nada. Os campos de perfil `categorias_indireto` e `razao_indireto_direto_alvo` continuam, porque são declarações sem dinheiro. O critério de cobertura da N42.2 perde seu único consumidor e sai da produção. Os vetores dele ficam como referência do oráculo N42.

**N43.3 — variáveis de decisão.** A variável `dv4_indirect_policy` (lean/standard/robust) deixa de existir. As variações de cenário cobrem só DV1–DV3, e uma DV4 persistida é ignorada na leitura. O otimizador não roda mais o estágio de indiretos nem verifica orçamento de indiretos.

**N43.4 — documentos.**
- O `relatorio.json` não tem a chave `INDIRETOS`.
- A planilha não tem as abas `INDIRETOS.DET` nem `EQUIPE.INDIRETO.{QSMS,TOP,LAB,ADM}`.
- A aba `INDIRETOS.RES` mostra só os KPIs do ledger exato.
- O fluxo de caixa mensal não tem custos diretos nem indiretos em float.
- A UI não tem o editor de indiretos por categoria.
- A comparação de benchmarks não tem a etapa de indiretos.

**N43.5 — alcance.** Nenhum número exato muda. Os campos de taxa em float do contrato de pool continuam até a etapa que os remove.

Evidência: oráculo `indirect_stage_reference.py`, vetor `economic_indirect_stage_v1.json`, paridade `test_indirect_stage_parity.py`, golden `test_no_float_indirect_stage`.

## N44 — sem resolução de BDI em float na Skill 06 (#234)

A precificação e a consolidação da Skill 06 resolviam uma tabela de BDI em ponto flutuante. A ordem era: override manual `bdi_aplicado`, cenário tributário `tax_scenario`, `tabela_bdi` e as alíquotas da jurisdição sobre `DEFAULT_BDI_TABELA`. A precificação validava a faixa (`VAL-POL-BDI`) e a margem mínima. A consolidação gravava a tabela em `tabela_bdi_efetiva`. Desde #223, nada disso é aplicado a preço. O BDI do preço exato vem só das camadas declaradas (N9/N13). O cubo, o memorial e o preço que liam a tabela foram removidos ou reconstruídos em exato, e nenhum gate a lê. Pela norma da W5, a resolução sai.

**N44.1 — precificação.** A precificação não lê `bdi_aplicado`, `tax_scenario`, `tabela_bdi` nem `aliquotas_bdi_jurisdicao`. Com ou sem essas entradas, o `planejamento` é o mesmo, campo a campo. Ela não emite `VAL-POL-BDI`, `VAL-BDI-FONTE`, `VAL-BDI-PARSE`, `VAL-BDI-JURISDICAO`, `VAL-BDI-REGIME` nem `VAL-BDI-MARGEM-INSUFICIENTE`.

**N44.2 — consolidação e canônico.** A consolidação não emite `VAL-CONSOL-BDI-FONTE`, `VAL-CONSOL-BDI-PARSE`, `VAL-CONSOL-BDI-PERFIL`, `VAL-CONSOL-BDI-JURISDICAO` nem `VAL-CONSOL-BDI-REGIME`. O canônico não tem o campo `tabela_bdi_efetiva`. Um canônico persistido com essa chave é lido normalmente e a chave é ignorada.

**N44.3 — entradas.**
- O runtime não injeta `aliquotas_bdi_jurisdicao` na Skill 06.
- A referência de benchmark não deriva `bdi_aplicado` da `tabela_bdi`.
- A aba de BDI em float da planilha (`render_bdi`), que já não era gerada, sai do código.

**N44.4 — alcance.** Nenhum número exato muda. Ficam para o PR seguinte:
- o perfil `PerfilBdiProjeto` em float, com `bdi-update` na CLI e no MCP e o congelamento no storage;
- o editor em float da UI;
- `DEFAULT_BDI_TABELA`.

Evidência: oráculo `legacy_bdi_reference.py`, vetor `economic_legacy_bdi_v1.json`, paridade `test_legacy_bdi_parity.py`, golden `test_no_float_bdi_resolution`.

## N45 — sem perfil BDI em ponto flutuante (#234)

O perfil BDI do projeto em float (`PerfilBdiProjeto`: `tributario` + `lucro`) era gravado pela CLI `bdi update`, pela ferramenta MCP `salvar_perfil_bdi` e pelo editor float da UI. Ao lado dele havia a tabela `TabelaBdi`/`DEFAULT_BDI_TABELA`, os cenários tributários `TaxSimulationScenario` e os resolvedores. Desde a N44, nada na Skill 06 lê esses objetos. O preço exato só lê a declaração exata N9.1, e o perfil em float nunca foi convertido. Pela norma da W5, o perfil em float sai.

**N45.1 — domínio.** Deixam de existir:
- `PerfilBdiProjeto`, `PerfilTributarioProjeto`, `PerfilLucroProjeto`, `AplicacaoTributaria`, `CheckboxTributo` e `BdiPerfilDiff`;
- `TabelaBdi`, `ComponentesBdi`, `DEFAULT_BDI_TABELA`, `CategoriaBdi`, `TaxSimulationScenario`, `TaxRegimeVersion` e `CENARIOS_TRIBUTARIOS`;
- os resolvedores `resolver_componentes_bdi`, `resolver_bdi_cbs_ibs`, `resolver_bdi_jurisdicao` e `resolve_bdi_tabela`;
- os encargos `EncargosRegime`, `TabelaEncargos` e `DEFAULT_ENCARGOS`, que não tinham leitor;
- o `BDIOverride` dos overrides de projeto.

Do pacote `financial.bdi` fica só `DecomposicaoEquipamento` (catálogo).

**N45.2 — CLI.** `bdi update` grava só um arquivo com o schema da declaração exata (`concilium.projeto.bdi-exato.v1`). Qualquer outro JSON, inclusive `tributario` + `lucro`, é recusado com código de saída 1 e nada é gravado.

**N45.3 — MCP.** Se `salvar_perfil_bdi` recebe `tributario` ou `lucro`, retorna erro e não grava nada. Isso vale mesmo quando vem junto uma `declaracao_exata` válida. Só `declaracao_exata`, quando válida, é gravada.

**N45.4 — UI.** A aba de BDI mostra só a declaração exata. Não há editor de BDI em float nem seção "Salvar BDI" de `bdi_aplicado` nos overrides.

**N45.5 — arquivos legados.** Um `bdi/perfil_bdi.json` já gravado continua só identificado como legado. O preço exato fica não avaliado com motivo (N9.1), e os valores dele nunca são exibidos nem convertidos. Um `bdi_perfil`/`perfil_bdi` passado à Skill 06 continua recusado com motivo.

**N45.6 — alcance.** Nenhum número exato muda.

Evidência: oráculo `float_bdi_profile_reference.py`, vetor `economic_float_bdi_profile_v1.json`, paridade `test_float_bdi_profile_parity.py`.

## N46 — contrato de pool sem dinheiro em float (#234)

O contrato de pool da Skill 05 (`RecursoContrato`) carregava taxas e custos em float derivados do custo legado das equipes:
- a taxa unitária semanal e a sua decomposição (MO/EQ/combustível/material, locação/manutenção, `rho_idle_eq`);
- o custo total do contrato, o mob/desmob e o standby do contrato;
- as taxas unitárias de mob/desmob/ociosidade, a unidade de faturamento e o gap econômico.

A cadeia de perpetuação tinha um `custo_standby` e o resumo de utilização um `custo_standby_total`. A Skill 05 também reescrevia o `custo_total` da equipe com a parcela do contrato por machine-weeks e marcava o `contrato_tipo_id` pela maior parcela (N39.3). Desde a N35/N40, nada disso decide a física: a ociosidade entre usos só segue a tarifa P16 exata declarada, e sem ela nenhum intervalo fica ocioso. O dinheiro do pool é o exato (testemunha P16, N19). Pela norma da W5, o dinheiro em float do contrato sai.

**N46.1 — contrato só físico.** Deixam de existir em `RecursoContrato`:
- `custo_unit_semanal`, `custo_total_contrato`, `custo_mob_desmob_contrato` e `custo_standby_total`;
- `custo_mob_unit`, `custo_demob_unit`, `custo_idle_semanal_unit`, `unidade_faturamento` e `gap_max_economico`;
- `custo_unit_semanal_mo`, `custo_unit_semanal_eq`, `custo_unit_semanal_comb`, `custo_unit_semanal_mat`, `rho_idle_eq`, `custo_unit_semanal_locacao` e `custo_unit_semanal_manutencao`.

Também saem `CadeiaPerpetuacao.custo_standby`, `ResumoUtilizacaoContrato.custo_standby_total` e `EquipeDireta.contrato_tipo_id`. Canônicos antigos que tragam esses campos continuam legíveis: os campos são ignorados.

**N46.2 — construção.** O contrato de um tipo é físico:
- `quantidade_contratada` = min(pico da demanda semanal, capacidade do pool), sendo a demanda semanal a soma de `required` dos itens ativos;
- `semanas_contrato` = última semana ativa − primeira + 1;
- `r_naive` = Σ `required`;
- `n_cadeias` = número de cadeias. Sem tarifa P16, há uma cadeia por trecho contínuo de uso: itens que se sobrepõem ou se tocam ficam no mesmo trecho.

Um `resource_costs` no spec RCPSP, bem formado ou não, é ignorado. O spec derivado do canônico não o produz mais.

**N46.3 — sem reescrita da equipe.** O contrato não reescreve o `custo_total` nem zera o mob/desmob da equipe, e não atribui tipo de contrato à equipe. Isso substitui a N39.3, que mantinha a atribuição por machine-weeks até esta remoção.

**N46.4 — mensagens e benchmark.** `VAL-POOL-CONTRATO-OK` e `VAL-SLOT-STANDBY-ALTO` não citam valores em R$. A comparação de algoritmos não reporta mais `mob_cost`.

**N46.5 — alcance.** Nenhum número exato muda. O dinheiro legado das equipes (`custo_total` e componentes) fica até a sua própria remoção (plano W5, etapa 5).

Evidência: oráculo `pool_contract_money_reference.py`, vetor `economic_pool_contract_money_v1.json`, paridade `test_pool_contract_money_parity.py`.

## N47 — sem análise de campanhas por dinheiro na Skill 04 (#234)

A Skill 04 rodava, em melhor esforço, o construtor de campanhas ADR-059 (`CampanhaEquipamentoBuilder`). Ele agrupava os usos de cada equipamento em "campanhas" de permanência com um limite de gap derivado do `custo_mensal` em float do equipamento da equipe (`RegimePermanencia.estimado`), gravava `analise_campanhas` no canônico e emitia `VAL-CAMP-01`. Esse era o único ponto em que o dinheiro legado da equipe decidia uma grandeza física (o agrupamento e o número de instâncias da campanha). A aba `CAMPANHA.FROTA` exibia essas campanhas. A permanência física das unidades já é a das instâncias do contrato de pool da Skill 05: a entrada, a saída e as semanas ociosas seguem a tarifa P16 exata (N35) ou, sem ela, nenhuma ociosidade (N40). Pela decisão D1 do plano W5, a análise de campanhas sai.

**N47.1 — Skill 04.** A Skill 04 não constrói mais campanhas e não emite `VAL-CAMP-01`. Ela produz só os intervalos de atividade. Deixam de existir `CampanhaEquipamentoBuilder`, `RegimePermanencia`, `InstanciaEquipamento`, `AlocacaoInstancia`, `CampanhaEquipamento` e `AnaliseFrequenciaCampanhas`.

**N47.2 — canônico.** O campo `analise_campanhas` deixa de existir. Um canônico antigo que o traga continua legível: o campo é ignorado.

**N47.3 — aba `CAMPANHA.FROTA`.** A aba lista as instâncias de recurso da Skill 05, em ordem de (tipo, número), com estas colunas:
- Instancia;
- Tipo Recurso;
- Sem. Entrada (`semana_mobilizacao`, ou `semana_entrada` quando vazia);
- Sem. Saida (`semana_desmobilizacao`, ou `semana_saida` quando vazia);
- Sem. Ativas;
- Sem. Standby;
- Atividades (as `atividades_cobertas`, separadas por " | ").

Sem instâncias, a aba diz que não há instâncias de recurso. A aba não exibe dinheiro e ignora qualquer `analise_campanhas` remanescente. Isso substitui a coluna "Tipo Equip." da N38.1.

**N47.4 — alcance.** Nenhum número exato muda. A campanha ADR-070 (exploração de configurações GO) é outro conceito e não é afetada.

Evidência: oráculo `skill04_campaign_reference.py`, vetor `economic_skill04_campaign_v1.json`, paridade `test_skill04_campaign_parity.py`.

## N48 — sem custo em float no cubo de roster real (#234)

O cubo de roster real (ADR-174) calculava, em ponto flutuante, o custo direto, indireto e total de cada indivíduo e ativo real do roster do escopo, por semana. Ele multiplicava salário, encargos, benefícios e insumos de RH do catálogo (ADR-154/155/158/160/173) e o aluguel dos ativos por frações de semana. Nada desse custo tem livro exato, e nenhum leitor do caminho exato o consome. Pela norma da W5, uma análise sem testemunha exata responde `NOT_EVALUATED` com motivo, e nada é estimado no lugar.

**N48.1 — projeção.** Toda face do cubo (`resumo_por_instancia`, `resumo_por_grupo`, `resumo_por_categoria`, `custo_temporal`) responde `status = NOT_EVALUATED` com um único motivo `ROSTER_SEM_LIVRO_EXATO`. A resposta não traz linhas nem colunas, e `totais` é nulo. A face inválida cai em `resumo_por_instancia` e a granularidade inválida cai em `mes`, como antes. Os filtros pedidos (`categoria`, `grupo_id`, `instancia_id`, `top_n`) são ecoados sem efeito.

**N48.2 — o que sai.** Saem o construtor e o modelo do cubo (`CuboRosterRealBuilder`, `CuboRosterReal`, `CelulaRosterReal`) e os cálculos de custo do roster (`roster_custo_mo`, `roster_custo_equipamento`, `rh_custo_catalogo`). O serviço, a rota REST e a ferramenta MCP `explorar_roster_real` mantêm a assinatura e não carregam mais o roster nem o catálogo para a projeção. A ferramenta MCP repassa `status` e `motivos`.

**N48.3 — alcance.** Os dados do roster (indivíduos, ativos e seus valores declarados) continuam no escopo como entrada do usuário. Nenhum número exato muda.

Evidência: oráculo `roster_cube_reference.py`, vetor `economic_roster_cube_v1.json`, paridade `test_roster_cube_parity.py`.

## N49 — equipes diretas sem dinheiro em float (#234)

A Skill 05 dimensionava cada equipe direta e lhe atribuía um custo em ponto flutuante:
- salário, encargos e horas extras por função;
- aluguel, manutenção e diesel em R$ por equipamento;
- material, mob/desmob por evento e janela de pré-ativação;
- o `custo_total` agregado.

A reconciliação ADR-107 ainda sobrescrevia esse `custo_total` pelo subtotal do planejamento. Nenhum leitor do caminho exato consome esse dinheiro: o custo por atividade é o de N20 e o do pool é o de N19. O único leitor que decidia física por ele, a campanha ADR-059, saiu na N47. Pela norma da W5, ele sai.

**N49.1 — campos removidos.** São descartados na leitura de canônicos antigos, nunca convertidos:

| modelo | campos |
|---|---|
| `EquipeDireta` | `custo_mao_obra_mensal`, `custo_encargos_mensal`, `custo_equipamentos_mensal`, `custo_combustivel_total_mensal`, `custo_material_mensal`, `custo_fixo_mensal`, `custo_locacao_mensal`, `custo_manutencao_mensal`, `custo_total`, `custo_operacional_agregado`, `custo_mob_desmob`, `custo_mobilizacao_mensal`, `custo_desmobilizacao_mensal` |
| `FuncaoEquipeDireta` | `salario_base`, `percentual_encargos`, `horas_extras_pct`, `custo_mensal_unitario` |
| `EquipamentoEquipeDireta` | `custo_mensal`, `custo_combustivel_mensal`, `rental_unit`, `custo_manutencao_hora`, `custo_mobilizacao`, `custo_desmobilizacao`, `custo_locacao_mensal`, `custo_manutencao_mensal`, `custo_locacao_idle_mensal`, `custo_manutencao_idle_mensal` |

**N49.2 — equipe física.** Para cada item da EAP com CPU e cronograma, a Skill 05 grava só:
- **Funções:** `funcao_id`, `descricao` e `num_pessoas`. Quando a função não está no catálogo, ela fica de fora e a Skill emite `VAL-EQUIP-FUNCAO`.
- **Equipamentos:** `equip_id`, `descricao`, `num_unidades`, o consumo em L/h e o tipo de combustível. O consumo vem da mesma cadeia de fontes de antes. Quando o equipamento não está no catálogo, ele fica de fora e a Skill emite `VAL-EQUIP-EQUIP`.
- **`num_pessoas` e `num_unidades`:** o coeficiente da composição arredondado ao inteiro mais próximo (meio para o par), com mínimo 1.
- **Contagens:** `num_equipes_base` é o teto do pico semanal de `num_equipes`, com mínimo 1. Sendo `a` o número de semanas com `num_equipes > 0` e `SPM = 365,25 / 7 / 12`, `permanencia_meses = round(a / SPM, 2)` e `permanencia_efetiva_meses = round(a / SPM, 4)`.
- **Inalterados:** a produtividade horária, o regime e o modo de estimativa.

A Skill ignora os overrides de salário, encargos e custo mensal da composição customizada.

**N49.3 — sem reconciliação com o planejamento.** A reconciliação ADR-107 sai, e `VAL-PLANEJAMENTO-OVERRIDE` não é mais emitido.

**N49.4 — aviso de leadtime (decisão D5).** Todo item da EAP dimensionado sem `leadtime_mob_semanas` recebe `VAL-MOB-LEADTIME-01` (AVISO), sem teto em R$. A mensagem diz que foram assumidas 0 semanas de pré-ativação. Um item com `leadtime_mob_semanas` declarado, mesmo 0, não recebe o aviso.

**N49.5 — custo do tipo de recurso (decisão D6).** `TipoRecurso.custo_unitario_dia` é opcional. Nos tipos `FUNC-*` e `EQUIP-*` derivados pela Skill 05 ele é nulo.

**N49.6 — leitores.**
- O detalhamento direto do benchmark não tem mais o ramo "equipes" nem `direto_total_equipes`.
- As comparações de equipe com a referência (`diffs`, `etapa_diffs`) não comparam `custo_total`.
- A integridade do pipeline não traz `custo_direto_total` da equipe.
- A consolidação da referência não copia o dinheiro da equipe.
- O resumo de discrepâncias não soma os totais mensais.
- O delta de custo dos cenários não toca a composição customizada.

**N49.7 — alcance.** Nenhum número exato muda. O consumo L/h derivado da decomposição em R$ do equipamento fica até a sua própria remoção (plano W5, etapa 7).

Evidência: oráculo `team_money_reference.py`, vetor `economic_team_money_v1.json`, paridade `test_team_money_parity.py`.

## N50 — consumo físico sem derivação por dinheiro e sem P_canonico (#234)

Dois caminhos ainda decidiam física a partir de dinheiro em float.

- **Consumo da Skill 05.** Quando um equipamento não declarava o seu consumo em L/h, a Skill 05 o derivava de `decomposicao_equip.custo_diesel_h / preco_diesel` (`VAL-EQUIP-COMB-04`).
- **Diagnóstico P_canonico da Skill 04 (NEP-029 D2).** A Skill 04 calculava uma produtividade "canônica" `custo_hora_equipe / PU_sbdi`, com salários, encargos, aluguel e diesel em R$. Emitia `VAL-PROD-CANONICO` e `VAL-PROD-INCONSISTENCIA` e gravava `valor_horario_canonico` no registro de produção em memória.

Nenhum leitor do cronograma usava esse valor. Ele só servia de sugestão de ajuste do catálogo, o que N27 proíbe. Pela norma da W5, os dois caminhos saem (decisão D2).

**N50.1 — cadeia do consumo.** O consumo em L/h de um equipamento da equipe direta é o primeiro destes, nesta ordem:

1. **Override do projeto** (`composicao_customizada`), com qualquer valor, inclusive 0: `VAL-EQUIP-COMB-01`.
2. **Override positivo da CPU:** `VAL-EQUIP-COMB-01`.
3. **`consumo_litros_hora` positivo do insumo no catálogo:** `VAL-EQUIP-COMB-02`.
4. **Nenhum dos anteriores:** o consumo fica **não avaliado**. `consumo_litros_hora` é gravado nulo, e a Skill emite `VAL-EQUIP-COMB-03` (AVISO). A mensagem diz que o L/h não é derivado de dinheiro.

Um consumo 0 vindo do override do projeto é gravado nulo, como equipamento sem combustível, com `VAL-EQUIP-COMB-01`. A Skill 05 não lê `decomposicao_equip`, nem o input `preco_diesel`, nem o preço de insumo de diesel. `VAL-EQUIP-COMB-04` não é mais emitido.

**N50.2 — sem P_canonico.**
- A Skill 04 não calcula custo horário de equipe, não emite `VAL-PROD-CANONICO` nem `VAL-PROD-INCONSISTENCIA` e não lê `taxa_encargos_mo`.
- Os registros de produção seguem como o catálogo os declara, sem `valor_horario_canonico`.
- O cronograma, que já usava `valor_horario`, não muda.

**N50.3 — alcance.**
- O diesel físico em litros (`L/h × unidades × horas × eficiência`) é inalterado para equipamentos com consumo declarado. Um equipamento cujo consumo vinha da decomposição em R$ passa a ter consumo não avaliado e nenhum litro.
- Nenhum número exato muda.
- A decomposição do preço de catálogo (`DecomposicaoEquipamento`), usada pela calculadora de PU e pela precificação, é dado de catálogo e não decide física. Fica fora desta cláusula.

Evidência: oráculo `fuel_consumption_reference.py`, vetor `economic_fuel_consumption_v1.json`, paridade `test_fuel_consumption_parity.py`.

## N51 — referências de benchmark sem dinheiro em float (#234)

Os `benchmarks/data/*/referencia.json` guardavam, além da física, dinheiro copiado das planilhas de orçamento:
- taxas de BDI;
- salários e custos dos indiretos;
- preço unitário e subtotais do planejamento;
- o snapshot venda/custo/margem do GOLDEN, com as suas derivações.

O loader de benchmark convertia parte disso em inputs da Skill 06, que já os ignorava: `tabela_bdi`, `bdi_lucro_impostos` e `categorias_config`. O resto alimentava comparações em float. Pela decisão D3, as referências ficam físicas. Pela decisão D7, ficam os quatro totais do orçamento externo.

**N51.1 — dados.** Em cada `referencia.json`:

| caminho | destino |
|---|---|
| `spec.bdi` | removido |
| `spec.indiretos[]`: `custo_fixo_mensal_total`, `custo_fixo_total`, `equipamentos_mensal_total`, `verbas_mensal_total` | removidos |
| `spec.indiretos[].mao_obra[]`: `salario_base`, `custo_unitario` | removidos (ficam `codigo`, `funcao`, `quantidade` e `tipo_contratacao`) |
| `spec.indiretos[].detalhamento`: `equipamentos.custo_km`, `equipamentos.subtotal`, `pessoal.custo_por_pessoa`, `pessoal.subtotal`, `verbas.subtotal`, `verbas.itens[].preco_unitario`, `verbas.itens[].subtotal` | removidos (ficam distâncias, quantidades, rota, descrições e unidades) |
| `resultado` | fica só `benchmark_confronto_referencia` e `makespan_weeks` |
| `planejamento[]`: `preco_unitario`, `subtotal` | removidos (ficam `item_id`, `cpu_id` e `quantitativo`) |
| `indiretos[].custo_total` | removido |
| `$golden_audit`: `clarificacao_precos`, `derivacao_numerica`, `invariantes` | removidos |

`resultado.benchmark_confronto_referencia` (`custo_direto`, `custo_indireto`, `custo_total` e `preco_venda`) fica como está (D7). São fatos do orçamento do cliente, lidos como decimal exato pelo gate do benchmark (#221).

**N51.2 — loader.**
- O loader não injeta mais nada da referência na Skill 06: nem `tabela_bdi`, nem `bdi_lucro_impostos`, nem `categorias_config`. O `ProjectSpec` não tem `inputs_indiretos`.
- O loader não injeta mais `benchmark_mode` nem `planejamento_ref` na Skill 05.
- O esquema v2 não mapeia `spec.planejamento`, `spec.bdi` nem o dinheiro de `spec.indiretos`.

**N51.3 — projeção de referência.**
- A projeção usada no confronto do benchmark vem só dos quatro totais (`INF-BENCH-102`). Sem eles não há projeção.
- A soma dos subtotais do planejamento (`INF-BENCH-101`) e o snapshot `resultado.canonical` (`INF-BENCH-103`) saíram.
- A inferência de `bdi_indireto_efetivo` saiu.

**N51.4 — ausente nunca é zero.** As análises de benchmark não comparam contra um valor de referência ausente:
- o confronto de etapas pula o item ou o campo sem valor;
- a pergunta Q3 da auditoria (orçamento por item) é `NAO_AVALIADO`;
- a integridade do pipeline não particiona os itens da referência por subtotal.

**N51.5 — alcance.**
- Nenhum número exato muda.
- O gate do benchmark lê os mesmos quatro totais.
- As planilhas brutas e as extrações em `artifacts/` são documentos de origem e não mudam.

Evidência: oráculo `reference_money_reference.py`, vetor `economic_reference_money_v1.json`, paridade `test_reference_money_parity.py`.

## N52 — tipos e pools de recurso sem dinheiro em float (#234)

Dois campos do pool de recursos ainda carregavam dinheiro em float, sem nenhum leitor:
- `TipoRecurso.custo_unitario_dia`, opcional desde N49.5 (D6);
- `RecursoPool.custo_aquisicao_total`.

A Skill 03 resolvia esse custo diário pelo preço do insumo no catálogo, convertido por `×8` (unidade h) ou `÷30` (unidade mês). A derivação de inputs do MCP calculava o mesmo valor por `horas_mes / dias_mes`. Pela norma da W5, os dois campos saem.

**N52.1 — campos removidos.** `TipoRecurso.custo_unitario_dia` e `RecursoPool.custo_aquisicao_total` saem do modelo. São descartados na leitura de canônicos antigos, nunca convertidos. A quarentena de pool legado (`LEGACY_UNVERIFIED`) continua olhando o valor cru `custo_aquisicao_total` de um registro antigo: ela só se aplica quando o valor é 0 ou ausente.

**N52.2 — Skill 03.**
- A Skill 03 declara tipos com `id`, `nome`, `categoria`, `especificacoes` e `proveniencia`, e pools com as quantidades.
- Ela não resolve mais preço de insumo nem lê `insumos_override`, `jurisdicao_id` ou a data-base para isso.
- Um `custo_unitario_dia` ou `custo_aquisicao_total` vindo da entrada é ignorado.

**N52.3 — MCP.** A derivação de `tipos_recurso` e `pool_inicial` a partir das CPUs da EAP grava, para cada tipo, só `id`, `nome` (a descrição do insumo, ou o id) e `categoria`. Para cada pool, grava o tipo e a quantidade máxima.

**N52.4 — alcance.** Nenhum número exato muda. O custo do pool é o da testemunha P16 (N19).

Evidência: oráculo `resource_type_money_reference.py`, vetor `economic_resource_type_money_v1.json`, paridade `test_resource_type_money_parity.py`.

## N53 — planejamento físico, sem preço de catálogo em float (#234)

O estágio de precificação da Skill 06 gravava no `planejamento` o preço unitário de catálogo em ponto flutuante (N13.1) e o subtotal sem BDI. Esse preço era obtido bottom-up pela composição da equipe, com fallback para `composicao_itens × preço do insumo`, e usava diesel, encargos e decomposição de equipamento em float.

Dois problemas:
- O dinheiro decidia a presença do item: um item cujo preço não resolvia ficava fora do planejamento.
- β_i dividia o preço.

O custo de catálogo por item já existe exato no envelope do P21 (N22). Pela norma da W5 (D8), o preço em float sai. Esta cláusula substitui N13.1 e N13.2 na produção; o oráculo e o vetor de N13 ficam como histórico.

**N53.1 — registro físico.** `Planejamento` tem só:

| Campo | Valor |
|---|---|
| `item_id`, `cpu_id`, `quantitativo` | os do item da EAP |
| `produtividade_catalogo` (ρ_i) | N53.2 |
| `beta_praticabilidade` (β_i) | N53.2 |

Um canônico persistido com `preco_unitario`, `subtotal`, `precificacao_via_fallback_composicao`, `bdi` ou `preco_unitario_com_bdi` é lido **sem eles**: descartados, nunca convertidos.

**N53.2 — presença, ρ_i e β_i.** Para cada item da EAP, em ordem:

1. **CPU.** A CPU é a do catálogo. Se ela não existe e o código começa com `CPU-`, usa-se a CPU sintética com produção `CPU-TERRA-ATI-003-PROD-001` (`VAL-CPU-SINTETICO`, AVISO). Senão, o item fica fora e a skill emite `VAL-EAP-01` (ERRO) ao final, com os códigos.
2. **Produção.** Sem `producao_id_ref`, o item fica fora com `VAL-PLAN-PROD-REF-01` (ERRO). Com referência inexistente, fica fora com `VAL-PLAN-PROD-REF-02` (ERRO).
3. **ρ_i.** É a `producao_horaria` da produção (o legado `valor_horario` quando ela falta), se positiva. Senão, ρ_i = 0 com `VAL-PLAN-PROD-HORARIO` (AVISO).
4. **β_i (ADR-172).** Com ρ_i > 0, β_i é a média de `eta_p` ponderada por `num_equipes` sobre as semanas da atividade do item com `num_equipes > 0`. Vale 1 sem cronograma do item, sem semanas ativas ou quando a média não é positiva. Com ρ_i = 0, β_i = 1.

O item entra no planejamento sempre que os passos 1 e 2 passam. Nenhum preço decide a presença.

**N53.3 — override de preço.** Um `planejamento_item_overrides[item]` com `preco_unitario` ou `preco_unitario_com_bdi` (qualquer valor) nunca é aplicado. Ele gera `VAL-PLAN-OVR-IGNORADO` (AVISO), emitido antes dos passos de N53.2, mesmo que o item falhe por outro motivo.

**N53.4 — o que sai.** Saem da Skill 06:
- **Resolução de preço:** preço de insumo (repositório, jurisdição, overrides de insumo, data-base), diesel (incluindo a resolução regional da ADR-129), encargos, `precos_unitarios_sbdi` e a decomposição de equipamento.
- **Validações:** `VAL-PLAN-BOTTOM-UP`, `-SBDI`, `-SBDI-MISSING`, `-SBDI-LEGADO`, `-INSUMO`, `-CAT`, `-UNIT`, `-MO-EQ-SEM-*`, `-COMPOSICAO-FALLBACK`, `-ENCARGOS-DUPLA`, `-OVR-ITEM`, `-OVR-COM-BDI-RECUSADO`, `-BENCHMARK` e `VAL-EQUIP-DECOMP`.
- **Inputs:** `benchmark_mode` e `modo_benchmark`. O runner de benchmark não os injeta mais na Skill 06.

**N53.5 — leitores.** Nenhum leitor mostra preço de catálogo do planejamento:
- **Relatório da Skill 09:** a linha `PLANEJAMENTO` tem só `item_id`, `cpu_id`, `descricao`, `unidade` e `quantitativo`. O markdown e o PDF mostram quantitativos. A tabela de distribuição por categoria do PDF e o gráfico de composição de fallback saem.
- **Excel:** as abas `PLANEJAMENTO` e `MEMORIAL.CATALOGO` mostram ρ_i e β_i. Saem as abas `DIRETOS.RES` e `MEMORIAL.MATERIAIS` e o nome `TOTAL_SEM_BDI`.
- **Benchmark:** a etapa 04 do diff é `NAO_AVALIADO`. O validador de pipeline conta itens e perde o checkpoint 04 → 06; fica o das camadas exatas.
- **Extração de referências de catálogo:** repassa só os campos de N53.1, mesmo de um canônico antigo.

**N53.6 — alcance.** Nenhum número exato muda. A consolidação continua exigindo `planejamento` não vazio.

Evidência: oráculo `planning_record_reference.py`, vetor `economic_planning_record_v1.json`, paridade `test_planning_record_parity.py` e E2E ouro.

## N54 — aceite da W5: sem inputs mortos de dinheiro (#234)

Decisão do owner D11.

**N54.1 — contrato da Skill 05.** O contrato não declara input opcional de dinheiro. `preco_diesel`, `percentual_encargos` e `percentual_encargos_mensalista` não são lidos desde N49/N50 e saem da lista de inputs opcionais.

**N54.2 — defaults do runtime.** O runtime não injeta na Skill 05 nenhum default de encargos da jurisdição: nenhuma chave `percentual_encargos*` é acrescentada aos inputs normalizados. Inputs passados explicitamente não são tocados.

**N54.3 — fixtures golden.** As especificações do golden RFP não declaram `custo_unitario_dia`, ignorado desde N52.

**N54.4 — alcance.** Mudam as impressões digitais de entrada: a dos dois cenários golden e a dos inputs normalizados da Skill 05. Nenhum valor físico ou exato muda, e os certificados golden seguem GO.

Evidência: oráculo `dead_money_inputs_reference.py`, vetor `economic_dead_money_inputs_v1.json` e paridade `test_dead_money_inputs_parity.py`.

## N55 — LNS sem custo de mobilização em R$ (#314)

O oráculo de perpetuação da ADR-075 §4.2 (`MatchingOracle`) ponderava mobilização e desmobilização por custos em R$ float, e o LNS somava esse `C_mob` ao makespan. Em produção, os dois chamadores sempre passavam custos vazios. Com isso, nenhum recurso entrava no matching, `C_mob` era 0, nenhum par concorrente era reportado e λ nunca passava de λ₀. A segunda iteração lagrangiana repetia o cronograma da primeira e saía por ciclo.

Pela decisão do owner, o dinheiro sai e o comportamento fica idêntico.

**N55.1 — escalonamento.** Dados as atividades (com duração `d_i`, demanda por recurso e perfil de rampa opcional), as precedências com limiar `θ` (padrão 1), as capacidades e os pesos `λ₀[(i, j, r)]`, o LNS faz **uma** passada SSGS:

1. **Ordem topológica.** Algoritmo de Kahn: as raízes entram na ordem de declaração das atividades, e os sucessores na ordem de declaração das precedências.
2. **Prioridade.** A ordem é a topológica, reordenada de forma estável pela penalidade `π_j = Σ λ₀[(·, j, ·)]`, a soma dos pesos em que a atividade é a seguidora (padrão 0).
3. **Início mais cedo.** `ES_i = max_{p→i}(ES_p + ⌈θ_{p,i}·d_p⌉)`, ou 0 sem predecessores.
4. **Prazo.** `D = ⌊m·Σ_i d_i⌋ + 1`, com `m` = 3 por padrão.
5. **Alocação.** Na ordem de prioridade, cada atividade começa no menor `t ≥ max(ES_i, max_{p→i, p já alocado}(t_p + ⌈θ_{p,i}·d_p⌉))` tal que `t + d_i ≤ D` e, em cada semana `t+k`, o uso já alocado somado à demanda caiba na capacidade de cada recurso exigido (capacidade ausente = 0). A demanda na semana `k` é `round(q·rampa[k])` quando a rampa cobre `k`; senão, é `q`.
6. **Resultado.** O makespan é o maior fim. Sem atividades, ou se alguma não cabe no prazo, o resultado é inviável e vazio.

**N55.2 — sem dinheiro.** O LNS não tem oráculo de matching, custo de mobilização nem atualização de λ por subgradiente. O registro de iterações é uma entrada `{k: 0, C_total: makespan, C_op: makespan}`. `MatchingOracle`, `ActivityPlan` e `PerpetuationSolution` saem.

**N55.3 — alcance.** O cronograma, o makespan e a viabilidade são os mesmos de antes, para qualquer entrada, porque o comportamento anterior era esta passada. O caminho CP-SAT não muda, e nenhum número exato muda.

Evidência: oráculo `lns_schedule_reference.py`, vetor `economic_lns_schedule_v1.json` e paridade `test_lns_schedule_parity.py`, incluindo instâncias aleatórias com semente comparadas ao oráculo.

## N56 — Autoria de catálogo sem PU em float; integridade física (#315)

As ferramentas de autoria de catálogo calculavam um PU em ponto flutuante: custo horário de mão de obra × encargos α, equipamento, diesel × preço por litro e material, dividido pela produção horária. Desde a N53, nenhuma decisão do pipeline as lia. Pela decisão do owner, o float sai e as checagens físicas ficam. O catálogo continua imutável: nenhum dado de `config/catalogos` muda.

**N56.1 — integridade física da composição.** Dadas as produções e os insumos do catálogo, seja `I` o conjunto dos `codigo` não vazios dos insumos. Para cada produção cuja equipe padrão (`composicao_padrao_equipe`, senão `equipe`) tem funções ou equipamentos:

1. **Composição.** Ela conta em `com_composicao`. O identificador da produção é `id`, senão `codigo`, senão `"?"`.
2. **Referências faltantes.** São listadas na ordem funções → equipamentos → materiais:
   - o `funcao_id` de cada função fora de `I`, e o `equip_id` de cada equipamento fora de `I`; um id ausente vale `""` e conta como faltante;
   - o id de cada material (`insumo_id`, senão `material_id`, senão `codigo`) fora de `I`; um material sem id é ignorado.
   Se a lista não é vazia, entra `{producao_id, faltantes}`.
3. **Produção horária.** Se `producao_horaria` não é positiva, a produção entra em `sem_producao_horaria`.

O resultado é `ok = (nenhuma referência faltante e nenhuma produção sem produção horária)`, junto com `total_producoes`, `com_composicao`, `sem_producao_horaria` e `referencias_faltantes`. Nenhum preço, encargo ou diesel é lido. A checagem é idêntica à parte física do `calcular_catalogo` removido (paridade em 3000 catálogos aleatórios e nos 4 catálogos reais, verificada antes da remoção).

**N56.2 — o que sai.**
- O calculador de PU (`pu_calculator`: `calcular_pu`, `calcular_catalogo`, `derivar_precos_unitarios_sbdi`, `ParametrosCalculo`, `resolver_preco_diesel_uf`).
- A simulação CLT/PJ (`SimuladorEngenharia`) e o comando `catalog simulate`.
- O diesel regional (`geo_diesel_resolver`) e o cliente de preço de combustível (`FuelPriceClient`).
- O modelo `DecomposicaoEquipamento` com o campo `AtributosInsumo.decomposicao_equip`, e com eles o pacote `domain.models.financial`. Isso substitui a N45.1, que o mantinha. O dado do catálogo fica e é ignorado.
- A ferramenta MCP `calcular_pu_producao`.
- Os parâmetros `alpha_clt`, `alpha_pj` e `preco_diesel` do `auditar_catalogo`, cujo modo `integridade` passa a usar a N56.1 e não emite mais `PU_DIVERGENTE`.
- No exportador Excel do catálogo, as colunas de custo simulado das CPUs e as colunas R$/h da decomposição dos equipamentos.
- Nos scripts de usinagem (ADR-139), a re-conclusão e a regravação do preço dos usinados. Eles só validam o grafo e as referências.

**N56.3 — alcance.** O pipeline, os certificados e todo número exato ficam inalterados. O `merge --verify-pu` do CLI e o modo `integridade` do MCP passam a relatar a N56.1.

Evidência: oráculo `composition_integrity_reference.py`, vetor `economic_composition_integrity_v1.json`, paridade `test_composition_integrity_parity.py` (vetor, 200 catálogos aleatórios contra o oráculo e superfícies sem dinheiro) e teste golden sobre o catálogo do cenário golden.

## N57 — consumíveis pelo escopo exato Q (#288)

O preview P18C convertia o `qtd_executada` semanal do Skill04, um float, em racional (`Fraction(str(q))`), e consumia `Σ_w q_w·coef`. Essa soma só fechava o escopo `Q` dentro de uma tolerância, e o resíduo dependia de como `Q` se dividia entre as semanas. Por isso, uma alavanca que não muda a física (deslocar o início sem mudar o cronograma) movia o custo de consumíveis em ~10⁻⁹ R$. Pela decisão do owner (opção 2), o custo vai pelo escopo exato e o rateio semanal serve só para o tempo.

**N57.1 — entrega semanal.** Para cada atividade do cronograma, sejam `Q` o quantitativo exato do item EAP (a decimal exata do valor declarado) e `q_w = Fraction(str(qtd_executada_w))` a quantidade de cada semana da distribuição, com `S = Σ_w q_w`.
1. **Validação.** O Skill04 continua validado: se `|S − Q| > min(10⁻⁶, 10⁻⁹·Q)`, falha fechada, como antes.
2. **Entrega.** A semana `w` entrega `Q·q_w/S` (racional exato). Semanas com `q_w = 0` não entregam. Por construção, `Σ_w Q·q_w/S = Q`, sem tolerância.
3. **Consumo e custo.** Cada bem `PER_DELIVERED_UNIT` com coeficiente `c` e preço `p` consome `c·Q·q_w/S` na semana `w`. O custo total da atividade é exatamente `Q·c·p`, independente do rateio.
4. **Fora do escopo.** Os bens `PER_OPERATING_HOUR` e as suas observações de horas não mudam.

**N57.2 — efeitos.** Uma alavanca que não muda `Q` nem o conjunto de semanas produtivas dá delta de consumíveis exatamente 0. Nos RFPs golden (N31), os resíduos `−31786153129/5·10¹⁸` (single, início −28 dias) e `2911613/15625·10¹²` (sharing, 7 dias/semana) passam a 0, e todos os deltas do ranking ficam racionais decimais curtos. No single, "+1 h/dia" e "7 dias/semana" empatam exatamente em −433126,32. A N31.3 desempata pela ordem da N31.1 e mantém "+1 h/dia" como recomendada; antes o resíduo decidia. Os fingerprints P18/P20 mudam, e os certificados golden são reemitidos e continuam GO.

Evidência: oráculo `exact_scope_consumption_reference.py`, vetor `economic_exact_scope_consumption_v1.json`, paridade `test_exact_scope_consumption_parity.py` (vetor e divisões semanais aleatórias de float contra o oráculo, pelo P18C de produção) e E2E golden com o ranking re-fixado e o delta 0.
