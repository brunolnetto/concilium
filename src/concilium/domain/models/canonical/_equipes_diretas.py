"""Camada 4 — Modelo canônico do orçamento (parte extraída de canonical.py)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from concilium.domain.models.catalog.catalogo import PapelFuncao

# #234 (P23 N49): o dinheiro em float das equipes diretas saiu (salário, encargos, aluguel,
# manutenção, diesel em R$, material, mob/desmob, custo_total e agregados); os campos antigos
# são descartados na leitura (extra="ignore"). A equipe é só física.


class FuncaoEquipeDireta(BaseModel):
    model_config = ConfigDict(extra="ignore")

    funcao_id: str = ""
    descricao: str = ""
    num_pessoas: int = 0
    # Papel contabilizável herdado de FuncaoEquipe.papel (propaga do catálogo via skill 03)
    papel: PapelFuncao = "direto"


class EquipamentoEquipeDireta(BaseModel):
    model_config = ConfigDict(extra="ignore")

    equip_id: str = ""
    descricao: str = ""
    num_unidades: int = 0
    consumo_litros_hora: float | None = None
    tipo_combustivel: str | None = None


class EquipeDireta(BaseModel):
    model_config = ConfigDict(extra="ignore")

    equipe_id: str = ""
    item_id: str = ""
    cpu_id: str = ""
    nome: str = ""
    num_equipes_base: int = 1
    funcoes: list[FuncaoEquipeDireta] = Field(default_factory=list)
    equipamentos: list[EquipamentoEquipeDireta] = Field(default_factory=list)
    # Formalismo Parte III: produtividade da equipe e regime de trabalho.
    produtividade_horaria: float = 0.0
    horas_dia: float = 0.0
    dias_semana: float = 0.0
    permanencia_meses: float = Field(default=0.0, ge=0)
    # ADR-172: ativos/SEMANAS_POR_MES (contagem de semanas ativas, robusto a rampa).
    permanencia_efetiva_meses: float = Field(default=0.0, ge=0)
    modo_estimativa: Literal["inicial", "refinado"] = "refinado"  # ADR-030 D4


class CustomTeamComposition(BaseModel):
    """ADR-006: Composição de equipe customizada (fora do padrão do CPU).

    Requer aprovação explícita com justificativa documentada.
    """

    model_config = ConfigDict(extra="ignore")

    activity_id: str
    cpu_id: str

    composition_standard: dict[str, int] = Field(default_factory=dict)
    composition_custom: dict[str, int] = Field(default_factory=dict)

    reason: Literal[
        "insufficient_pool_capacity",
        "learning_curve",
        "site_constraints",
        "economic_optimization",
        "temporary_specialization",
    ]

    approved_by: str
    approved_at: datetime
    approval_note: str


