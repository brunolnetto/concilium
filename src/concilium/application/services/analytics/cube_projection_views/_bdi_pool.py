"""Tipos de unidade das faces do cubo.

#232: os multiplicadores de BDI e a escala de pool legados foram removidos; as faces
monetárias vêm do cubo exato (P23 N18).
"""

from __future__ import annotations

from typing import Literal

FaceGranularity = Literal["semana", "mes", "bimestre", "trimestre", "semestre", "ano"]


FACE_UNIT_TYPES: dict[str, str] = {
    "tempo_natureza": "currency_brl",
    "tempo_componente": "currency_brl",
    "direto_temporal_categoria": "currency_brl",
    "indireto_temporal_categoria": "currency_brl",
    "categoria_componente": "currency_brl",
    "atividade_componente": "currency_brl",
    "direto_atividade_temporal": "currency_brl",
    "diesel_temporal": "volume_liters",
    "abc_curva": "currency_brl",
    "s_curve_custo": "currency_brl",
    "recursos_ativos_tempo": "count",
}
