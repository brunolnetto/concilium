"""Independent oracle for N46 (#234): the Skill 05 pool contract carries no float money.

Written from N46 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-pool-contract-money/1"

DROPPED_CONTRACT_KEYS = (
    "custo_unit_semanal",
    "custo_total_contrato",
    "custo_mob_desmob_contrato",
    "custo_standby_total",
    "custo_mob_unit",
    "custo_demob_unit",
    "custo_idle_semanal_unit",
    "unidade_faturamento",
    "gap_max_economico",
    "custo_unit_semanal_mo",
    "custo_unit_semanal_eq",
    "custo_unit_semanal_comb",
    "custo_unit_semanal_mat",
    "rho_idle_eq",
    "custo_unit_semanal_locacao",
    "custo_unit_semanal_manutencao",
)
DROPPED_KEYS = {
    "contract": DROPPED_CONTRACT_KEYS,
    "chain": ("custo_standby",),
    "summary": ("custo_standby_total",),
    "team": ("contrato_tipo_id",),
}


class PoolContractMoneyError(ValueError):
    """Input outside the N46 contract."""


def read(model: str, persisted: dict[str, Any]) -> dict[str, Any]:
    """N46.1: an old persisted object reads without the dropped money fields."""
    if model not in DROPPED_KEYS:
        raise PoolContractMoneyError(f"unknown model {model!r}")
    return {k: v for k, v in persisted.items() if k not in DROPPED_KEYS[model]}


def contract(items: list[dict[str, Any]], capacity: int) -> dict[str, Any]:
    """N46.2: the physical contract of one type, without a P16 tariff.

    Each item is {"id", "required", "start", "end"} with weeks start..end-1 active.
    """
    if not items:
        raise PoolContractMoneyError("a contract needs at least one item")
    demand: dict[int, int] = {}
    for it in items:
        if it["required"] < 1 or it["end"] <= it["start"]:
            raise PoolContractMoneyError(f"item {it.get('id')!r} needs required >= 1 and end > start")
        for w in range(it["start"], it["end"]):
            demand[w] = demand.get(w, 0) + it["required"]
    first, last = min(demand), max(demand)
    stretches = 0
    coverage_end = None
    for it in sorted(items, key=lambda x: (x["start"], x["end"])):
        if coverage_end is None or it["start"] > coverage_end:
            stretches += 1
            coverage_end = it["end"]
        else:
            coverage_end = max(coverage_end, it["end"])
    return {
        "quantidade_contratada": min(max(demand.values()), capacity),
        "semanas_contrato": last - first + 1,
        "r_naive": sum(it["required"] for it in items),
        "n_cadeias": stretches,
        "items_cobertos": [it["id"] for it in items],
        "demanda_fisica_semanal": {str(w): demand[w] for w in sorted(demand)},
    }


def team_after_pool(team_money: dict[str, float]) -> dict[str, float]:
    """N46.3: the pool contract leaves the team's legacy money untouched."""
    return dict(team_money)


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "read":
        return read(case["model"], case["persisted"])
    if kind == "contract":
        return contract(case["items"], case["capacity"])
    if kind == "team":
        return team_after_pool(case["team_money"])
    raise PoolContractMoneyError(f"unknown case kind {kind!r}")
