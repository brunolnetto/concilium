"""Camada 4 — Modelo canônico do orçamento (parte extraída de canonical.py)."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ._base import ValidacaoItem


class Planejamento(BaseModel):
    """Registro físico do item planejado (P23 N53, #234).

    O preço unitário de catálogo e o subtotal sem BDI em float saíram, com
    `precificacao_via_fallback_composicao`: o custo de catálogo por item é só o
    envelope exato do P21 (N22). Canônicos persistidos com esses campos (ou com os
    antigos ``bdi``/``preco_unitario_com_bdi``) são lidos sem eles.
    """

    model_config = ConfigDict(extra="ignore")

    item_id: str = ""
    cpu_id: str = ""
    quantitativo: float = 0.0
    # ADR-162 D1 / P23 N53.2: ρ_i — `producao_horaria` da produção referenciada pela CPU;
    # 0.0 quando não positiva, nunca um valor inventado.
    produtividade_catalogo: float = 0.0
    # ADR-172: β_i — média de η_p (praticabilidade: clima×calendário×jornada) ponderada por
    # num_equipes sobre o cronograma já construído deste item; 1.0 (sem correção) sem
    # cronograma, sem semanas ativas ou com ρ_i = 0.
    beta_praticabilidade: float = 1.0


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

