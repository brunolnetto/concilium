"""Camada 4 — Modelo canônico do orçamento (parte extraída de canonical.py)."""

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


def _finite_numeric_equals(value: object, expected: int) -> bool:
    """Compare a pre-coercion legacy value without bool/float coercion."""
    if isinstance(value, bool):
        return False
    try:
        numeric = Decimal(str(value).strip())
    except (InvalidOperation, TypeError, ValueError):
        return False
    return numeric.is_finite() and numeric == Decimal(expected)


CategoriaRecurso = Literal["EQUIPAMENTO", "MAQUINARIO", "EQUIPE", "MATERIAL"]
CriticidadeRecurso = Literal["CRITICA", "NORMAL", "OPCIONAL"]
StatusAlocacao = Literal["PLANEJADA", "ATIVA", "COMPLETADA", "CANCELADA"]


class TipoRecurso(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    nome: str
    categoria: CategoriaRecurso
    # #234 (P23 N52): `custo_unitario_dia` saiu (era opcional desde N49/D6); ignorado na leitura.
    especificacoes: dict = Field(default_factory=dict)
    proveniencia: Literal["CONFIGURADO", "DERIVADO_SKILL03", "DERIVADO_SKILL05"] = "CONFIGURADO"


class RecursoPool(BaseModel):
    """Pool de recursos disponíveis para o projeto (não double-counted)."""

    model_config = ConfigDict(extra="ignore")

    id: str
    tipo_id: str
    projeto_id: str
    quantidade_total: int = Field(ge=1)
    quantidade_disponivel: int = Field(ge=0)
    data_aquisicao: date | None = None
    # #234 (P23 N52): `custo_aquisicao_total` saiu; ignorado na leitura. A quarentena abaixo
    # ainda olha o valor cru de um registro antigo.
    proveniencia: Literal["CONFIGURADO", "DERIVADO_SKILL03", "DERIVADO_SKILL05", "LEGACY_UNVERIFIED"] = "CONFIGURADO"

    @model_validator(mode="before")
    @classmethod
    def _classify_ambiguous_legacy_pool(cls, value):
        """Quarantine a synthetic-looking legacy pool only when provenance is absent.

        A matching identifier and quantity are not sufficient proof of origin:
        preserve ambiguous state but do not treat it as physical capacity.
        """
        if isinstance(value, dict) and "proveniencia" not in value:
            tipo_id = value.get("tipo_id")
            if (
                isinstance(tipo_id, str)
                and tipo_id.startswith(("FUNC-", "EQUIP-"))
                and _finite_numeric_equals(value.get("quantidade_total"), 1000)
                and _finite_numeric_equals(value.get("quantidade_disponivel"), 1000)
                and _finite_numeric_equals(value.get("custo_aquisicao_total", 0), 0)
            ):
                return {**value, "proveniencia": "LEGACY_UNVERIFIED"}
        return value


class CadeiaPerpetuacao(BaseModel):
    """Cadeia de perpetuação de instâncias de recurso — ADR-073.

    Agrupa atividades consecutivas que usam o mesmo tipo de recurso com gap ≤ δ,
    mantendo a frota mobilizada entre atividades para evitar mob/demob intermediários.

    Uma cadeia gera exatamente 1 mobilização e 1 desmobilização, independentemente
    do número de atividades cobertas.
    """

    model_config = ConfigDict(extra="ignore")

    cadeia_id: str  # ex: "cadeia-desmat-1"
    tipo_id: str  # ex: "DESMAT"
    item_ids: list[str] = Field(default_factory=list)  # atividades em ordem de início
    semana_inicio: str = ""  # primeira semana ativa do primeiro item
    semana_fim: str = ""  # última semana ativa do último item
    semanas_ativas: int = 0  # soma de active_weeks de todos os itens
    semanas_ociosas: int = 0  # soma dos gaps dentro da cadeia
    n_mobilizacoes: int = 1  # sempre 1 por cadeia
    n_desmobilizacoes: int = 1  # sempre 1 por cadeia
    machine_weeks_ativas: int = 0  # Σ required_i × active_weeks_i (ramp-adjusted)
    delta_aplicado_semanas: int = 2  # threshold de gap efetivo usado


class RecursoContrato(BaseModel):
    """Contrato de pool de recursos — ADR-071.

    Representa o contrato físico de um tipo de recurso compartilhado: quantidade
    contratada (pico de demanda simultânea), span de semanas, demanda física e
    as cadeias de perpetuação (ADR-073: n_cadeias, r_naive).

    #234 (P23 N46): as taxas e custos em float do contrato saíram; o dinheiro do
    pool é o exato (testemunha P16, P23 N19).
    """

    model_config = ConfigDict(extra="ignore")

    contrato_id: str  # ex: "contrato-esc-3cat"
    tipo_id: str  # ex: "ESC-3CAT"
    quantidade_contratada: int  # pool_size do rcpsp_spec
    semana_inicio: str  # primeira semana ativa (ex: "S001")
    semana_fim: str  # última semana ativa
    semanas_contrato: int  # span total (semana_fim_idx - semana_inicio_idx + 1)
    items_cobertos: list[str] = Field(default_factory=list)  # item_ids que usam este tipo
    # P16-D: source-of-truth from the typed physical profile a_i,g(m_ij).
    # Empty maps mean legacy unverified provenance: never certify pool parity.
    demanda_fisica_semanal: dict[str, int] = Field(default_factory=dict)
    demanda_por_item_semanal: dict[str, dict[str, int]] = Field(default_factory=dict)
    # Exact physical mobilization m_i,j used when evaluating a_i,g(m_i,j).
    # Do not scale this by weather, calendar or effective throughput.
    # Missing provenance is an uncertified legacy contract.
    frentes_por_item_semanal: dict[str, dict[str, int]] = Field(default_factory=dict)
    # P16-E opt-in witness: exact assignment for fixed, verified physical demand.
    # It is deliberately separate from legacy cost projections and is not PROJECT_GO.
    p16_global_assignment: dict[str, object] | None = None
    # #224: when P16 has no witness because the contract is UNKNOWN_CONTRACT, why:
    # {"origem": "DECLARACAO"|"CATALOGO", "termos": [declared term fields at fault], "motivo": text}.
    # None when the contract is witnessed or the cause was not recorded (older canonicals).
    p16_contrato_desconhecido: dict[str, object] | None = None
    # ADR-080: semana de mobilização por instância (número → semana ISO).
    # {} = todas as instâncias são mobilizadas desde semana_inicio (comportamento legado).
    mobilizacao_por_instancia: dict[int, str] = Field(default_factory=dict)
    # ADR-073: diagnóstico de perpetuação
    n_cadeias: int = 0  # número de cadeias (= número de mob/demob do tipo)
    r_naive: int = 0  # R_r^naive = Σ e_{i,r} (upper bound disjunto)
    # P13-B: explicit commercial selector; None is legacy/NOT_EVALUATED, never baseline.
    regime_economico_p13: Literal["FULL_RATE_STANDBY", "DISCOUNTED_STANDBY", "EXPLICIT_OFF_HIRE"] | None = None
    origem_regime_p13: str | None = None  # independently declared contract provenance
    moeda_regime_p13: str | None = None  # no implicit BRL/USD fallback
    # ADR-156: composição de funções de MO por trás deste tipo_id — {funcao_id: num_pessoas}
    # por UMA instância de equipe (não multiplicado por quantidade_contratada). Default {}
    # preserva comportamento (nenhum builder do pipeline real popula ainda — wiring futuro).
    composicao_funcoes_mo: dict[str, int] = Field(default_factory=dict)
    # ADR-157: espelho de composicao_funcoes_mo para equipamento — {equip_id: num_unidades}
    # por UMA instância de equipe. Mesma disciplina (default {}, sem wiring ainda).
    composicao_equipamentos_eq: dict[str, int] = Field(default_factory=dict)


# ── ADR-077: Recurso Instancial ───────────────────────────────────────────────


class SegmentoAtividade(BaseModel):
    """Segmento contínuo de alocação de um slot de recurso a uma atividade — ADR-083.

    Captura o intervalo exato [semana_inicio, semana_fim] em que um slot específico
    de um contrato de pool esteve alocado a uma atividade sem interrupção.  Gerado
    por `_build_instancias_recurso` a partir do rastreio semana-a-semana do slot.
    Base física do ciclo de vida da instância (estados prod/idle/off).

    ADR-153 F1: `identidade_fisica_id` é um rótulo opcional, declarado externamente
    após o solve — não muda o que o segmento representa (ainda é sobre o slot
    contratual, não sobre identidade física por definição do próprio slot).
    """

    model_config = ConfigDict(extra="ignore")

    activity_id: str  # item_id da atividade coberta
    semana_inicio: str  # primeira semana do segmento (ISO, ex: "2026-W35")
    semana_fim: str  # última semana do segmento (inclusive)
    machine_weeks: int = 0  # quantidade de semanas de trabalho neste segmento
    # ADR-153 F1: rótulo declarativo opcional — qual ativo físico (matrícula/placa)
    # de fato ocupou este segmento. Nunca preenchido pelo solver/atribuição de slots
    # (ADR-077 segue sem noção de identidade física); só por enriquecimento externo
    # via atribuir_identidade_fisica_segmentos (pool_identidade_fisica.py).
    identidade_fisica_id: str | None = None


class InstanciaRecurso(BaseModel):
    """Slot instancial de um contrato de pool — ADR-077.

    Representa uma posição contratual numerada dentro do pool (ex: "ESC-3CAT-03"),
    com rastreio de utilização ao longo do projeto.

    Não representa um ativo físico específico — o contrato compra capacidade (slots),
    e o ativo físico que ocupa um slot pode variar por substituição ou manutenção.
    """

    model_config = ConfigDict(extra="ignore")

    instancia_id: str  # ex: "ESC-3CAT-03"
    contrato_id: str  # FK → RecursoContrato.contrato_id
    tipo_id: str  # ex: "ESC-3CAT"
    numero: int  # 1-based: posição no pool
    semana_entrada: str  # primeira semana do contrato
    semana_saida: str  # última semana do contrato
    semanas_ativas: int = 0  # semanas com atividade atribuída
    semanas_standby: int = 0  # semanas contratadas sem atividade
    taxa_utilizacao_pct: float = 100.0  # semanas_ativas / (ativas + standby) × 100
    atividades_cobertas: list[str] = Field(default_factory=list)  # activity_ids
    # ADR-079: Desmobilização Antecipada (diagnóstico)
    semana_ultima_atividade: str = ""  # última semana com atividade atribuída
    # ADR-080: desmob antecipada efetiva (semanas finais do contrato fora do ciclo da instância)
    desmob_antecipada_aplicada: bool = False
    # ADR-083: linha do tempo de alocação por atividade — segmentos contínuos por slot
    segmentos_atividade: list[SegmentoAtividade] = Field(default_factory=list)

    # ── ADR-085 D1/D3: ciclo de vida e custo instancial composicional ─────────
    # Linha do tempo σ_k(j) ∈ {prod, idle, off}. mob = 1ª semana ativa (mob tardia);
    # demob = última semana coberta (após desmob antecipada efetiva). off = fora do ciclo (custo 0).
    semana_mobilizacao: str = ""  # 1ª semana ativa (late mob); "" = span do contrato (legado)
    semana_desmobilizacao: str = ""  # última semana coberta após desmob efetiva; "" = span do contrato
    semanas_off: int = 0  # semanas do span do contrato fora de [mob, demob]
    # #234: o custo instancial em float (ADR-085 D2/D3) saiu; o dinheiro do pool é o exato (P23 N19).
    # ADR-086: gaps-ponte mantidos ociosos (idle) deste slot — activity_id="__idle__".
    # Registrados por _build_instancias_recurso onde a classificação idle/off já ocorre,
    # para o CuboPoolInstancial reconstruir o estado semana a semana sem recomputar (ADR-086 R3).
    segmentos_idle: list[SegmentoAtividade] = Field(default_factory=list)


class ComposicaoEquipeAtividade(BaseModel):
    """Composição instancial da equipe de uma atividade — ADR-077.

    Liga uma atividade às instâncias do pool que a alimentaram, com rastreabilidade
    dos slots utilizados e do volume de machine-weeks gerado.
    """

    model_config = ConfigDict(extra="ignore")

    activity_id: str  # item_id (EAP)
    tipo_id: str  # tipo do recurso (ex: "ESC-3CAT")
    contrato_id: str  # FK → RecursoContrato.contrato_id
    pool_size: int  # quantidade_contratada do contrato
    n_instancias: int  # nº de slots atribuídos a esta atividade
    required: int  # required_resources[tipo_id] do rcpsp_spec
    instancias_numeros: list[int] = Field(default_factory=list)  # números dos slots usados
    semana_inicio: str = ""  # primeira semana ativa da atividade
    semana_fim: str = ""  # última semana ativa da atividade
    machine_weeks: int = 0  # total machine-weeks (required × active_weeks)


class ResumoUtilizacaoContrato(BaseModel):
    """Resumo agregado de utilização por contrato de pool — ADR-077.

    Agrega métricas de OEE simplificado (sem qualidade, foco em disponibilidade × uso)
    para um tipo de recurso ao longo do projeto.
    """

    model_config = ConfigDict(extra="ignore")

    contrato_id: str
    tipo_id: str
    quantidade_contratada: int
    semanas_contrato: int
    machine_weeks_disponiveis: int  # quantidade_contratada × semanas_contrato
    machine_weeks_usados: int  # Σ semanas_ativas de todas as instâncias
    machine_weeks_standby: int  # Σ semanas_standby de todas as instâncias
    taxa_utilizacao_pct: float  # machine_weeks_usados / disponiveis × 100
    instancias_standby_alto: list[str] = Field(default_factory=list)  # IDs com utilização < 65%
    # OK ≥ 65%, AVISO 35–65%, CRITICO < 35%
    status_utilizacao: Literal["OK", "AVISO", "CRITICO"] = "OK"


class RequisitoRecurso(BaseModel):
    """Requisito declarativo: atividade X precisa de Y unidades do tipo Z."""

    model_config = ConfigDict(extra="ignore")

    requisito_id: str
    atividade_id: str
    tipo_recurso_id: str
    descricao: str
    quantidade: float = Field(gt=0)
    data_inicio: date
    data_termino: date
    criticidade: CriticidadeRecurso = "NORMAL"


class Alocacao(BaseModel):
    """Alocação concreta: recurso R atribuído à atividade A no período T.

    Invariante: quantidade_alocada <= RecursoPool.quantidade_total no período.
    Garantida pelo skill 03B, nunca contada duas vezes.
    """

    model_config = ConfigDict(extra="ignore")

    id: str
    atividade_id: str
    recurso_id: str  # FK -> RecursoPool.id
    quantidade_alocada: float = Field(gt=0)
    data_inicio: date
    data_termino: date
    status: StatusAlocacao = "PLANEJADA"
    # ADR-019 D3: CONSTRANGIDO = pool esgotado após esta alocação (sem margem)
    criticidade_recurso: Literal["LIVRE", "CONSTRANGIDO"] = "LIVRE"


class ConflitoPico(BaseModel):
    """Conflito detectado: demanda ultrapassa capacidade em algum período."""

    model_config = ConfigDict(extra="ignore")

    recurso_id: str
    tipo_nome: str
    periodo_inicio: date
    periodo_termino: date
    quantidade_disponivel: int
    quantidade_necessaria: float
    excedente: float
    atividades_conflitantes: list[str]
    recomendacoes: list[str]


# ── ADR-009: Indirect Costs as First-Class Models ─────────────────────────────


# #234 (W5): nomes do dinheiro legado (float) das instâncias e do resumo de utilização, que
# nunca são servidos em relatórios (P23 N36). Os campos da instância já saíram do modelo; o do
# resumo sai com as taxas de contrato.
CAMPOS_DINHEIRO_LEGADO_INSTANCIA: frozenset[str] = frozenset({
    "custo_standby",
    "economia_desmobilizacao_antecipada",
    "semanas_antecipacao_possivel",
    "custo_ativo_mo",
    "custo_ativo_eq",
    "custo_ativo_comb",
    "custo_ativo_mat",
    "custo_idle_mo",
    "custo_idle_eq",
    "custo_mob_instancia",
    "custo_demob_instancia",
    "custo_instancia_total",
})
CAMPOS_DINHEIRO_LEGADO_RESUMO: frozenset[str] = frozenset({"custo_standby_total"})
