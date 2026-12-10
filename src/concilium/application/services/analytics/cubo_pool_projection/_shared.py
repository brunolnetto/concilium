"""Projeções (faces) do Cubo de Pool Instancial — ADR-086 Fases 3-4.

Constantes e helpers compartilhados (baseline homogênea, formatação).
"""

from __future__ import annotations

from typing import Any

from concilium.application.services.analytics.cube_projection_views import FaceGranularity, bucket_from_week_iso

_ESTADO_LABEL = {"prod": "Produtivo", "idle": "Ocioso", "off": "Desmobilizado"}


_FACES: dict[str, dict] = {
    "utilizacao_temporal": {
        "label": "Utilização no tempo",
        "natureza": "fisica",
        "unit_type": "count",
        "chart_hint": "bar_stacked",
    },
    "custo_estado_componente": {
        "label": "Custo por estado × componente",
        "natureza": "fisica",
        "unit_type": "currency_brl",
        "chart_hint": "heatmap",
    },
    "instancia_ciclo_vida": {
        "label": "Ciclo de vida por instância",
        "natureza": "fisica",
        "unit_type": "currency_brl",
        "chart_hint": "table",
    },
    "atividade_instancia": {
        "label": "Rastreabilidade atividade ↔ slot",
        "natureza": "fisica",
        "unit_type": "count",
        "chart_hint": "table",
    },
    "causa_custo": {
        "label": "Causa do custo (Euler)",
        "natureza": "causal",
        "unit_type": "currency_brl",
        "chart_hint": "bar_stacked",
    },
    "economia_pool": {
        "label": "Economia vs. execução autônoma",
        "natureza": "causal",
        "unit_type": "currency_brl",
        "chart_hint": "bar",
    },
    "cadeia_perpetuacao": {
        "label": "Cadeias de perpetuação",
        "natureza": "estrutural",
        "unit_type": "count",
        "chart_hint": "table",
    },
}


_GRANULARIDADES = ["semana", "mes", "trimestre", "ano"]


_GRANULARIDADES_VALIDAS: dict[str, FaceGranularity] = {
    "semana": "semana",
    "mes": "mes",
    "bimestre": "bimestre",
    "trimestre": "trimestre",
    "semestre": "semestre",
    "ano": "ano",
}












def _count_mob_demob_por_periodo(cubo: Any, granularidade: FaceGranularity) -> dict[str, dict[str, int]]:
    """Conta eventos de mobilização e desmobilização por bucket temporal."""
    counts: dict[str, dict[str, int]] = {}

    def _bucket(week_label: str) -> str:
        # Só é chamada dentro de `if semana_mob:`/`if semana_demob:` abaixo,
        # logo txt nunca é vazio aqui.
        txt = str(week_label)
        if "-W" not in txt:
            return txt
        return bucket_from_week_iso(txt, granularidade)

    for data in (cubo.ciclo_vida_instancias() or {}).values():
        semana_mob = str(data.get("semana_mob", "") or "")
        semana_demob = str(data.get("semana_demob", "") or "")
        if semana_mob:
            bucket = _bucket(semana_mob)
            counts.setdefault(bucket, {"mob": 0, "demob": 0})["mob"] += 1
        if semana_demob:
            bucket = _bucket(semana_demob)
            counts.setdefault(bucket, {"mob": 0, "demob": 0})["demob"] += 1
    return counts


def _fmt(v: float) -> str:
    return f"R$ {v:,.0f}"


