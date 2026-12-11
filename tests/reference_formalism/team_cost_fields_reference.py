"""Independent oracle: float team-cost fields dropped on read (N34, #234).

Written from the N34.1 table of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production
code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-team-cost-fields/1"


class TeamCostFieldsError(ValueError):
    """Input outside the N34 contract."""


# N34.1: model -> fields dropped on read (never converted).
DROPPED: dict[str, frozenset[str]] = {
    "EquipeDireta": frozenset({
        "custo_inst_mo", "custo_inst_eq", "custo_inst_comb", "custo_inst_mat", "custo_inst_mob_demob",
        "gamma_mao_obra_catalogo", "gamma_equipamentos_catalogo", "gamma_material_catalogo",
        "gamma_combustivel_catalogo", "custo_ocioso_equipamentos", "custo_operacao_mensal",
        "custo_total_autonomo", "fracao_atribuicao", "custo_reconciliado_planejamento",
    }),
    "FuncaoEquipeDireta": frozenset({"custo_encargos_mensal_unitario"}),
    "CustoParticionadoItem": frozenset({
        "custo_inst_mo", "custo_inst_eq", "custo_inst_comb", "custo_inst_mat",
    }),
    "EquipamentoEquipeDireta": frozenset({"custo_mensal_total"}),
    "CanonicalModel": frozenset({"custos_atividades"}),
}


def read(model: str, persisted: dict[str, Any]) -> dict[str, Any]:
    """N34.1: the persisted record with the removed fields dropped; the rest unchanged."""
    if model not in DROPPED:
        raise TeamCostFieldsError(f"model {model!r} is outside the N34.1 table")
    if not isinstance(persisted, dict):
        raise TeamCostFieldsError("persisted record must be a mapping")
    return {key: value for key, value in persisted.items() if key not in DROPPED[model]}


def evaluate(case: dict[str, Any]) -> Any:
    if case.get("kind") != "read_record":
        raise TeamCostFieldsError(f"unknown case kind {case.get('kind')!r}")
    return read(case["model"], case["persisted"])
