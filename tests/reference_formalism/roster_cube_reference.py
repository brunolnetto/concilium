"""Independent oracle for P23 N48 (#234): the real-roster cube carries no float money.

Written from the clause text only; it imports nothing from ``concilium``.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-roster-cube/1"
FACES = ("resumo_por_instancia", "resumo_por_grupo", "resumo_por_categoria", "custo_temporal")
GRANULARITIES = ("semana", "mes", "trimestre", "ano")
REASON_CODE = "ROSTER_SEM_LIVRO_EXATO"
REMOVED_MODULES = (
    "concilium.application.services.analytics.cubo_roster_real_builder",
    "concilium.domain.models.analytics.cubo_roster_real",
    "concilium.domain.services.financial.roster_custo_mo",
    "concilium.domain.services.financial.roster_custo_equipamento",
    "concilium.domain.services.financial.rh_custo_catalogo",
)


class RosterCubeError(ValueError):
    """Malformed oracle input."""


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    """Projection of one face request (N48.1): status, reasons, normalized face/granularity, echo."""
    top_n = case.get("top_n", 300)
    if isinstance(top_n, bool) or not isinstance(top_n, int):
        raise RosterCubeError("top_n must be an integer")
    face = case.get("face", "resumo_por_instancia")
    granularity = case.get("granularidade", "mes")
    return {
        "face": face if face in FACES else "resumo_por_instancia",
        "granularidade": granularity if granularity in GRANULARITIES else "mes",
        "status": "NOT_EVALUATED",
        "reason_codes": [REASON_CODE],
        "rows": [],
        "columns": [],
        "totais": None,
        "filtros_aplicados": {
            "categoria": case.get("categoria"),
            "grupo_id": case.get("grupo_id"),
            "instancia_id": case.get("instancia_id"),
            "top_n": top_n,
        },
    }
