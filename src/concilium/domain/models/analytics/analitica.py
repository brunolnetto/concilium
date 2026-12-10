"""Modelos analíticos do espaço ontológico (ADR-058).

Expõem a riqueza do canonical em três dimensões:
    1. Insumo individual — curva ABC exata em application/scheduling/exact_abc_curve (#230)
    2. Tempo — curva S de custo exata em application/scheduling/exact_s_curve (#231)
    3. Equipamento semanal — AgregacaoSemanalEquipamentos (frota ativa por semana)

Todos os tipos são frozen — artefatos imutáveis gerados pelos builders.
"""

from __future__ import annotations

from dataclasses import dataclass

# ── ADR-058 D1: Insumo tipado por atividade ──────────────────────────────────




# ── ADR-058 D3: Agregação semanal de equipamentos ────────────────────────────


@dataclass(frozen=True)
class AgregacaoSemanalEquipamentos:
    """Equipamentos e equipes ativos (contagens físicas) em uma semana ISO."""

    semana_iso: str  # "2026-W23"
    semana_offset: int  # 0-indexed offset from project start
    # Workforce and equipment counts are physical integer quantities.
    # Mobilization rates may be fractional; the deployed weekly counts are not.
    equipamentos_ativos: dict[str, int]  # {equip_id: unidades físicas}
    n_equipamentos_unicos: int
    n_equipes_totais: int  # total de equipes físicas na semana
