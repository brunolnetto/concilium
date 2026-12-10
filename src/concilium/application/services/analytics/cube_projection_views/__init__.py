"""Shared projection builders for analytical cube visualizations and API payloads.

#232: as faces monetárias vêm do cubo exato (P23 N18, ``_exact_cube``); ABC e curva S
das suas normas exatas (N15, N16); diesel e recursos ativos são faces físicas.
"""

from ._bdi_pool import FACE_UNIT_TYPES, FaceGranularity
from ._diesel import _resolve_diesel_temporal_rows
from ._dispatch import (
    build_cube_projection_payload,
    resolve_abc_curva_rows,
    resolve_cubo_projection_rows,
    resolve_recursos_ativos_rows,
    resolve_s_curve_rows,
)
from ._exact_cube import EXACT_CUBE_FACES, exact_categoria, exact_componente, resolve_exact_cube_rows
from ._indireto_shared import bucket_from_week_iso

__all__ = [
    "EXACT_CUBE_FACES",
    "FACE_UNIT_TYPES",
    "FaceGranularity",
    "_resolve_diesel_temporal_rows",
    "bucket_from_week_iso",
    "build_cube_projection_payload",
    "exact_categoria",
    "exact_componente",
    "resolve_abc_curva_rows",
    "resolve_cubo_projection_rows",
    "resolve_exact_cube_rows",
    "resolve_recursos_ativos_rows",
    "resolve_s_curve_rows",
]
