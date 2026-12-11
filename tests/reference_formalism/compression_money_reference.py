"""Independent oracle for N37 (#234): schedule-compression money on the declared P16 tariff.

Written from N37 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

VERSION = "formalism-compression-money/1"
IOTA = Fraction(1, 5)


class CompressionMoneyError(ValueError):
    """Input outside the N37 contract."""


def _rate(tariff: dict[str, Any], name: str) -> Fraction:
    raw = tariff.get(name)
    if not isinstance(raw, str):
        raise CompressionMoneyError(f"{name} must be an exact decimal string")
    value = Fraction(raw)
    if value < 0:
        raise CompressionMoneyError(f"{name} must be nonnegative")
    return value


def weekly_cost(price: str, makespan: int) -> str | None:
    """N37.1: C = price / makespan; None when it is not produced."""
    p = Fraction(price)
    if p <= 0 or makespan <= 0:
        return None
    return str(p / makespan)


def k_money(tariff: dict[str, Any] | None, n: int, k: int, d_new: int, delta: int, weekly: str) -> dict[str, Any]:
    """N37.2/N37.3/N37.4: the money and viability of one factor k."""
    if tariff is None:
        return {"status": "NOT_EVALUATED", "viable": False}
    extra = n * (k - 1) * (_rate(tariff, "mobilize") + _rate(tariff, "demobilize")
                           + _rate(tariff, "idle_week") * d_new * IOTA)
    saving = delta * Fraction(weekly)
    if extra > 0:
        roi: str | None = str(saving / extra) if delta > 0 else "0"
        infinite = False
    else:
        roi, infinite = None, delta > 0
    viable = delta > 0 and (infinite or (roi is not None and Fraction(roi) > 1))
    return {"status": "AVALIADO", "custo_extra": str(extra), "poupanca": str(saving), "roi": roi,
            "roi_infinito": infinite, "viable": viable}


def best_k(options: list[dict[str, Any]]) -> int | None:
    """N37.4: highest ROI among viable factors (infinite first); ties -> smallest k."""
    viable = [o for o in options if o["viable"]]
    if not viable:
        return None
    def key(o: dict[str, Any]) -> tuple[int, Fraction, int]:
        return (1 if o["roi_infinito"] else 0, Fraction(o["roi"]) if o["roi"] is not None else Fraction(0), -o["k"])
    return max(viable, key=key)["k"]


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "weekly_cost":
        return weekly_cost(case["price"], case["makespan"])
    if kind == "k_money":
        return k_money(case["tariff"], case["n"], case["k"], case["d_new"], case["delta"], case["weekly"])
    if kind == "best_k":
        return best_k(case["options"])
    raise CompressionMoneyError(f"unknown case kind {kind!r}")
