"""Shared projection builders for analytical cube visualizations and API payloads.

Dispatch de faces e montagem do payload.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Literal

from ._bdi_pool import FACE_UNIT_TYPES
from ._categoria_atividade_componente import _resolve_atividade_componente_rows, _resolve_categoria_componente_rows
from ._diesel import _resolve_diesel_temporal_rows
from ._indireto_shared import bucket_from_week_iso
from ._tempo_natureza_componente import _resolve_tempo_componente_rows, _resolve_tempo_natureza_rows
from ._temporal_categoria import _resolve_direto_temporal_categoria_rows, _resolve_indireto_temporal_categoria_rows

FaceGranularity = Literal["semana", "mes", "bimestre", "trimestre", "semestre", "ano"]


def _require_integral_count(value: object, field: str) -> int:
    """Reject fractional headcount/equipment counts rather than silently truncating."""
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a nonnegative integer count")
    if isinstance(value, int):
        count = value
    elif isinstance(value, float) and math.isfinite(value) and value.is_integer():
        count = int(value)
    else:
        raise ValueError(f"{field} must be a nonnegative integer count")
    if count < 0:
        raise ValueError(f"{field} must be a nonnegative integer count")
    return count


def resolve_cubo_projection_rows(
    cubo: Any,
    face: str,
    granularidade: FaceGranularity,
    top_n: int,
    canonical: Any = None,
) -> tuple[list[dict[str, Any]], list[dict[str, str]], str]:
    if face == "direto_temporal_categoria":
        return _resolve_direto_temporal_categoria_rows(cubo, canonical, granularidade, top_n)

    if face == "indireto_temporal_categoria":
        return _resolve_indireto_temporal_categoria_rows(canonical, granularidade, top_n)

    if face == "tempo_natureza":
        return _resolve_tempo_natureza_rows(canonical, granularidade, top_n)

    if face == "tempo_componente":
        return _resolve_tempo_componente_rows(cubo, canonical, granularidade, top_n)

    if face == "categoria_componente":
        return _resolve_categoria_componente_rows(cubo, canonical, top_n)

    if face == "atividade_componente":
        return _resolve_atividade_componente_rows(cubo, canonical, top_n)

    if face == "diesel_temporal":
        return _resolve_diesel_temporal_rows(cubo, granularidade, top_n)

    raise ValueError(f"Face de projeção não suportada: {face}")


def resolve_abc_curva_rows(
    canonical: Any,
    top_n: int,
    threshold_a: float,
    threshold_b: float,
) -> tuple[list[dict[str, Any]], list[dict[str, str]], str, str, dict[str, Any]]:
    """Face ``abc_curva``: a curva ABC exata (P23 N15.4), truncada em ``top_n``.

    Fora do estado ``AVALIADO`` não há linhas; ``operator_meta`` traz o estado e os motivos.
    """
    from concilium.application.scheduling.exact_abc_curve import build_exact_abc_curve
    from concilium.application.scheduling.exact_financial_view import display_float

    curva = build_exact_abc_curve(canonical, threshold_a=threshold_a, threshold_b=threshold_b, top_n=top_n)
    columns = [
        {"id": "insumo_id", "label": "Insumo", "dtype": "str", "role": "x"},
        {"id": "categoria", "label": "Categoria", "dtype": "str", "role": "series"},
        {"id": "custo_total_rs", "label": "Custo Total (R$)", "dtype": "float", "role": "value"},
        {"id": "pct_custo", "label": "% Custo", "dtype": "float", "role": "value_aux"},
        {"id": "pct_custo_acumulado", "label": "% Acumulado", "dtype": "float", "role": "line"},
        {"id": "classe_abc", "label": "Classe ABC", "dtype": "str", "role": "class"},
        {"id": "valor_exato", "label": "Valor exato", "dtype": "str", "role": "label"},
    ]
    if curva["status"] != "AVALIADO":
        meta = {"status": curva["status"], "motivos": curva["motivos"]}
        return [], columns, "bar", FACE_UNIT_TYPES["abc_curva"], meta
    rows = [
        {
            "insumo_id": item["source"],
            "categoria": item["categoria"],
            "custo_total_rs": display_float(item["valor"]),
            "pct_custo": display_float(item["participacao"]),
            "pct_custo_acumulado": display_float(item["acumulada"]),
            "classe_abc": item["classe"],
            "valor_exato": item["valor"],
            "participacao_exata": item["participacao"],
            "acumulada_exata": item["acumulada"],
        }
        for item in curva["itens"]
    ]
    operator_meta = {
        "status": "AVALIADO",
        "thresholds": curva["limiares"],
        "class_counts": {c: curva["classes"][c]["n"] for c in ("A", "B", "C")},
        "class_values": {c: curva["classes"][c]["valor"] for c in ("A", "B", "C")},
        "total_direto": curva["total_direto"],
        "n_itens": curva["n_itens"],
    }
    return rows, columns, "bar", FACE_UNIT_TYPES["abc_curva"], operator_meta


def resolve_s_curve_rows(
    canonical: Any,
    granularidade: FaceGranularity,
    top_n: int,
) -> tuple[list[dict[str, Any]], list[dict[str, str]], str, str, dict[str, Any]]:
    """Face ``s_curve_custo``: a curva S de custo exata por período (P23 N16.4).

    Fora do estado ``AVALIADO`` não há linhas; ``operator_meta`` traz o estado e os motivos.
    """
    from concilium.application.scheduling.exact_financial_view import display_float
    from concilium.application.scheduling.exact_s_curve import build_exact_s_curve, group_s_curve

    curva = build_exact_s_curve(canonical)
    columns = [
        {"id": "periodo", "label": "Período", "dtype": "str", "role": "x"},
        {"id": "custo_semanal_rs", "label": "Custo do Período (R$)", "dtype": "float", "role": "value"},
        {"id": "custo_acumulado_rs", "label": "Custo Acumulado (R$)", "dtype": "float", "role": "line"},
        {"id": "pct_acumulado", "label": "% Acumulado", "dtype": "float", "role": "value_aux"},
        {"id": "custo_exato", "label": "Custo exato", "dtype": "str", "role": "label"},
    ]
    if curva["status"] != "AVALIADO":
        meta = {"status": curva["status"], "motivos": curva["motivos"]}
        return [], columns, "line", FACE_UNIT_TYPES["s_curve_custo"], meta
    rows = [
        {
            "periodo": g["periodo"],
            "custo_semanal_rs": display_float(g["custo"]),
            "custo_acumulado_rs": display_float(g["acumulado"]),
            "pct_acumulado": display_float(g["pct_acumulado"]),
            "custo_exato": g["custo"],
            "acumulado_exato": g["acumulado"],
            "pct_acumulado_exato": g["pct_acumulado"],
        }
        for g in group_s_curve(curva, granularidade, top_n)
    ]
    meta = {"status": "AVALIADO", "total": curva["total"], "n_semanas": curva["n_semanas"]}
    return rows, columns, "line", FACE_UNIT_TYPES["s_curve_custo"], meta


def resolve_recursos_ativos_rows(
    canonical: Any,
    granularidade: FaceGranularity,
    top_n: int,
) -> tuple[list[dict[str, Any]], list[dict[str, str]], str, str, dict[str, Any]]:
    from concilium.domain.services.analytics.recursos_ativos_builder import build_recursos_ativos_semanais

    grouped: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "n_equipes_totais": 0,
            "n_equipamentos_unicos": 0,
            "equipamentos_unidades_ativas": 0,
        }
    )
    for agg in build_recursos_ativos_semanais(canonical):
        bucket = bucket_from_week_iso(str(agg.semana_iso), granularidade)
        n_equipes = _require_integral_count(agg.n_equipes_totais, "n_equipes_totais")
        n_equipamentos_unicos = _require_integral_count(
            agg.n_equipamentos_unicos, "n_equipamentos_unicos"
        )
        unidades_ativas = sum(
            _require_integral_count(units, f"equipamentos_ativos[{equip_id!r}]")
            for equip_id, units in agg.equipamentos_ativos.items()
        )
        grouped[bucket]["n_equipes_totais"] += n_equipes
        grouped[bucket]["n_equipamentos_unicos"] = max(
            grouped[bucket]["n_equipamentos_unicos"], n_equipamentos_unicos
        )
        grouped[bucket]["equipamentos_unidades_ativas"] += unidades_ativas
    rows = [
        {
            "periodo": bucket,
            "n_equipes_totais": vals["n_equipes_totais"],
            "n_equipamentos_unicos": vals["n_equipamentos_unicos"],
            "equipamentos_unidades_ativas": vals["equipamentos_unidades_ativas"],
        }
        for bucket, vals in sorted(grouped.items())
    ]
    columns = [
        {"id": "periodo", "label": "Período", "dtype": "str", "role": "x"},
        {"id": "n_equipes_totais", "label": "Nº Equipes", "dtype": "int", "role": "value"},
        {"id": "n_equipamentos_unicos", "label": "Equipamentos Únicos", "dtype": "int", "role": "value"},
        {
            "id": "equipamentos_unidades_ativas",
            "label": "Unidades de Equipamento Ativas",
            "dtype": "int",
            "role": "value",
        },
    ]
    operator_meta = {
        "aggregation_rule": "sum(n_equipes, unidades) + max(equipamentos_unicos) por bucket",
        "n_periodos": len(rows),
    }
    return rows[:top_n], columns, "line", FACE_UNIT_TYPES["recursos_ativos_tempo"], operator_meta


def build_cube_projection_payload(
    *,
    canonical: Any,
    cubo: Any,
    face: str,
    granularidade: FaceGranularity,
    top_n: int,
    abc_threshold_a: float = 0.80,
    abc_threshold_b: float = 0.95,
) -> dict[str, Any]:
    if face == "abc_curva":
        rows, columns, chart_hint, unit_type, operator_meta = resolve_abc_curva_rows(
            canonical, top_n, abc_threshold_a, abc_threshold_b
        )
    elif face == "s_curve_custo":
        rows, columns, chart_hint, unit_type, operator_meta = resolve_s_curve_rows(canonical, granularidade, top_n)
    elif face == "recursos_ativos_tempo":
        rows, columns, chart_hint, unit_type, operator_meta = resolve_recursos_ativos_rows(
            canonical, granularidade, top_n
        )
    else:
        rows, columns, chart_hint = resolve_cubo_projection_rows(cubo, face, granularidade, top_n, canonical=canonical)
        unit_type = FACE_UNIT_TYPES[face]
        operator_meta = {}
    return {
        "face": face,
        "granularidade": granularidade,
        "rows": rows,
        "columns": columns,
        "chart_hint": chart_hint,
        "unit_type": unit_type,
        "operator_meta": operator_meta,
    }


