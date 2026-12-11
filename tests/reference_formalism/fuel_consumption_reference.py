"""Independent oracle for P23 N50 (#234): physical fuel consumption without money derivation.

Written from the clause text only; stdlib only, nothing imported from ``concilium``.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-fuel-consumption/1"
REMOVED_CODES = frozenset({"VAL-EQUIP-COMB-04", "VAL-PROD-CANONICO", "VAL-PROD-INCONSISTENCIA"})


class FuelConsumptionError(ValueError):
    """Input outside the N50 contract."""


def _positive(value: Any) -> float | None:
    if value is None:
        return None
    number = float(value)
    return number if number > 0 else None


def consumption(case: dict[str, Any]) -> dict[str, Any]:
    """N50.1: first of project override, positive CPU override, positive catalog L/h; else not evaluated.

    The equipment's money decomposition and the diesel price are inputs only to show they are ignored.
    """
    project = case.get("project_override")
    if project is not None:
        value, code = float(project), "VAL-EQUIP-COMB-01"
    elif _positive(case.get("cpu_override")) is not None:
        value, code = float(case["cpu_override"]), "VAL-EQUIP-COMB-01"
    elif _positive(case.get("catalog_litros_hora")) is not None:
        value, code = float(case["catalog_litros_hora"]), "VAL-EQUIP-COMB-02"
    else:
        value, code = 0.0, "VAL-EQUIP-COMB-03"
    return {
        "consumo_litros_hora": value if value > 0 else None,
        "codigo": code,
        "status": "AVISO" if code == "VAL-EQUIP-COMB-03" else "OK",
    }


def production_record(case: dict[str, Any]) -> dict[str, Any]:
    """N50.2: the production record stays as declared; no P_canonico code is emitted."""
    return {"record": dict(case["record"]), "codes": []}


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "consumption":
        return consumption(case)
    if kind == "production_record":
        return production_record(case)
    raise FuelConsumptionError(f"unknown case kind {kind!r}")
