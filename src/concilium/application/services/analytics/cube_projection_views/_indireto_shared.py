"""Shared projection builders for analytical cube visualizations and API payloads.

Período (semana, mês, ...) de uma semana ISO, pela sua segunda-feira (P23 N16.4).
"""

from __future__ import annotations

from datetime import date
from typing import Literal

FaceGranularity = Literal["semana", "mes", "bimestre", "trimestre", "semestre", "ano"]


def bucket_from_week_iso(week_iso: str, granularidade: FaceGranularity) -> str:
    if granularidade == "semana":
        return week_iso
    year_str, week_str = week_iso.split("-W", 1)
    anchor = date.fromisocalendar(int(year_str), int(week_str), 1)
    if granularidade == "mes":
        return f"{anchor.year:04d}-{anchor.month:02d}"
    if granularidade == "bimestre":
        bimestre = ((anchor.month - 1) // 2) + 1
        return f"{anchor.year:04d}-B{bimestre}"
    if granularidade == "trimestre":
        trimestre = ((anchor.month - 1) // 3) + 1
        return f"{anchor.year:04d}-T{trimestre}"
    if granularidade == "semestre":
        semestre = ((anchor.month - 1) // 6) + 1
        return f"{anchor.year:04d}-S{semestre}"
    if granularidade == "ano":
        return f"{anchor.year:04d}"
    raise ValueError(f"Granularidade inválida: {granularidade}")


