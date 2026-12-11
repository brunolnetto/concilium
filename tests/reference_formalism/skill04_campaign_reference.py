"""Independent oracle for N47 (#234): no money-driven campaign analysis in Skill 04.

Written from N47 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-skill04-campaign/1"

HEADER = ["Instancia", "Tipo Recurso", "Sem. Entrada", "Sem. Saida", "Sem. Ativas", "Sem. Standby", "Atividades"]
DROPPED_CANONICAL_KEY = "analise_campanhas"
REMOVED_CODE = "VAL-CAMP-01"
REMOVED_NAMES = (
    "CampanhaEquipamentoBuilder",
    "RegimePermanencia",
    "InstanciaEquipamento",
    "AlocacaoInstancia",
    "CampanhaEquipamento",
    "AnaliseFrequenciaCampanhas",
)


class Skill04CampaignError(ValueError):
    """Input outside the N47 contract."""


def sheet(instances: list[dict[str, Any]]) -> dict[str, Any]:
    """N47.3: the CAMPANHA.FROTA rows from the Skill 05 pool instances."""
    if not instances:
        return {"available": False, "header": [], "rows": []}
    for inst in instances:
        if inst.get("semanas_ativas", 0) < 0 or inst.get("semanas_standby", 0) < 0:
            raise Skill04CampaignError(f"{inst.get('instancia_id')!r}: week counts must be >= 0")
    rows = [
        [
            inst["instancia_id"],
            inst["tipo_id"],
            inst.get("semana_mobilizacao") or inst["semana_entrada"],
            inst.get("semana_desmobilizacao") or inst["semana_saida"],
            inst.get("semanas_ativas", 0),
            inst.get("semanas_standby", 0),
            " | ".join(inst.get("atividades_cobertas", [])),
        ]
        for inst in sorted(instances, key=lambda i: (str(i["tipo_id"]), int(i["numero"])))
    ]
    return {"available": True, "header": list(HEADER), "rows": rows}


def read(persisted: dict[str, Any]) -> dict[str, Any]:
    """N47.2: an old canonical reads without analise_campanhas."""
    return {k: v for k, v in persisted.items() if k != DROPPED_CANONICAL_KEY}


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "sheet":
        return sheet(case["instances"])
    if kind == "read":
        return read(case["persisted"])
    raise Skill04CampaignError(f"unknown case kind {kind!r}")
