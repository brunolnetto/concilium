"""Independent oracle for N42 (#234): the MO roster does not rewrite the pool contract.

Written from N42 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-roster-contract/1"


class RosterContractError(ValueError):
    """Input outside the N42 contract."""


def contract_after_roster(contract: dict[str, Any], roster: list[dict[str, Any]] | None) -> dict[str, Any]:
    """N42.1: the contract is returned field by field unchanged, whatever the roster."""
    if not isinstance(contract, dict):
        raise RosterContractError("contract must be an object")
    return dict(contract)


def coverage(roster: list[dict[str, Any]], funcao_id: str, needed: int) -> bool:
    """N42.2: distinct individuals of the function >= needed."""
    if needed < 0:
        raise RosterContractError("needed headcount must be non-negative")
    return len({m["individuo_id"] for m in roster if m["funcao_id"] == funcao_id}) >= needed


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "contract":
        return contract_after_roster(case["contract"], case.get("roster"))
    if kind == "coverage":
        return coverage(case["roster"], case["funcao_id"], case["needed"])
    raise RosterContractError(f"unknown case kind {kind!r}")
