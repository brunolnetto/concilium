"""Modelos analíticos do espaço ontológico (ADR-058).

Expõem a riqueza do canonical em três dimensões:
    1. Insumo individual — curva ABC exata em application/scheduling/exact_abc_curve (#230)
    2. Tempo — SCurve (curva S de custo acumulado semana a semana)
    3. Equipamento semanal — AgregacaoSemanalEquipamentos (frota ativa por semana)

Todos os tipos são frozen — artefatos imutáveis gerados pelos builders.
"""

from __future__ import annotations

from dataclasses import dataclass

# ── ADR-058 D1: Insumo tipado por atividade ──────────────────────────────────




# ── ADR-058 D2: Curva ABC por insumo ─────────────────────────────────────────






# ── ADR-058 D3: Agregação semanal de equipamentos ────────────────────────────


@dataclass(frozen=True)
class AgregacaoSemanalEquipamentos:
    """Equipamentos ativos e custos consolidados em uma semana ISO."""

    semana_iso: str  # "2026-W23"
    semana_offset: int  # 0-indexed offset from project start
    # Workforce and equipment counts are physical integer quantities.
    # Mobilization rates may be fractional; the deployed weekly counts are not.
    equipamentos_ativos: dict[str, int]  # {equip_id: unidades físicas}
    n_equipamentos_unicos: int
    n_equipes_totais: int  # total de equipes físicas na semana
    custo_direto_semana: float
    custo_indireto_semana: float
    custo_total_semana: float


# ── ADR-058 D4: S-Curve de custo acumulado ───────────────────────────────────


@dataclass(frozen=True)
class SCurve:
    """Curva S de custo acumulado semana a semana (ADR-058 D4).

    A S-curve é o instrumento central de controle temporal de custo (Earned Value).
    Expõe a trajetória planejada de desembolso ao longo do projeto.

    Invariante: custo_acumulado[-1] ≈ venda_total_com_bdi do resultado.
    """

    projeto_id: str
    gerado_em: str
    total_custo_direto: float
    total_custo_indireto: float
    total_projeto: float

    semanas_iso: tuple[str, ...]  # ordenadas
    custo_semanal: tuple[float, ...]  # R$ por semana
    custo_acumulado: tuple[float, ...]  # R$ acumulado por semana
    pct_acumulado: tuple[float, ...]  # fração 0–1 acumulada

    agregacao_semanal: tuple[AgregacaoSemanalEquipamentos, ...]

    def to_dict(self) -> dict:
        import dataclasses

        def _conv(obj):
            if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
                return {k: _conv(v) for k, v in dataclasses.asdict(obj).items()}
            if isinstance(obj, (list, tuple)):
                return [_conv(v) for v in obj]
            return obj

        return _conv(self)
