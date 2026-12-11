"""Independent oracle for P23 N57 (#288): consumables on the exact scope Q, weekly split for timing.

Written from the clause text only; stdlib only, nothing imported from ``concilium``.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

VERSION = "formalism-exact-scope-consumption/1"


class ExactScopeError(ValueError):
    """Input outside the N57 contract (fail closed)."""


def _dec(text: str) -> Fraction:
    value = Fraction(text)
    if value < 0:
        raise ExactScopeError("negative quantity")
    return value


def consumption(case: dict[str, Any]) -> dict[str, Any]:
    scope = _dec(case["scope"])
    weeks = [(w, _dec(q)) for w, q in case["weeks"]]
    total = sum((q for _, q in weeks), Fraction(0))
    if abs(total - scope) > min(Fraction(1, 10**6), scope / 10**9):
        raise ExactScopeError("weekly split does not close the scope")
    coef, price = Fraction(case["coef"]), Fraction(case["price"])
    delivered = {w: scope * q / total for w, q in weeks if q}
    return {
        "delivered": {w: str(v) for w, v in delivered.items()},
        "delivered_total": str(sum(delivered.values(), Fraction(0))),
        "consumed": {w: str(coef * v) for w, v in delivered.items()},
        "cost": str(scope * coef * price),
    }


def evaluate(case: dict[str, Any]) -> Any:
    if case.get("kind") != "exact_scope_consumption":
        raise ExactScopeError(f"unknown case kind {case.get('kind')!r}")
    return consumption(case)
