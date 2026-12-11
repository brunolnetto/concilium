"""Independent oracle: the Skill05 idle-versus-release rule on the declared P16 tariff (N35).

Written from N35.1 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code.
Stdlib only.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

VERSION = "formalism-p16-idle-rule/1"


class IdleRuleError(ValueError):
    """Input outside the N35 contract."""


def _money(tariff: dict[str, Any], name: str) -> Fraction:
    raw = tariff.get(name)
    if not isinstance(raw, str):
        raise IdleRuleError(f"{name} must be an exact decimal string")
    value = Fraction(raw)
    if value < 0:
        raise IdleRuleError(f"{name} must be nonnegative")
    return value


def _weeks(tariff: dict[str, Any], name: str) -> int:
    raw = tariff.get(name)
    if type(raw) is not int or raw < 0:
        raise IdleRuleError(f"{name} must be a nonnegative integer")
    return raw


def keep_idle(tariff: dict[str, Any], gap: int) -> dict[str, Any]:
    """N35.1: keep the unit idle through a gap of ``gap`` weeks?"""
    if type(gap) is not int or gap < 1:
        raise IdleRuleError("gap must be a positive integer")
    cap = min(_weeks(tariff, "max_idle_gap"), _weeks(tariff, "gap_max_viavel"))
    standby = gap * _money(tariff, "idle_week")
    movement = _money(tariff, "mobilize") + _money(tariff, "demobilize")
    return {
        "cap": cap,
        "standby": str(standby),
        "movement": str(movement),
        "keep": gap <= cap and standby <= movement,
    }


def evaluate(case: dict[str, Any]) -> Any:
    if case.get("kind") != "keep_idle":
        raise IdleRuleError(f"unknown case kind {case.get('kind')!r}")
    return keep_idle(case["tariff"], case["gap"])
