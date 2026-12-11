"""Camada 4 — Modelo canônico do orçamento (parte extraída de canonical.py)."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ._base import ValidacaoItem


class PrecoUnitarioCategoria(BaseModel):
    model_config = ConfigDict(extra="ignore")

    material: float = 0.0
    diesel: float = 0.0
    mao_obra: float = 0.0
    equipamentos: float = 0.0
    total: float = 0.0


class SubtotalCategorias(BaseModel):
    model_config = ConfigDict(extra="ignore")

    material: float = 0.0
    diesel: float = 0.0
    mao_obra: float = 0.0
    equipamentos: float = 0.0
    total: float = 0.0


class SubtotalCatalogo(BaseModel):
    """Subtotal de catálogo do item: só sem BDI (#223 fatia C).

    Preços de catálogo são representados puros. O BDI é flexível e só entra no preço
    exato do P21 (camadas de markup declaradas); não há subtotal "com BDI" de catálogo.
    Canônicos persistidos com ``com_bdi`` são lidos sem ele.
    """

    model_config = ConfigDict(extra="ignore")

    sem_bdi: SubtotalCategorias = Field(default_factory=SubtotalCategorias)


class Planejamento(BaseModel):
    model_config = ConfigDict(extra="ignore")

    item_id: str = ""
    cpu_id: str = ""
    quantitativo: float = 0.0
    preco_unitario: PrecoUnitarioCategoria = Field(default_factory=PrecoUnitarioCategoria)
    # #223 fatia C: preço de catálogo só sem BDI — ``bdi`` e ``preco_unitario_com_bdi``
    # saíram (persistidos, são descartados na leitura).
    subtotal: SubtotalCatalogo | None = None
    # Issue #132: preço veio da Fonte 2 (composicao_itens × preco_insumo), sem relação
    # com produtividade — não há base bottom-up (NEP-032) para este item.
    precificacao_via_fallback_composicao: bool = False
    # ADR-162 D1: ρ_i — Producao.valor_horario resolvida na Fonte 1 (bottom-up, NEP-032).
    # 0.0 quando não resolvível (Fonte 2/fallback de composição, ou override manual de PU)
    # — γ_i^v/causa_dominante ficam INDETERMINADO nesses casos, nunca um valor inventado.
    produtividade_catalogo: float = 0.0
    # ADR-172: β_i — média de η_p (praticabilidade: clima×calendário×jornada) ponderada por
    # num_equipes sobre o cronograma já construído deste item. Aplicado como produtividade
    # efetiva (ρ_i·β_i) na precificação — nunca sobrescreve produtividade_catalogo (ρ_i puro,
    # referência estrutural do catálogo). 1.0 (sem correção) quando o item não tem cronograma
    # associado ou não há semanas ativas — nunca um valor inventado.
    beta_praticabilidade: float = 1.0


class Mobilizacao(BaseModel):
    model_config = ConfigDict(extra="ignore")

    descricao: str
    num_unidades: int
    origem: str
    destino: str
    distancia_km: float
    custo_km: float
    custo_total: float


class Indireto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    categoria: Literal["ADM", "TOP", "LAB", "QSMS", "MOB"]
    descricao: str
    funcoes: list[dict] = Field(default_factory=list)
    equipamentos: list[dict] = Field(default_factory=list)
    verbas_mensais: list[dict] = Field(default_factory=list)
    verbas_fixas: list[dict] = Field(default_factory=list)
    mobilizacoes: list[Mobilizacao] = Field(default_factory=list)
    baixadas: list[dict] = Field(default_factory=list)
    permanencia_meses: float | None = None
    custo_total: float = 0.0
    # ADR-090: sub-custos por categoria_insumo — calculados por skill-07.
    # Permite BDI diferenciado por natureza (MO ≈ 30%, EQ ≈ 30%, material/comb = 4%, verba ≈ 25%).
    # Invariante: custo_total ≈ custo_mao_obra + custo_equipamentos + custo_combustivel
    #                          + custo_verba + custo_mobilizacao
    custo_mao_obra: float = 0.0  # funcoes base (sem encargos) — BDI_mao_obra
    # NEP-037 D4: encargos sociais separados do salário base, mesmo para indiretos.
    custo_encargos: float = 0.0  # encargos sobre MO indireta — BDI_mao_obra (mesmo rate)
    custo_equipamentos: float = 0.0  # equipamentos (aluguel+manut, sem comb) — BDI_servicos
    custo_combustivel: float = 0.0  # combustivel de equipamentos indiretos — BDI_material
    custo_verba: float = 0.0  # verbas_mensais + verbas_fixas — BDI_indireto
    custo_mobilizacao: float = 0.0  # mobilizacoes (overhead admin) — BDI_indireto


class MetricasRealizadasP11(BaseModel):
    """Exact, explicit P20×Skill04 diagnostic, NEVER a sale/cost authority.

    Monetary and unitless ratios are canonical fraction strings. They are
    independently replayable and cannot silently round to legacy floats.
    """
    model_config = ConfigDict(extra="forbid")

    authority: Literal["P11_B_READ_ONLY_PREVIEW_NOT_PROJECT_GO"]
    contractual_k: str
    physically_purchased_v: str
    indirect: str
    price_once_bdi: str
    effective_bdi: str | None
    activity_efficiencies: dict[str, str | None]
    zeta: str | None
    pi: str | None
    source: Literal["SKILL04_P20_EXCLUSIVE_POSTINGS"] = "SKILL04_P20_EXCLUSIVE_POSTINGS"


FinanceiroExatoStatus = Literal["AVALIADO", "NAO_AVALIADO"]


class Resultado(BaseModel):
    """Resultado financeiro do projeto: só a evidência exata do P21 (#223).

    Não há venda, custo, margem nem semáforo em ponto flutuante: preço, custos,
    camadas de markup e gates vêm do ledger exato (``pricing_diagnostics``,
    ``pricing_gates``, ``markup_layers``, ``p20_financial_reconciliation``), lidos
    por ``exact_financial_view``. ``financeiro_exato`` diz explicitamente se o P21
    avaliou o preço; quando não, ``motivo_nao_avaliado`` traz a razão registrada.

    Canônicos persistidos antes de #223 ainda carregam ``venda``, ``custo``,
    ``resultado_financeiro``, ``margem_pct``, ``status_margem`` etc.: essas chaves
    são descartadas na leitura (``extra="ignore"``) e nunca chegam a um consumidor.
    """

    model_config = ConfigDict(extra="ignore")

    financeiro_exato: FinanceiroExatoStatus = "NAO_AVALIADO"
    motivo_nao_avaliado: str | None = None
    validacoes: list[ValidacaoItem] = Field(default_factory=list)
    metricas_realizadas_p11: MetricasRealizadasP11 | None = None
    # P21-C: same pricing evidence is serialized by REST/MCP/UI and RFI/RFP paths.
    pricing_diagnostics: dict[str, str | None] = Field(default_factory=dict)
    pricing_gates: dict[str, str | None] = Field(default_factory=dict)
    # N9 (#206): exact decomposition of the P21 price into its markup layers
    # (cost, overhead, profit, taxes) per category and in total, with the
    # declared layer rates and the per-category BDI floors. None when the
    # price was not built from declared layers.
    markup_layers: dict[str, Any] | None = None
    pricing_authority: str = "P21_C_PRICING_GATES_NOT_EVALUATED"
    # P23-B: exact P20 source journal used to produce the pricing result.
    p20_financial_reconciliation: dict[str, object] | None = None
    # P23 N22 (#255): exact per-item catalog envelope C^cat_i whose total is the
    # catalog benchmark; persisted only with the P21 pricing diagnostics.
    catalog_envelope: dict[str, Any] | None = None


# ── Fase 2: Resource Binding ──────────────────────────────────────────────

