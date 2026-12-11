"""Independent oracle for N40 (#234): no idle bridge without a declared P16 tariff.

Written from N40 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
Weeks are integer indices.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-p16-no-tariff/1"


class NoTariffError(ValueError):
    """Input outside the N40 contract."""


def chains(items: list[dict[str, Any]]) -> dict[str, Any]:
    """N40.1: items ``{id, start, end}`` (end exclusive) -> runs = chains, plus the warning."""
    if not items:
        return {"chains": [], "warning": False}
    ordered = sorted(items, key=lambda it: (it["start"], it["end"]))
    runs: list[list[str]] = [[ordered[0]["id"]]]
    cover = ordered[0]["end"]
    for it in ordered[1:]:
        if it["start"] <= cover:  # overlaps or touches: same run
            runs[-1].append(it["id"])
            cover = max(cover, it["end"])
        else:
            runs.append([it["id"]])
            cover = it["end"]
    return {"chains": runs, "warning": len(runs) > 1}


def lifecycle(active: list[int], contract_start: int, contract_end: int) -> dict[str, Any]:
    """N40.2: physical lifecycle of one instance from its active weeks."""
    if contract_end < contract_start:
        raise NoTariffError("contract ends before it starts")
    if not active:
        return {"mob": None, "demob": None, "off": 0, "early_demob": False, "idle_segments": 0}
    weeks = sorted(set(active))
    if weeks[0] < contract_start or weeks[-1] > contract_end:
        raise NoTariffError("active week outside the contract")
    internal = sum(b - a - 1 for a, b in zip(weeks, weeks[1:], strict=False))
    early = contract_end > weeks[-1]
    return {
        "mob": weeks[0],
        "demob": weeks[-1] if early else contract_end,
        "off": (weeks[0] - contract_start) + (contract_end - weeks[-1]) + internal,
        "early_demob": early,
        "idle_segments": 0,
    }


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "chains":
        return chains(case["items"])
    if kind == "lifecycle":
        return lifecycle(case["active"], case["contract_start"], case["contract_end"])
    raise NoTariffError(f"unknown case kind {kind!r}")
