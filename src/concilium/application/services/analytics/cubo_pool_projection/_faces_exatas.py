"""Faces monetárias do pool sobre a decomposição exata (P23 N19.4/N19.5, #232).

``custo_estado_componente`` e ``instancia_ciclo_vida`` vêm de ``build_exact_pool``;
``economia_pool`` e ``causa_custo`` não têm testemunha exata e voltam sem linhas.
Os valores exatos acompanham cada valor de exibição (``*_exato``).
"""

from __future__ import annotations

from typing import Any

from concilium.application.scheduling.exact_financial_view import display_float
from concilium.application.scheduling.exact_pool import FACES, FACES_SEM_TESTEMUNHA, pool_face

FACES_EXATAS_POOL = frozenset(FACES)
FACES_SEM_TESTEMUNHA_POOL = frozenset(FACES_SEM_TESTEMUNHA)
_ESTADOS = ("ativo", "ocioso", "mobilizacao", "desmobilizacao")

_COLUMNS: dict[str, list[dict[str, str]]] = {
    "custo_estado_componente": [
        {"id": "estado", "label": "Estado", "dtype": "str", "role": "y"},
        {"id": "componente", "label": "Categoria", "dtype": "str", "role": "x"},
        {"id": "valor_rs", "label": "Valor (R$)", "dtype": "float", "role": "value"},
        {"id": "valor_exato", "label": "Valor exato", "dtype": "str", "role": "detail"},
    ],
    "instancia_ciclo_vida": [
        {"id": "instancia_id", "label": "Instância", "dtype": "str", "role": "class"},
        {"id": "recurso", "label": "Recurso", "dtype": "str", "role": "series"},
        {"id": "semana_mob", "label": "Primeira semana", "dtype": "str", "role": "x"},
        {"id": "semana_demob", "label": "Última semana", "dtype": "str", "role": "x"},
        {"id": "prod_w", "label": "Ativas (sem)", "dtype": "int", "role": "value"},
        {"id": "idle_w", "label": "Ociosas (sem)", "dtype": "int", "role": "value"},
        *(
            {"id": f"custo_{e}", "label": f"{e.capitalize()} (R$)", "dtype": "float", "role": "value"}
            for e in _ESTADOS
        ),
        {"id": "custo_total", "label": "Total (R$)", "dtype": "float", "role": "value"},
        {"id": "custo_total_exato", "label": "Total exato", "dtype": "str", "role": "detail"},
    ],
}


def _f(value: Any) -> float:
    return display_float(value) or 0.0


def resolve_exact_pool_face(
    pool: dict[str, Any],
    face: str,
    top_n: int,
    *,
    instancia_id: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], dict[str, Any]]:
    """(columns, rows, narrativa, operator_meta) de uma face monetária do pool."""
    if face in FACES_SEM_TESTEMUNHA_POOL:
        motivo = FACES_SEM_TESTEMUNHA[face]
        return [], [], [motivo["message"]], {"status": "NOT_EVALUATED", "motivos": [dict(motivo)]}
    if pool.get("status") != "AVALIADO":
        motivos = list(pool.get("motivos") or [])
        return [], [], [m.get("message") or m.get("code", "") for m in motivos], {
            "status": "NOT_EVALUATED",
            "motivos": motivos,
        }
    linhas = pool_face(pool, face, top_n=max(1, int(top_n)), instancia=instancia_id)
    if face == "custo_estado_componente":
        rows = [
            {"estado": r["estado"], "componente": r["categoria"], "valor_rs": _f(r["valor"]), "valor_exato": r["valor"]}
            for r in linhas
        ]
        narrativa = [
            f"Custo exato do pool {pool['total_pool']} por estado: "
            + ", ".join(f"{e} {pool['por_estado'][e]}" for e in _ESTADOS)
            + " (P23 N19)."
        ]
    else:
        rows = [
            {
                "instancia_id": r["instancia"],
                "recurso": r["recurso"],
                "semana_mob": r["primeira_semana"],
                "semana_demob": r["ultima_semana"],
                "prod_w": r["semanas_ativas"],
                "idle_w": r["semanas_ociosas"],
                **{f"custo_{e}": _f(r["por_estado"][e]) for e in _ESTADOS},
                "custo_total": _f(r["total"]),
                "custo_total_exato": r["total"],
            }
            for r in linhas
        ]
        narrativa = [f"{pool['n_instancias']} instância(s) no pool; custo exato total {pool['total_pool']} (P23 N19)."]
    return _COLUMNS[face], rows, narrativa, {"status": "AVALIADO", "motivos": []}


def exact_pool_totals(pool: dict[str, Any]) -> dict[str, Any]:
    """Totais monetários do pool: exatos (com exibição) ou o estado com os motivos."""
    if pool.get("status") != "AVALIADO":
        return {"status": pool.get("status"), "motivos": list(pool.get("motivos") or [])}
    return {
        "status": "AVALIADO",
        "custo_total_pool": _f(pool["total_pool"]),
        "custo_total_pool_exato": pool["total_pool"],
        "custo_por_estado": {e: _f(v) for e, v in pool["por_estado"].items()},
        "custo_por_estado_exato": dict(pool["por_estado"]),
    }
