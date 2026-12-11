"""Independent oracle for P23 N49 (#234): direct teams without float money.

Written from the clause text only; stdlib only, nothing imported from ``concilium``.
"""

from __future__ import annotations

import math
from typing import Any

VERSION = "formalism-team-money/1"
SPM = 365.25 / 7 / 12  # N49.2: weeks per month

# N49.1: model -> fields dropped on read (never converted).
DROPPED: dict[str, frozenset[str]] = {
    "EquipeDireta": frozenset({
        "custo_mao_obra_mensal", "custo_encargos_mensal", "custo_equipamentos_mensal",
        "custo_combustivel_total_mensal", "custo_material_mensal", "custo_fixo_mensal",
        "custo_locacao_mensal", "custo_manutencao_mensal", "custo_total", "custo_operacional_agregado",
        "custo_mob_desmob", "custo_mobilizacao_mensal", "custo_desmobilizacao_mensal",
    }),
    "FuncaoEquipeDireta": frozenset({
        "salario_base", "percentual_encargos", "horas_extras_pct", "custo_mensal_unitario",
    }),
    "EquipamentoEquipeDireta": frozenset({
        "custo_mensal", "custo_combustivel_mensal", "rental_unit", "custo_manutencao_hora", "custo_mobilizacao",
        "custo_desmobilizacao", "custo_locacao_mensal", "custo_manutencao_mensal", "custo_locacao_idle_mensal",
        "custo_manutencao_idle_mensal",
    }),
}
LEADTIME_CODE = "VAL-MOB-LEADTIME-01"


class TeamMoneyError(ValueError):
    """Input outside the N49 contract."""


def _count(raw: float) -> int:
    """N49.2: nearest integer, half to even, at least 1."""
    return max(1, round(raw))


def read(model: str, persisted: dict[str, Any]) -> dict[str, Any]:
    if model not in DROPPED:
        raise TeamMoneyError(f"model {model!r} is outside the N49.1 table")
    return {k: v for k, v in persisted.items() if k not in DROPPED[model]}


def team(case: dict[str, Any]) -> dict[str, Any]:
    """N49.2 physical team for one EAP item."""
    weeks = case["weekly_fronts"]
    if any(w < 0 for w in weeks):
        raise TeamMoneyError("weekly fronts must be >= 0")
    active = sum(1 for w in weeks if w > 0)
    peak = max(weeks, default=0)
    functions = [
        {"funcao_id": f["id"], "descricao": f["descricao"], "num_pessoas": _count(f["coef"]), "papel": "direto"}
        for f in case["functions"]
        if f["in_catalog"]
    ]
    equipment = []
    for e in case["equipment"]:
        if not e["in_catalog"]:
            continue
        consumo = e.get("consumo_litros_hora") or 0.0
        equipment.append({
            "equip_id": e["id"],
            "descricao": e["descricao"],
            "num_unidades": _count(e["coef"]),
            "consumo_litros_hora": consumo if consumo > 0 else None,
            "tipo_combustivel": "Diesel S10" if consumo > 0 else None,
        })
    return {
        "num_equipes_base": max(1, math.ceil(peak - 1e-9)),
        "permanencia_meses": round(active / SPM, 2),
        "permanencia_efetiva_meses": round(active / SPM, 4),
        "funcoes": functions,
        "equipamentos": equipment,
        "missing": sorted(
            ["VAL-EQUIP-FUNCAO:" + f["id"] for f in case["functions"] if not f["in_catalog"]]
            + ["VAL-EQUIP-EQUIP:" + e["id"] for e in case["equipment"] if not e["in_catalog"]]
        ),
        "leadtime_warning": case.get("leadtime_mob_semanas") is None,
    }


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "read_record":
        return read(case["model"], case["persisted"])
    if kind == "team":
        return team(case)
    if kind == "derived_type_cost":
        # N49.5: derived FUNC-*/EQUIP-* types carry no daily cost.
        return {"custo_unitario_dia": None}
    raise TeamMoneyError(f"unknown case kind {kind!r}")
