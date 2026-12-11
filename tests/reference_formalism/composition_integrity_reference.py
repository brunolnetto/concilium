"""Independent oracle for P23 N56 (#315): physical integrity of catalog compositions, no PU.

Written from the clause text only; stdlib only, nothing imported from ``concilium``.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-composition-integrity/1"


class CompositionIntegrityError(ValueError):
    """Input outside the N56 contract."""


def _positive(value: Any) -> bool:
    try:
        return float(value or 0) > 0
    except (TypeError, ValueError) as exc:
        raise CompositionIntegrityError(f"producao_horaria not numeric: {value!r}") from exc


def check(producoes: list[dict[str, Any]], insumos: list[dict[str, Any]]) -> dict[str, Any]:
    known = {i["codigo"] for i in insumos if i.get("codigo")}
    with_team = 0
    missing_rate: list[str] = []
    missing_refs: list[dict[str, Any]] = []
    for prod in producoes:
        team = prod.get("composicao_padrao_equipe") or prod.get("equipe") or {}
        roles, machines = team.get("funcoes") or [], team.get("equipamentos") or []
        if not roles and not machines:
            continue
        with_team += 1
        pid = prod.get("id") or prod.get("codigo") or "?"
        refs: list[str] = []
        for role in roles:
            rid = role.get("funcao_id", "")
            if rid not in known:
                refs.append(rid)
        for machine in machines:
            mid = machine.get("equip_id", "")
            if mid not in known:
                refs.append(mid)
        for material in team.get("materiais") or []:
            iid = material.get("insumo_id") or material.get("material_id") or material.get("codigo") or ""
            if iid and iid not in known:
                refs.append(iid)
        if refs:
            missing_refs.append({"producao_id": pid, "faltantes": refs})
        if not _positive(prod.get("producao_horaria")):
            missing_rate.append(pid)
    return {
        "ok": not missing_refs and not missing_rate,
        "total_producoes": len(producoes),
        "com_composicao": with_team,
        "sem_producao_horaria": missing_rate,
        "referencias_faltantes": missing_refs,
    }


def evaluate(case: dict[str, Any]) -> Any:
    if case.get("kind") != "composition_integrity":
        raise CompositionIntegrityError(f"unknown case kind {case.get('kind')!r}")
    return check(case["producoes"], case["insumos"])
