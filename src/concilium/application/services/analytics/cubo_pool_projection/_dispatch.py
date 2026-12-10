"""Projeções (faces) do Cubo de Pool Instancial — ADR-086 Fases 3-4.

Contrato de projeção, filtros/slicing e resolve_cubo_pool_projection.
"""

from __future__ import annotations

from typing import Any

from concilium.application.scheduling.exact_pool import build_exact_pool
from concilium.domain.services.analytics.cubo_pool_builder import CuboPoolInstancialBuilder

from ._faces_causais import _face_cadeia_perpetuacao
from ._faces_exatas import (
    FACES_EXATAS_POOL,
    FACES_SEM_TESTEMUNHA_POOL,
    exact_pool_totals,
    resolve_exact_pool_face,
)
from ._faces_fisicas import _face_atividade_instancia, _face_utilizacao_temporal
from ._shared import _FACES, _GRANULARIDADES, _GRANULARIDADES_VALIDAS


def cubo_pool_projection_contract() -> dict:
    """Contrato navegável: faces disponíveis × granularidades × naturezas (ADR-086 D6.1)."""
    return {
        "version": "adr086-v1",
        "faces": {
            name: {
                "label": m["label"],
                "natureza": m["natureza"],
                "unit_type": m["unit_type"],
                "chart_hint": m["chart_hint"],
            }
            for name, m in _FACES.items()
        },
        "granularidades": _GRANULARIDADES,
        "naturezas": ["fisica", "causal", "estrutural"],
        "default_face": "instancia_ciclo_vida",
        "default_granularidade": "mes",
    }


def _slice_cubo_por_filtros(cubo, face: str, atividade_id: str | None, instancia_id: str | None):
    """Aplica filtros opcionais de atividade/instância via slice do cubo."""
    if not (atividade_id or instancia_id):
        return cubo
    tipo = inst_num = None
    if instancia_id and "-" in instancia_id:
        tipo, _, num = instancia_id.rpartition("-")
        inst_num = int(num) if num.isdigit() else None
    return cubo.slice(
        atividade_id=atividade_id if face in ("atividade_instancia",) else None,
        tipo_id=tipo,
        instancia_numero=inst_num,
    )


def _truncar_rows_projection(
    rows: list,
    narrativa: list,
    operator_meta: dict,
    top_n: int,
) -> tuple[list, list, dict]:
    truncado = len(rows) > top_n
    if truncado:
        operator_meta = {**operator_meta, "truncado": True, "linhas_totais": len(rows)}
        narrativa = [*narrativa, f"⚠ Exibindo {top_n} de {len(rows)} linhas (truncado)."]
        rows = rows[:top_n]
    return rows, narrativa, operator_meta


def resolve_cubo_pool_projection(
    canonical_in: Any,
    *,
    face: str = "instancia_ciclo_vida",
    granularidade: str = "mes",
    top_n: int = 300,
    atividade_id: str | None = None,
    instancia_id: str | None = None,
    gerado_em: str = "",
) -> dict:
    """Resolve uma face do cubo de pool. Retorna o contrato de projeção (ADR-086 D4/D5).

    #232 (P23 N19): os valores monetários vêm da decomposição exata do pool
    (``build_exact_pool``); ``economia_pool`` e ``causa_custo`` não têm testemunha exata e
    voltam sem linhas. O cubo de pool legado só fornece as contagens físicas.
    """
    if face not in _FACES:
        face = "instancia_ciclo_vida"
    meta = _FACES[face]
    granularidade_valida = _GRANULARIDADES_VALIDAS.get(granularidade, "mes")

    pool = build_exact_pool(canonical_in)
    cubo = CuboPoolInstancialBuilder().build(canonical_in, gerado_em=gerado_em)
    contratos = list(getattr(canonical_in, "contratos_recurso", None) or [])
    cadeias = list(getattr(canonical_in, "cadeias_perpetuacao", None) or [])

    if face in FACES_EXATAS_POOL or face in FACES_SEM_TESTEMUNHA_POOL:
        columns, rows, narrativa, operator_meta = resolve_exact_pool_face(
            pool, face, top_n, instancia_id=instancia_id
        )
    else:
        cubo = _slice_cubo_por_filtros(cubo, face, atividade_id, instancia_id)
        dispatch = {
            "utilizacao_temporal": _face_utilizacao_temporal,
            "atividade_instancia": _face_atividade_instancia,
            "cadeia_perpetuacao": _face_cadeia_perpetuacao,
        }
        columns, rows, narrativa, operator_meta = dispatch[face](
            cubo,
            contratos,
            cadeias,
            granularidade=granularidade_valida,
            atividade_id=atividade_id,
            top_n=top_n,
        )
        operator_meta = {**operator_meta, "status": "AVALIADO"}

    rows, narrativa, operator_meta = _truncar_rows_projection(rows, narrativa, operator_meta, top_n)

    # Coerência do pool exato (N19.3) no lugar das invariantes legadas em ponto flutuante.
    violacoes = [m for m in pool.get("motivos") or [] if m.get("code") == "POOL_INCOERENTE"]

    return {
        "version": "adr086-v1",
        "face": face,
        "natureza": meta["natureza"],
        "granularidade": granularidade_valida,
        "unit_type": meta["unit_type"],
        "chart_hint": meta["chart_hint"],
        "columns": columns,
        "rows": rows,
        "narrativa": narrativa,
        "operator_meta": operator_meta,
        "status": operator_meta["status"],
        "motivos": operator_meta.get("motivos", []),
        "totais": {**exact_pool_totals(pool), "semanas_por_estado": cubo.semanas_por_estado()},
        "invariantes_ok": not violacoes,
        "invariantes_violacoes": violacoes,
        "filtros_aplicados": {"atividade_id": atividade_id, "instancia_id": instancia_id, "top_n": top_n},
    }


