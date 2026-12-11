"""Independent oracle for N39 (#234): no instance money nor causal partition in Skill 05.

Written from N39 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-instance-money/1"

INSTANCE_MONEY = (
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
)
CONTRACT_DROPPED = ("particao_por_item",)


class InstanceMoneyError(ValueError):
    """Input outside the N39 contract."""


def read_instance(persisted: dict[str, Any]) -> dict[str, Any]:
    """N39.1: a persisted instance keeps every key except the instance money."""
    return {k: v for k, v in persisted.items() if k not in INSTANCE_MONEY}


def read_contract(persisted: dict[str, Any]) -> dict[str, Any]:
    """N39.2: a persisted contract keeps every key except the causal partition."""
    return {k: v for k, v in persisted.items() if k not in CONTRACT_DROPPED}


def assignment(contracts: list[dict[str, Any]]) -> dict[str, list]:
    """N39.3: per item, the sum of its contract shares and the type of the largest share.

    Each contract is ``{"tipo_id", "custo_total", "machine_weeks": {item: mw}}``; an item's
    share is ``round(custo_total * round(mw / total_mw, 6), 2)``. In contract order, the item's
    type becomes the contract's when its share is >= the sum accumulated so far.
    """
    out: dict[str, list] = {}
    for contract in contracts:
        mws = contract["machine_weeks"]
        if not mws:
            raise InstanceMoneyError("contract without items")
        total = sum(mws.values()) or 1
        for item, mw in mws.items():
            share = round(contract["custo_total"] * round(mw / total, 6), 2)
            prev_sum, prev_tipo = out.get(item, [0.0, contract["tipo_id"]])
            tipo = contract["tipo_id"] if share >= prev_sum else prev_tipo
            out[item] = [round(prev_sum + share, 2), tipo]
    return out


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "read_instance":
        return read_instance(case["persisted"])
    if kind == "read_contract":
        return read_contract(case["persisted"])
    if kind == "assignment":
        return assignment(case["contracts"])
    raise InstanceMoneyError(f"unknown case kind {kind!r}")
