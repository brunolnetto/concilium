"""Integridade física das composições do catálogo (P23 N56, #315).

O calculador de PU em ponto flutuante (`pu_calculator`) saiu. Dele ficam só as
checagens que não dependem de preço:

- **referências**: cada função (`funcao_id`), equipamento (`equip_id`) e material
  (`insumo_id`/`material_id`/`codigo`) da equipe padrão existe como insumo;
- **composição**: quantas produções têm equipe (funções ou equipamentos);
- **produção horária**: produções com composição e sem `producao_horaria` positiva.

Nada aqui lê `preco_unitario`, encargos ou diesel.
"""

from __future__ import annotations

from typing import Any


def _equipe(producao: dict[str, Any]) -> dict[str, Any]:
    return producao.get("composicao_padrao_equipe") or producao.get("equipe") or {}


def _material_id(mat: dict[str, Any]) -> str:
    return mat.get("insumo_id") or mat.get("material_id") or mat.get("codigo") or ""


def referencias_faltantes(producao: dict[str, Any], insumo_ids: set[str]) -> list[str]:
    """Ids da equipe padrão de *producao* ausentes de *insumo_ids* (funções → equipamentos → materiais).

    Funções e equipamentos sem id contam como faltantes (``""``); materiais sem id são ignorados.
    """
    equipe = _equipe(producao)
    faltantes = [
        f.get("funcao_id", "") for f in equipe.get("funcoes") or [] if f.get("funcao_id", "") not in insumo_ids
    ]
    faltantes += [
        e.get("equip_id", "") for e in equipe.get("equipamentos") or [] if e.get("equip_id", "") not in insumo_ids
    ]
    faltantes += [
        mid for mid in (_material_id(m) for m in equipe.get("materiais") or []) if mid and mid not in insumo_ids
    ]
    return faltantes


def verificar_composicao(producoes: list[dict[str, Any]], insumos: list[dict[str, Any]]) -> dict[str, Any]:
    """Checa referências e produção horária de toda produção com equipe padrão.

    Returns:
        ok, total_producoes, com_composicao, sem_producao_horaria (ids),
        referencias_faltantes ([{producao_id, faltantes}]).
    """
    insumo_ids = {ins["codigo"] for ins in insumos if ins.get("codigo")}
    com_composicao = 0
    sem_valor: list[str] = []
    refs: list[dict[str, Any]] = []
    for prod in producoes:
        equipe = _equipe(prod)
        if not (equipe.get("funcoes") or equipe.get("equipamentos")):
            continue
        com_composicao += 1
        producao_id = prod.get("id") or prod.get("codigo") or "?"
        faltantes = referencias_faltantes(prod, insumo_ids)
        if faltantes:
            refs.append({"producao_id": producao_id, "faltantes": faltantes})
        if not float(prod.get("producao_horaria") or 0):
            sem_valor.append(producao_id)
    return {
        "ok": not refs and not sem_valor,
        "total_producoes": len(producoes),
        "com_composicao": com_composicao,
        "sem_producao_horaria": sem_valor,
        "referencias_faltantes": refs,
    }
