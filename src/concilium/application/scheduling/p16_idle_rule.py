"""P23 N35: the Skill05 idle-versus-release rule on the declared exact P16 tariff.

Owner decision (#234, option A): for a resource type with a declared exact P16 tariff, the
legacy perpetuation chains (ADR-073) and the per-instance lifecycle (ADR-085) keep a unit idle
through a gap of ``k`` weeks iff

    k <= min(max_idle_gap, gap_max_viavel)   and   k * idle_week <= mobilize + demobilize

(ties keep the unit; the same cap the P16 witness applies). No float team money enters the
decision. Pure and exact.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from fractions import Fraction


def _rate(tariff: Mapping[str, object], name: str) -> Fraction:
    raw = tariff.get(name)
    if not isinstance(raw, str):
        raise ValueError(f"P16 tariff {name} must be an exact decimal string")
    value = Fraction(raw)
    if value < 0:
        raise ValueError(f"P16 tariff {name} must be nonnegative")
    return value


def _gap(tariff: Mapping[str, object], name: str) -> int:
    raw = tariff.get(name)
    if type(raw) is not int or raw < 0:
        raise ValueError(f"P16 tariff {name} must be a nonnegative integer")
    return raw


def limite_ociosidade(tariff: Mapping[str, object]) -> int:
    """N35.1: the hard cap on a kept-idle gap, min(max_idle_gap, gap_max_viavel)."""
    return min(_gap(tariff, "max_idle_gap"), _gap(tariff, "gap_max_viavel"))


def regra_ociosidade(tariff: Mapping[str, object]) -> Callable[[int], bool]:
    """N35.1: ``manter(k)`` — keep the unit idle through a gap of ``k`` weeks."""
    idle = _rate(tariff, "idle_week")
    movement = _rate(tariff, "mobilize") + _rate(tariff, "demobilize")
    cap = limite_ociosidade(tariff)

    def manter(gap: int) -> bool:
        if type(gap) is not int or gap < 1:
            raise ValueError("idle gap must be a positive integer number of weeks")
        return gap <= cap and gap * idle <= movement

    return manter
