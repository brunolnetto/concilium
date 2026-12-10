"""ADR-026 — Payloads dos relatórios analíticos de Saída (skills 15, 16, 17).

RelatorioCriticidade  (Skill 15): ranking Pareto de atividades + decisões do 11.
RelatorioSensibilidade (Skill 16): levers de margem do 08-replanejamento-e-cenarios.
RelatorioIntervencao   (Skill 17): eixos combinados de intervenção do 08-replanejamento-e-cenarios.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from concilium.domain.models.canonical import VetorExposuraCpu


# ── Skill 15 — Relatório de Criticidade ──────────────────────────────────


class ItemCriticidadeRelatorio(BaseModel):
    """Linha do ranking de criticidade por atividade (ADR-026 §D4)."""

    model_config = ConfigDict(extra="ignore")

    atividade_id: str
    descricao: str
    classificacao: Literal["A+", "A", "B", "C"]
    pareto_frontier: bool
    custo_share: float = Field(ge=0, le=1)
    duracao_share: float = Field(ge=0, le=1)
    # #228 (P23 N21): sensibilidade removida; participação de custo exata ao lado da exibição.
    sensibilidade: float | None = Field(default=None, ge=0)
    custo_share_exato: str | None = None
    recurso_status: Literal["CONSTRANGIDO", "LIVRE"]
    decisoes_vinculadas: list[str] = Field(default_factory=list)  # IDs de DecisionLogEntry


class RelatorioCriticidade(BaseModel):
    """Relatório analítico de criticidade — artefato RELATORIO_CRITICIDADE (ADR-026 §D4)."""

    model_config = ConfigDict(extra="ignore")

    projeto_id: str
    versao: str
    gerado_em: datetime
    itens: list[ItemCriticidadeRelatorio] = Field(default_factory=list)

    # Estatísticas agregadas
    total_atividades: int = 0
    total_A_mais: int = 0
    total_A: int = 0
    total_B: int = 0
    total_C: int = 0
    custo_A_mais_pct: float = Field(default=0.0, ge=0, le=1)  # soma custo_share dos A+
    custo_A_mais_exato: str | None = None  # #228: soma exata das participações dos A+
    status: Literal["AVALIADO", "NOT_EVALUATED"] = "AVALIADO"
    motivos: list[dict] = Field(default_factory=list)

    notas_engenheiro: str | None = None  # nota manual do engenheiro (opcional)

    def calcular_estatisticas(self) -> RelatorioCriticidade:
        """Recalcula contadores a partir dos itens. Retorna nova instância."""
        from collections import Counter
        from fractions import Fraction

        c = Counter(item.classificacao for item in self.itens)
        custo_Aplus = sum(i.custo_share for i in self.itens if i.classificacao == "A+")
        exatos = [i.custo_share_exato for i in self.itens if i.classificacao == "A+"]
        exato = str(sum((Fraction(x) for x in exatos if x), Fraction(0))) if all(exatos) else None
        return self.model_copy(
            update={
                "custo_A_mais_exato": exato,
                "total_atividades": len(self.itens),
                "total_A_mais": c["A+"],
                "total_A": c["A"],
                "total_B": c["B"],
                "total_C": c["C"],
                "custo_A_mais_pct": round(custo_Aplus, 4),
            }
        )


# ── Skill 16 — Relatório de Sensibilidade ────────────────────────────────


class ItemSensibilidade(BaseModel):
    """Lever de replanejamento individual (ADR-026 §D4).

    #223: sem ``delta_margem``/``ratio_beneficio`` — o efeito exato de um lever é
    NOT_EVALUATED até a reconstrução da Skill08 (#229).
    """

    model_config = ConfigDict(extra="ignore")

    lever_tipo: Literal["EXPAND_POOL", "REDUCE_DURATION", "ADD_TEAMS", "REVIEW_BDI"]
    lever_checkpoint: str  # skill que implementa o lever
    confianca: Literal["ALTA", "MEDIA", "BAIXA"] = "MEDIA"
    atividades_afetadas: list[str] = Field(default_factory=list)


class ItemExposureCpu(BaseModel):
    """Exposição a risco de overrun por CPU — seção do RelatorioSensibilidade (ADR-027)."""

    model_config = ConfigDict(extra="ignore")

    cpu_id: str
    descricao_cpu: str
    vetor: VetorExposuraCpu  # ponto no simplex — não-colapsado
    fator_praticabilidade: float = Field(ge=0.0, le=1.0)
    atividades_afetadas: list[str] = Field(default_factory=list)
    participacao_custo: float = Field(default=0.0, ge=0, le=1)  # soma cost_share das atividades
    recomendacao: str = ""  # ex: "CPU com alta exposição a combustível — considerar alternativa"


FinanceiroExatoRelatorio = Literal["AVALIADO", "NAO_AVALIADO"]
EfeitoLevers = Literal["NOT_EVALUATED"]
MOTIVO_LEVERS_NAO_AVALIADOS = (
    "Efeito exato das alavancas de replanejamento não avaliado até a reconstrução da Skill08 (#229)."
)


class RelatorioSensibilidade(BaseModel):
    """Relatório de sensibilidade — artefato RELATORIO_SENSIBILIDADE (ADR-026 §D4).

    #223: sem semáforo nem margem. Carrega o estado do financeiro exato e dos gates
    P21; o efeito das alavancas é ``NOT_EVALUATED`` até #229.
    """

    model_config = ConfigDict(extra="ignore")

    projeto_id: str
    versao: str
    gerado_em: datetime
    financeiro_exato: FinanceiroExatoRelatorio = "NAO_AVALIADO"
    gates_p21: str = "NAO_AVALIADO"  # PASS | FAIL | UNKNOWN | NAO_AVALIADO
    efeito_levers: EfeitoLevers = "NOT_EVALUATED"
    motivo_levers: str = MOTIVO_LEVERS_NAO_AVALIADOS
    passos_repair: list[ItemSensibilidade] = Field(default_factory=list)
    oportunidades: list[ItemSensibilidade] = Field(default_factory=list)
    exposicao_por_cpu: list[ItemExposureCpu] = Field(default_factory=list)  # ADR-027


# ── Skill 17 — Relatório de Intervenção ──────────────────────────────────


class EixoIntervencao(BaseModel):
    """Eixo combinado de intervenção (ADR-026 §D4)."""

    model_config = ConfigDict(extra="ignore")

    nome: str  # ex: "Custo vs Prazo"
    prazo_delta_dias: int | None = None
    confianca: Literal["ALTA", "MEDIA", "BAIXA"] = "MEDIA"
    risco: Literal["BAIXO", "MEDIO", "ALTO"] = "MEDIO"
    levers_combinados: list[str] = Field(default_factory=list)  # tipos de lever aplicados


class RelatorioIntervencao(BaseModel):
    """Relatório de espaço de intervenção — artefato RELATORIO_INTERVENCAO (ADR-026 §D4).

    #223: sem ``status_entrada`` (semáforo) nem ``margem_estimada`` nos eixos.
    """

    model_config = ConfigDict(extra="ignore")

    projeto_id: str
    versao: str
    gerado_em: datetime
    financeiro_exato: FinanceiroExatoRelatorio = "NAO_AVALIADO"
    gates_p21: str = "NAO_AVALIADO"  # PASS | FAIL | UNKNOWN | NAO_AVALIADO
    efeito_levers: EfeitoLevers = "NOT_EVALUATED"
    motivo_levers: str = MOTIVO_LEVERS_NAO_AVALIADOS
    eixos_intervencao: list[EixoIntervencao] = Field(default_factory=list)
    fronteira_pareto: list[EixoIntervencao] = Field(default_factory=list)
    recomendacao_primaria: EixoIntervencao | None = None


class BridgeNiveis(BaseModel):
    """ADR-039 The Bridge: N1..N4 levels of the executive waterfall."""

    model_config = ConfigDict(extra="forbid")

    N1_catalogo_base: float
    N2_catalogo_escalado: float
    N3_catalogo_normalizado: float
    N4_operacional_real: float | None = None


class BridgeDesvios(BaseModel):
    model_config = ConfigDict(extra="forbid")

    desvio_escala_abs: float | None = None
    desvio_clima_abs: float | None = None
    delta_estrutural_abs: float | None = None
    delta_real_abs: float | None = None
    delta_real_pct: float | None = None


class BridgeFatores(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fator_quantizacao: float | None = None
    fator_praticabilidade: float | None = None


class BridgeLimitacaoClimaN4(BaseModel):
    """Issue #124: the diagnosed climate gap (N3) is never charged in N4."""

    model_config = ConfigDict(extra="forbid")

    gap_praticabilidade_abs: float
    cobrado_no_custo_operacional: bool
    mensagem: str


class BridgeWaterfall(BaseModel):
    """Executive BridgeWaterfall artifact payload (ADR-039, ADR-018 §D1 typed payload, #203)."""

    model_config = ConfigDict(extra="forbid")

    nota_metodologica: str
    niveis: BridgeNiveis
    desvios: BridgeDesvios
    fatores: BridgeFatores
    status_alerta: str
    limitacao_clima_n4: BridgeLimitacaoClimaN4 | None = None


# ── Resolução de referências circulares (ADR-027) ─────────────────────────
# VetorExposuraCpu vive em canonical.py, que importa reports.py no seu final.
# O import abaixo é tardio (E402) mas seguro: canonical.py define VetorExposuraCpu
# na linha 964, antes de importar reports.py na linha 1076, portanto o símbolo
# já existe no módulo parcial quando chegamos aqui.
from concilium.domain.models.canonical import VetorExposuraCpu  # noqa: E402

ItemExposureCpu.model_rebuild()
RelatorioSensibilidade.model_rebuild()
