"""PNGs monetários do cubo sobre o cubo exato (P23 N18.4, #232)."""

from __future__ import annotations

import pytest

from concilium.application.runtime.deliverables.visualizations.cube import build_all
from concilium.application.runtime.deliverables.visualizations.cube.bar_direto_atividade_temporal import (
    _accumulate_by_period_activity,
)
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

CUBE_PNGS = (
    "bar_tempo_natureza.png",
    "bar_tempo_direto_categoria.png",
    "bar_tempo_indireto_categoria.png",
    "area_tempo_componente.png",
    "bar_categoria_componente.png",
    "bar_atividade_componente.png",
    "bar_direto_atividade_temporal.png",
)


def test_direct_cost_by_activity_is_the_exact_face() -> None:
    by_period, totals = _accumulate_by_period_activity(canonical(evaluated_resultado()))
    # fixture: MAT 5/2 da atividade A e EQ 14 do pool (sem atividade), em 2026-W01 (mês 2025-12)
    assert {k: dict(v) for k, v in by_period.items()} == {"2025-12": {"A": 2.5, "SEM_ATIVIDADE:INSTANCE": 14.0}}
    assert dict(totals) == {"A": 2.5, "SEM_ATIVIDADE:INSTANCE": 14.0}


@pytest.mark.parametrize("png", CUBE_PNGS)
def test_cube_pngs_come_from_the_exact_cube(png: str) -> None:
    assert build_all(None, canonical(evaluated_resultado()))[png].startswith(b"\x89PNG")
    assert png not in build_all(None, canonical(unknown_resultado()))
