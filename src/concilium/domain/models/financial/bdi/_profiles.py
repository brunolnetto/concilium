"""ADR-023 §D3 — decomposição de custo de equipamento (catálogo).

O perfil BDI em ponto flutuante (`PerfilBdiProjeto` e afins), a tabela `TabelaBdi`
/`DEFAULT_BDI_TABELA` e os resolvedores saíram em #234 (P23 N45).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

# ── D3 — Decomposição de Custo de Equipamento ────────────────────────────


class DecomposicaoEquipamento(BaseModel):
    """Decomposição de custo de equipamento em sub-categorias para BDI correto (ADR-023 §D3).

    Permite aplicar o BDI correto por sub-componente:
      custo_mao_obra_h + custo_capital_h  -> BDI MAO_OBRA
      custo_diesel_h                      -> BDI DIESEL
      custo_material_h                    -> BDI MATERIAL

    Registrada em AtributosInsumo para enriquecer o catálogo.
    Usada pelo estágio de precificação (06-resultado-financeiro) em vez da ponderação 70%/30%.
    """

    model_config = ConfigDict(frozen=True)

    equip_id: str
    custo_hora_total: float = Field(gt=0, description="Custo operacional total por hora (R$/h)")
    custo_mao_obra_h: float = Field(ge=0, description="Operador + manutenção -> BDI MAO_OBRA")
    custo_diesel_h: float = Field(ge=0, description="consumo_litros_hora × preco_diesel -> BDI DIESEL")
    custo_material_h: float = Field(ge=0, description="Lubrificantes, pneus, peças -> BDI MATERIAL")
    custo_capital_h: float = Field(ge=0, description="Depreciação + remuneração capital -> BDI MAO_OBRA")

    @model_validator(mode="after")
    def _check_components_sum(self) -> DecomposicaoEquipamento:
        total_comp = self.custo_mao_obra_h + self.custo_diesel_h + self.custo_material_h + self.custo_capital_h
        if abs(total_comp - self.custo_hora_total) > 0.01:
            raise ValueError(
                f"Soma dos componentes ({total_comp:.4f}) difere de "
                f"custo_hora_total ({self.custo_hora_total:.4f}) em mais de R$ 0.01."
            )
        return self

    @property
    def fracao_mao_obra(self) -> float:
        """Fração do custo total que vai para BDI MAO_OBRA (mão de obra + capital)."""
        return round((self.custo_mao_obra_h + self.custo_capital_h) / self.custo_hora_total, 6)

    @property
    def fracao_diesel(self) -> float:
        return round(self.custo_diesel_h / self.custo_hora_total, 6)

    @property
    def fracao_material(self) -> float:
        return round(self.custo_material_h / self.custo_hora_total, 6)
