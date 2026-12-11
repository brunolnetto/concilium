"""Independent oracle for P23 N54 (#234, D11): no dead money inputs.

Written from the clause text only; stdlib only, nothing imported from ``concilium``.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-dead-money-inputs/1"
DEAD_SKILL05_INPUTS = frozenset({"preco_diesel", "percentual_encargos", "percentual_encargos_mensalista"})
DEAD_FIXTURE_KEYS = frozenset({"custo_unitario_dia"})


class DeadMoneyInputsError(ValueError):
    """Input outside the N54 contract."""


def skill05_optional(declared: list[str]) -> list[str]:
    """N54.1: the contract's optional inputs without the dead money inputs."""
    return [name for name in declared if name not in DEAD_SKILL05_INPUTS]


def skill05_defaults(inputs: dict[str, Any]) -> dict[str, Any]:
    """N54.2: the runtime adds no percentual_encargos* key; explicit inputs are untouched."""
    return dict(inputs)


def fixture_keys(document: Any) -> list[str]:
    """N54.3: dead keys found anywhere in a fixture document (must be empty)."""
    found: list[str] = []
    if isinstance(document, dict):
        for key, value in document.items():
            if key in DEAD_FIXTURE_KEYS:
                found.append(key)
            found.extend(fixture_keys(value))
    elif isinstance(document, list):
        for value in document:
            found.extend(fixture_keys(value))
    return found


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "skill05_optional":
        return skill05_optional(case["declared"])
    if kind == "skill05_defaults":
        return skill05_defaults(case["inputs"])
    if kind == "fixture_keys":
        return fixture_keys(case["document"])
    raise DeadMoneyInputsError(f"unknown case kind {kind!r}")
