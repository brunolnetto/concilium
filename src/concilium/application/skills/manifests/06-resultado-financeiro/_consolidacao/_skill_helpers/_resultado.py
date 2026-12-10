"""Skill 06 (_consolidacao) — Consolidação Financeira (parte extraída de _skill_helpers_a.py)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    pass





def _lesao_aggregates(dist: dict) -> tuple[float, int, float, float, int, float]:
    """Agrega team_weeks/active_weeks/somas de clima-calendário/semanas lesadas/eMW."""
    team_weeks = sum(d.num_equipes for d in dist.values())
    active_weeks = sum(1 for d in dist.values() if d.num_equipes > 0)
    soma_clima = sum(getattr(d, "fator_clima", 1.0) * d.num_equipes for d in dist.values())
    soma_cal = sum(getattr(d, "fator_calendario", 1.0) * d.num_equipes for d in dist.values())
    semanas_lesadas = sum(1 for d in dist.values() if getattr(d, "fator_clima", 1.0) < 0.90)
    # NEP-042 TD-3: eMW_i = Σ_j(m_{ij} × η_j) usando fator_total (= η_s·η_p·η_w)
    # Preferir fator_total quando disponível; fallback para fator_clima × fator_calendario
    emw = sum(
        d.num_equipes
        * float(
            getattr(d, "fator_total", None) or (getattr(d, "fator_clima", 1.0) * getattr(d, "fator_calendario", 1.0))
        )
        for d in dist.values()
    )
    return team_weeks, active_weeks, soma_clima, soma_cal, semanas_lesadas, emw


def _lesao_from_sched(sched: Any) -> dict:
    """Extrai fatores de lesão de produtividade de uma ScheduledActivityCanonical."""
    dist = getattr(sched, "distribuicao_semanal", None) or {}
    if not dist:
        return {}
    team_weeks, active_weeks, soma_clima, soma_cal, semanas_lesadas, emw = _lesao_aggregates(dist)
    if team_weeks == 0:
        return {}
    return {
        "team_weeks": team_weeks,
        "active_weeks": active_weeks,
        "effective_machine_weeks": round(emw, 4),
        "fator_clima": round(soma_clima / team_weeks, 4),
        "fator_cal": round(soma_cal / team_weeks, 4),
        "semanas_lesadas_clima": semanas_lesadas,
    }


def _build_diagnostico_lesao(
    n_equipes: float,
    fator_clima: float,
    semanas_lesadas: int,
    semanas_ativas: int,
    gap_escala: float,
    gap_pool: float,
) -> str:
    """Gera texto de justificativa de lesão para o campo diagnostico_lesao."""
    partes: list[str] = []

    # Lesão por escala de equipes
    if n_equipes > 1.05:
        partes.append(
            f"{n_equipes:.1f} equipes simultaneas (compressao de prazo): "
            f"+{(n_equipes - 1.0) * 100:.0f}% custo sobre 1 equipe."
        )

    # Lesão climática
    lesao_clima_pct = (1.0 - fator_clima) * 100
    if lesao_clima_pct > 0.5 and semanas_lesadas > 0:
        partes.append(
            f"{semanas_lesadas} sem. de {semanas_ativas} com clima < 90% "
            f"(f_clima={fator_clima:.3f}, lesao {lesao_clima_pct:.1f}% da produtividade horaria)."
        )

    # Pool overhead
    if gap_pool > 1_000:
        partes.append(f"Overhead de pool: R$ {gap_pool:,.0f} (ociosidade do contrato compartilhado).")

    if not partes:
        return "Sem desvio significativo identificado."
    return " | ".join(partes)


