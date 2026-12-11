"""Skill 04 — Cronograma (parte extraída de skill.py)."""

from __future__ import annotations

from datetime import date, timedelta
from math import isfinite
from typing import Any

from concilium.domain.models.canonical import (
    DistribuicaoSemanal,
)
from concilium.domain.models.canonical._eap import OrigemCapacidade
from concilium.domain.services.planning.produtividade import produtividade_realizavel


def _iso_week_key(d: date) -> str:
    """Retorna a chave de semana ISO 'AAAA-Www' para uma data."""
    iso = d.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _week_offset(semana_key: str, semanas_obra: list[str], data_inicio: date) -> int:
    """Offset (0-based) de uma chave ISO-week relativo a data_inicio.

    Usa o índice em semanas_obra quando presente; caso a semana exceda o prazo
    nominal (cronograma com makespan > deadline), calcula via aritmética de data
    a partir da segunda-feira da semana ISO. Tolerante a overflow.
    """
    try:
        return semanas_obra.index(semana_key)
    except ValueError:
        year_str, week_str = semana_key.split("-W", 1)
        monday = date.fromisocalendar(int(year_str), int(week_str), 1)
        inicio_monday = data_inicio - timedelta(days=data_inicio.weekday())
        return max(0, (monday - inicio_monday).days // 7)


def _semanas_entre(inicio: date, fim: date) -> list[str]:
    """Lista de chaves 'AAAA-Www' das semanas ISO que cobrem o intervalo [inicio, fim]."""
    semanas: list[str] = []
    seen: set[str] = set()
    d = inicio
    while d <= fim:
        key = _iso_week_key(d)
        if key not in seen:
            seen.add(key)
            semanas.append(key)
        d += timedelta(days=1)
    return semanas


def _build_cpu_lookup(catalogo: dict[str, Any]) -> dict[str, dict]:
    """Indexa CPUs do catálogo por código."""
    return {c["codigo"]: c for c in catalogo.get("cpus", [])}


def _build_producao_lookup(catalogo: dict[str, Any]) -> dict[str, dict]:
    """Indexa artefatos de produtividade por id (ADR-007)."""
    # Suporta tanto 'producoes' (ADR) quanto 'produtividades' (implementação)
    lista = catalogo.get("produtividades", []) or catalogo.get("producoes", [])
    return {p["id"]: p for p in lista}


def _build_insumos_lookup(catalogo: dict[str, Any]) -> dict[str, dict]:
    """Indexa insumos do catálogo por código."""
    return {ins["codigo"]: ins for ins in catalogo.get("insumos", []) if ins.get("codigo")}


def _lookup_eficiencia(
    semana_key: str,
    prat_semanal: dict[str, float],
    prat_mensal: dict[str, float],
) -> float:
    """Busca eficiência para a semana. Fallback: média mensal do mês correspondente."""
    if prat_semanal and semana_key in prat_semanal:
        return prat_semanal[semana_key]

    if prat_mensal:
        year_str, week_str = semana_key.split("-W")
        d = date.fromisocalendar(int(year_str), int(week_str), 1)
        month_key = f"{d.month:02d}"
        if month_key in prat_mensal:
            return prat_mensal[month_key]

    return 1.0


def _capacidade_semanal_por_frentes(
    producao_semanal_base: float,
    num_equipes: int,
    n_max: int,
    prod_item: dict[str, Any] | None = None,
    *,
    horas_semana: float | None = None,
) -> float:
    """Physical installed weekly capacity F(m)*H; no team-allocation loss.

    A catalog rate without a flow graph is explicitly interpreted as the
    rate **per independent front** (P10-B, pending calibration provenance #9).
    When a flow graph is provided, its capacities are authoritative in units
    of output per hour; shared bottlenecks are not replicated by m.
    """
    from concilium.domain.services.sinergia_equipe import (
        capacidade_efetiva_frentes,
        construir_producao_catalogo_para_sinergia,
        derivar_producao_horaria,
        validar_referencias_grafo,
    )

    if producao_semanal_base < 0 or not isfinite(producao_semanal_base):
        raise ValueError("weekly productivity must be finite and nonnegative")
    if horas_semana is not None and (not isfinite(horas_semana) or horas_semana <= 0):
        raise ValueError("contractual weekly hours must be positive and finite")
    if n_max <= 0:
        raise ValueError("maximum number of fronts must be positive")
    if num_equipes == 0:
        return 0.0

    graph_raw = (prod_item or {}).get("grafo_sinergia")
    if graph_raw:
        typed = construir_producao_catalogo_para_sinergia(prod_item or {})
        if typed is None or typed.grafo_sinergia is None:
            raise ValueError("invalid synergy graph; physical capacity cannot be certified")
        graph = typed.grafo_sinergia
        # The flow may contain abstract process vertices, but physical
        # resources explicitly referenced by capacities, relations, or
        # declared bottlenecks must be present in the mobilized team.
        # Never infer phantom equipment via _num_unidades_elemento's
        # legacy fallback to one unit.
        violations = validar_referencias_grafo(graph, typed.composicao_padrao_equipe)
        if violations:
            raise ValueError(
                "VAL-SINERGIA-01: graph references resources absent from the team"
            )
        derived = derivar_producao_horaria(graph, typed.composicao_padrao_equipe)
        if derived.producao_horaria_derivada is None:
            raise ValueError("synergy graph has no productive physical capacity")
        # The hours H in F_i(m) * H are contractual. Never recover H by
        # dividing weekly P*H by catalog P: the selected CPU productivity
        # may be independently calibrated or the graph may supply the
        # authoritative bottleneck, and those hourly rates can differ.
        # Reconstructing H from mismatched P values silently invents a
        # shorter workweek and breaks scope closure (P10-B regression).
        if horas_semana is None:
            raise ValueError("graph capacity requires explicit contractual weekly hours")
        hours = horas_semana
        if graph.arestas_fluxo:
            # Explicit flow graph: source supply scales with mobilized
            # fronts, downstream shared resources do not.
            effective = capacidade_efetiva_frentes(
                graph, num_equipes, n_max, derived.producao_horaria_derivada
            )
        else:
            # Legacy element-capacity graph represents the composition
            # of ONE front; independently replicated fronts add capacity.
            # It must not be dropped in favour of an uncalibrated catalog P.
            effective = capacidade_efetiva_frentes(
                None, num_equipes, n_max, derived.producao_horaria_derivada * n_max
            )
        return hours * effective

    if producao_semanal_base == 0:
        raise ValueError("active fronts require positive declared productivity")
    return capacidade_efetiva_frentes(
        None, num_equipes, n_max, producao_semanal_base * n_max
    )


def _origem_capacidade(
    prod_item: dict[str, Any] | None,
    *,
    is_fallback: bool = False,
) -> OrigemCapacidade:
    """Classify the ONE capacity input without granting certification.

    The no-graph case is explicitly an assumed *per-front* linear rate, not
    proof of a measured team-level F(m). Version/source evidence is #23.
    """
    if prod_item and prod_item.get("grafo_sinergia"):
        raw_graph = prod_item["grafo_sinergia"]
        if isinstance(raw_graph, dict) and raw_graph.get("arestas_fluxo"):
            return "GRAFO_FLUXO"
        return "GRAFO_ELEMENTOS"
    if is_fallback:
        return "FALLBACK_ARBITRARIO"
    return "TAXA_POR_FRENTE_ASSUMIDA"


def _capacidade_semanal_disponivel(
    capacidade_instalada: float,
    praticabilidade: float,
    calendario: float,
    jornada: float = 1.0,
) -> float:
    """Single availability equation for a physical F_i(m) * H_i baseline.

    Productivity F_i(m) is defined by the mobilized team's resource
    composition and is *not* separately calibrated for weather or dates.
    Practical conditions, operational calendar and working-time availability
    are orthogonal factors applied exactly once. Scope closure is independent.
    """
    return produtividade_realizavel(
        capacidade_instalada, praticabilidade, calendario, jornada
    )


def _build_dist_cell(
    producao_semanal_base: float,
    num_eq: int,
    n_max: int,
    fator_clima: float,
    fator_calendario: float,
    quantitativo: float,
    qtd_acumulada: float,
    M_max: float = 1.0,
    fator_jornada: float = 1.0,
    capacidade_fisica_semanal: float | None = None,
    *,
    horas_contratuais_semana: float | None = None,
    origem_produtividade: OrigemCapacidade = "NAO_DECLARADA",
) -> DistribuicaoSemanal:
    """Build a weekly physical-capacity cell without allocation penalties.

    The nominal capacity q_max_celula represents F_i(m_ij)*H for the fronts
    **actually mobilized**, never an envelope based on m_i^max. The reduced
    physical output is weather/calendar/journey; a partial final week is a
    separately visible closure fraction phi, not a further productivity loss.
    Legacy eta_s and eta_w remain 1.0 to prevent downstream double application.
    """
    import math

    if capacidade_fisica_semanal is None:
        capacidade_fisica_semanal = producao_semanal_base * num_eq
    if not math.isfinite(capacidade_fisica_semanal) or capacidade_fisica_semanal < 0:
        raise ValueError("invalid installed weekly capacity")
    if not (0.0 <= fator_clima <= 1.0 and 0.0 <= fator_calendario <= 1.0
            and 0.0 <= fator_jornada <= 1.0):
        raise ValueError("exogenous physical factors must lie in [0,1]")
    if horas_contratuais_semana is not None and (
        not math.isfinite(horas_contratuais_semana) or horas_contratuais_semana <= 0
    ):
        raise ValueError("contractual weekly hours must be positive and finite")
    if not math.isfinite(M_max) or M_max <= 0:
        raise ValueError("calibrated management multiplier must be positive")
    if num_eq < 0 or n_max <= 0:
        raise ValueError("invalid number of fronts")

    q_max = capacidade_fisica_semanal
    # One productivity F(m); exogenous practicability/calendar/journey
    # affect available output once, never the underlying calibrated rate.
    eta_p = fator_clima * fator_calendario * fator_jornada
    capacidade_real = _capacidade_semanal_disponivel(
        q_max, fator_clima, fator_calendario, fator_jornada
    )
    qtd_remanescente = max(0.0, quantitativo - qtd_acumulada)
    qtd_executada = min(capacidade_real, qtd_remanescente)
    fracao_fechamento = (qtd_executada / capacidade_real) if capacidade_real > 0 else 0.0
    # An externally calibrated management loss must be its own versioned
    # physical input; M_max does not multiply the capacity again here.
    eta_total = eta_p  # closure is NOT an efficiency loss
    perda_exogena = max(0.0, q_max - capacidade_real)
    qtd_acumulada_nova = qtd_acumulada + qtd_executada
    pct = qtd_acumulada_nova / quantitativo if quantitativo > 0 else 0.0
    return DistribuicaoSemanal(
        num_equipes=num_eq,
        qtd_executada=qtd_executada,
        qtd_acumulada=qtd_acumulada_nova,
        pct=round(pct, 4),
        eficiencia=1.0,  # control efficiency unknown; neutral in a planned schedule
        fator_clima=round(fator_clima, 4),
        fator_calendario=round(fator_calendario, 4),
        fator_jornada=round(fator_jornada, 4),
        fator_total=round(eta_total, 4),
        eta_s=1.0,  # neutral legacy field; not a loss
        eta_p=round(eta_p, 4),
        eta_w=1.0,  # neutral legacy control factor; phi has its own field
        fracao_fechamento=fracao_fechamento,
        q_max_celula=q_max,
        perda_fisica=perda_exogena,
        origem_produtividade=origem_produtividade,
        horas_contratuais_semana=horas_contratuais_semana,
        produtividade_fisica_horaria=(
            q_max / horas_contratuais_semana
            if horas_contratuais_semana is not None else None
        ),
        capacidade_disponivel_semana=capacidade_real,
        desempenho_observado="NAO_OBSERVADO",
        estado_calibracao="NAO_CERTIFICADA",
    )

__all__ = [
    "_build_cpu_lookup",
    "_build_dist_cell",
    "_capacidade_semanal_por_frentes",
    "_capacidade_semanal_disponivel",
    "_origem_capacidade",
    "_build_insumos_lookup",
    "_build_producao_lookup",
    "_iso_week_key",
    "_lookup_eficiencia",
    "_semanas_entre",
    "_week_offset",
]
