"""Projeções (faces) do Cubo de Roster Real — ADR-174; sempre NOT_EVALUATED (P23 N48)."""

from ._dispatch import (
    _FACES,
    _GRANULARIDADES,
    MOTIVO_SEM_LIVRO_EXATO,
    cubo_roster_real_projection_contract,
    resolve_cubo_roster_real_projection,
)

__all__ = [
    "MOTIVO_SEM_LIVRO_EXATO",
    "_FACES",
    "_GRANULARIDADES",
    "cubo_roster_real_projection_contract",
    "resolve_cubo_roster_real_projection",
]
