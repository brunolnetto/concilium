"""Independent oracle for P23 N52 (#234): resource types and pools without float money.

Written from the clause text only; stdlib only, nothing imported from ``concilium``.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-resource-type-money/1"
DROPPED = {"TipoRecurso": frozenset({"custo_unitario_dia"}), "RecursoPool": frozenset({"custo_aquisicao_total"})}


class ResourceTypeMoneyError(ValueError):
    """Input outside the N52 contract."""


def read(model: str, persisted: dict[str, Any]) -> dict[str, Any]:
    """N52.1: the persisted record without the dropped field; nothing converted."""
    if model not in DROPPED:
        raise ResourceTypeMoneyError(f"model {model!r} is outside the N52.1 table")
    return {k: v for k, v in persisted.items() if k not in DROPPED[model]}


def declared_type(spec: dict[str, Any]) -> dict[str, Any]:
    """N52.2: a Skill 03 type from its declaration; any cost in the input is ignored."""
    tipo_id = spec.get("id") or spec.get("tipo") or spec.get("tipo_id")
    if not tipo_id:
        raise ResourceTypeMoneyError("a declared type needs id, tipo or tipo_id")
    return {
        "id": tipo_id,
        "nome": spec.get("nome", tipo_id),
        "categoria": spec.get("categoria", "EQUIPAMENTO"),
        "especificacoes": spec.get("especificacoes", {}),
        "proveniencia": "CONFIGURADO",
    }


def mcp_types(case: dict[str, Any]) -> dict[str, Any]:
    """N52.3: derived Skill 03 inputs: id, name (description or id) and category; pools by max quantity."""
    insumos = case["insumos"]
    tipos, pool = [], []
    groups = (("EQUIP-", "EQUIPAMENTO", case["equip_max"]), ("FUNC-", "EQUIPE", case["func_max"]))
    for prefix, categoria, maxima in groups:
        for tipo_id, qtd in maxima.items():
            raw = tipo_id.removeprefix(prefix)
            nome = (insumos.get(raw) or {}).get("descricao", raw)
            tipos.append({"id": tipo_id, "nome": nome, "categoria": categoria})
            pool.append({"tipo_id": tipo_id, "quantidade_total": qtd})
    return {"tipos_recurso": tipos, "pool_inicial": pool}


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "read_record":
        return read(case["model"], case["persisted"])
    if kind == "declared_type":
        return declared_type(case["spec"])
    if kind == "mcp_types":
        return mcp_types(case)
    raise ResourceTypeMoneyError(f"unknown case kind {kind!r}")
