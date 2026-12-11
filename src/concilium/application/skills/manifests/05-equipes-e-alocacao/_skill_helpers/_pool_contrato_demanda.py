"""Skill 05 — Equipes e Alocação (helpers A, parte extraída de _pool_contrato.py)."""

from __future__ import annotations

import math
from fractions import Fraction

from concilium.domain.models.canonical import ValidacaoItem

from .week_index import iso_week_index  # ty: ignore[import-not-found]


def _week_idx(semana: str) -> int:
    """Converte chave de semana para índice inteiro comparável.

    Suporta dois formatos:
    - "S052"      → 52  (índice sequencial do benchmark)
    - "2026-W48"  → número de semanas desde época fixa (ISO 8601)
    """
    s = str(semana).strip()
    # Formato S-index: "S001", "S052", etc.
    if s.startswith("S") and s[1:].isdigit():
        return int(s[1:])
    # Formato ISO: "2026-W48" ou "2026-W08"
    if "-W" in s:
        return iso_week_index(s)
    # Fallback: tenta int direto
    try:
        return int(s.lstrip("0") or "0")
    except ValueError:
        return 0


def _integral_front_count(value: object, label: str) -> int:
    """Physical team count must be a finite, nonnegative integer."""
    # The scheduler stores normalized integer ramps as binary floats:
    # m_peak * (7 / 25) is 7.000000000000001. Recognize only IEEE-754
    # roundoff in *computed floats*. Exact strings/Decimal/Fraction with
    # fractional quantities stay invalid: no arbitrary resource rounding.
    if isinstance(value, float):
        if not math.isfinite(value) or value < 0 or value > 2**53:
            raise ValueError(f"VAL-POOL-DEMANDA-01: {label} has invalid team count")
        nearest = round(value)
        # Zero teams must be exactly zero. A subnormal positive allocation
        # is fractional physical demand, not an artifact of an integer ramp.
        if nearest == 0 and value != 0:
            raise ValueError(f"VAL-POOL-DEMANDA-01: {label} must be a nonnegative integer")
        bound = 2 * max(math.ulp(value), math.ulp(float(nearest)))
        if abs(value - nearest) > bound:
            raise ValueError(f"VAL-POOL-DEMANDA-01: {label} must be a nonnegative integer")
        return int(nearest)
    try:
        number = Fraction(str(value))
    except (ValueError, ZeroDivisionError, TypeError, OverflowError) as exc:
        raise ValueError(f"VAL-POOL-DEMANDA-01: {label} has invalid team count") from exc
    if number.denominator != 1 or number < 0:
        raise ValueError(f"VAL-POOL-DEMANDA-01: {label} must be a nonnegative integer")
    return int(number)


def _demand_from_team_profile(
    required: int,
    peak_frentes: int,
    fronts: object,
    tipo: str,
    profile: dict | None = None,
) -> int:
    """Evaluate the physical a_i,g(m) without inferring an unproved model.

    'required' is the resource count at the scheduled peak. A type with
    composite-team identity has one fungible team unit per front. Other types
    require either 'per_front' or a declared 'by_fronts' table whenever a
    subpeak week is scheduled. Integer divisibility by peak is NOT proof
    that a shared resource scales linearly with teams.
    """
    m = _integral_front_count(fronts, "m_ij")
    if not isinstance(required, int) or isinstance(required, bool) or required < 0:
        raise ValueError(f"VAL-POOL-DEMANDA-01: invalid peak demand of resource {tipo}")
    if peak_frentes <= 0 or m > peak_frentes:
        raise ValueError(f"VAL-POOL-DEMANDA-01: {tipo} fronts exceed or lack peak calibration")
    if m == 0:
        return 0

    if profile is not None:
        if not isinstance(profile, dict):
            raise ValueError(f"VAL-POOL-DEMANDA-01: {tipo} has invalid composition profile")
        if "per_front" in profile and "by_fronts" in profile:
            raise ValueError(f"VAL-POOL-DEMANDA-01: {tipo} has ambiguous composition model")
        if "per_front" in profile:
            count = _integral_front_count(profile["per_front"], f"{tipo}.per_front")
            if count * peak_frentes != required:
                raise ValueError(f"VAL-POOL-DEMANDA-01: {tipo} peak disagrees with per-front composition")
            return count * m
        if "by_fronts" in profile:
            table = profile["by_fronts"]
            if not isinstance(table, dict) or str(m) not in table or str(peak_frentes) not in table:
                raise ValueError(f"VAL-POOL-DEMANDA-01: {tipo} missing a_i,g(m) for demanded fronts")
            peak_count = _integral_front_count(table[str(peak_frentes)], f"{tipo}.peak")
            if peak_count != required:
                raise ValueError(f"VAL-POOL-DEMANDA-01: {tipo} peak disagrees with declared table")
            return _integral_front_count(table[str(m)], f"{tipo}.a(m)")
        raise ValueError(f"VAL-POOL-DEMANDA-01: {tipo} missing a_i,g(m) data")

    if tipo.startswith(("EQUIPE-COMP-", "EQUIPE-CPU-")):
        if required != peak_frentes:
            raise ValueError(f"VAL-POOL-DEMANDA-01: {tipo} must represent one composite team per front")
        return m

    # At peak the declared count is known; away from peak a nonlinear shared
    # resource is possible even when required/peak is an integer.
    if m == peak_frentes:
        return required
    raise ValueError(
        f"VAL-POOL-DEMANDA-01: {tipo} needs explicit a_i,g(m) "
        f"for m={m}, peak={peak_frentes}, required={required}"
    )


def _accum_week_demand(
    tipo_week_demand: dict,
    tipo: str,
    active_weeks: list,
    dist: dict,
    required: int,
    peak_frentes: int,
    *,
    weekly_counts: dict[str, int] | None = None,
    profile: dict | None = None,
) -> None:
    """Accumulate exact weekly demand for one homogeneous resource type."""
    counts = weekly_counts or {
        w: _demand_from_team_profile(required, peak_frentes, getattr(dist[w], "num_equipes", 0), tipo, profile)
        for w in active_weeks
    }
    week_demand = tipo_week_demand.setdefault(tipo, {})
    for w in active_weeks:
        week_demand[w] = week_demand.get(w, 0) + counts[w]


def _add_tipo_item_demand(
    tipo: str,
    iid: str,
    required: int,
    peak_frentes: int,
    active_weeks: list,
    dist: dict,
    tipo_items: dict,
    tipo_week_demand: dict,
    *,
    weekly_counts: dict[str, int] | None = None,
    profile: dict | None = None,
) -> None:
    """Use the SAME integer counts for item machine-weeks and pool demand."""
    counts = weekly_counts if weekly_counts is not None else {
        w: _demand_from_team_profile(
            required, peak_frentes, getattr(dist[w], "num_equipes", 0), tipo, profile
        )
        for w in active_weeks
    }
    actual_mw = sum(counts.values())
    tipo_items.setdefault(tipo, []).append(
        {
            "item_id": iid,
            "required": required,
            "active_weeks": active_weeks,
            "machine_weeks": actual_mw,
            "demand_per_week": dict(counts),  # exact physical source for instances
            "frentes_por_semana": {
                w: _integral_front_count(getattr(dist[w], "num_equipes", 0), f"{iid}/{w}")
                for w in active_weeks
            },
            "start_idx": _week_idx(active_weeks[0]),
            "end_idx": _week_idx(active_weeks[-1]) + 1,
            "semana_inicio": active_weeks[0],
            "semana_fim": active_weeks[-1],
        }
    )
    _accum_week_demand(
        tipo_week_demand, tipo, active_weeks, dist, required, peak_frentes, weekly_counts=counts, profile=profile
    )


def _get_active_weeks(sa) -> list:
    """Returns sorted list of weeks with positive num_equipes from scheduled activity."""
    dist = getattr(sa, "distribuicao_semanal", None) or {}
    return sorted(
        [
            w
            for w, d in dist.items()
            if _integral_front_count(getattr(d, "num_equipes", 0), str(w)) > 0
        ],
        key=_week_idx,
    )


def _process_item_tipo_map(
    iid: str,
    tipo_map: dict,
    equipe_map: dict,
    pool: dict,
    sched_lookup: dict,
    tipo_items: dict,
    tipo_week_demand: dict,
    validacoes: list,
    profiles_by_type: dict | None = None,
) -> None:
    """Processes one iid from item_tipo_map, appending to tipo_items/tipo_week_demand."""
    eq = equipe_map.get(iid)
    sa = sched_lookup.get(iid)
    if not eq or not sa:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-POOL-CONTRATO-01",
                status="INFO",
                mensagem=(
                    f"Item '{iid}' tem required_resources mas sem equipe ou schedule — fica fora do contrato de pool."
                ),
            )
        )
        return
    active_weeks = _get_active_weeks(sa)
    if not active_weeks:
        return
    dist = getattr(sa, "distribuicao_semanal", None) or {}
    # Peak is a count of the activity's actual physical fronts, NOT the
    # dimensionally invalid sum of heterogeneous resource-type quantities.
    peak_frentes = max(
        _integral_front_count(getattr(dist[w], "num_equipes", 0), f"{iid}/{w}")
        for w in active_weeks
    )
    # Validate ALL eligible typed resource counts before writing ANY pool
    # entry: a malformed shared resource cannot leave a half-built contract.
    eligible = {tipo: required for tipo, required in tipo_map.items() if tipo in pool}
    profiles = profiles_by_type or {}
    counts_by_type = {
        tipo: {
            w: _demand_from_team_profile(
                required, peak_frentes, getattr(dist[w], "num_equipes", 0), tipo, profiles.get(tipo)
            )
            for w in active_weeks
        }
        for tipo, required in eligible.items()
    }
    for tipo, required in eligible.items():
        _add_tipo_item_demand(
            tipo,
            iid,
            required,
            peak_frentes,
            active_weeks,
            dist,
            tipo_items,
            tipo_week_demand,
            weekly_counts=counts_by_type[tipo],
            profile=profiles.get(tipo),
        )


def _collect_tipo_items_and_demands(
    item_tipo_map: dict,
    equipe_map: dict,
    pool: dict,
    sched_lookup: dict,
    validacoes: list,
    resource_profiles: dict | None = None,
) -> tuple[dict, dict]:
    """Itera items e constrói tipo_items / tipo_week_demand."""
    tipo_items: dict[str, list[dict]] = {}
    tipo_week_demand: dict[str, dict[str, int]] = {}
    for iid, tipo_map in item_tipo_map.items():
        _process_item_tipo_map(
            iid,
            tipo_map,
            equipe_map,
            pool,
            sched_lookup,
            tipo_items,
            tipo_week_demand,
            validacoes,
            (resource_profiles or {}).get(iid),
        )
    return tipo_items, tipo_week_demand

