"""PNGs do pool sobre a decomposição exata (P23 N19.4, #232)."""

from __future__ import annotations

import pytest

from concilium.application.runtime.deliverables.visualizations.cube import build_all
from concilium.application.runtime.deliverables.visualizations.cube.pool_ciclo_vida import lifecycle_rows
from concilium.application.runtime.deliverables.visualizations.cube.pool_custo_estado import estado_categoria_matrix
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado


def test_cost_by_state_is_the_exact_face() -> None:
    # fixture: EQ 14 ativo (instância R:ACTIVE) e IND 9 de mobilização (R:MOB)
    matrix = estado_categoria_matrix(canonical(evaluated_resultado()))
    assert matrix == {"ativo": {"EQ": 14.0}, "mobilizacao": {"IND": 9.0}}


def test_lifecycle_rows_are_the_exact_instances() -> None:
    rows = lifecycle_rows(canonical(evaluated_resultado()))
    got = [(r["instancia"], r["total"], r["semanas_ativas"]) for r in rows]
    assert got == [("R:ACTIVE", "14", 1), ("R:MOB", "9", 0)]


@pytest.mark.parametrize("png", ["pool_custo_estado.png", "pool_ciclo_vida.png"])
def test_pool_pngs_come_from_the_exact_pool(png: str) -> None:
    assert build_all(None, canonical(evaluated_resultado()))[png].startswith(b"\x89PNG")
    assert png not in build_all(None, canonical(unknown_resultado()))


def test_pool_savings_png_is_never_built() -> None:
    assert "pool_economia.png" not in build_all(None, canonical(evaluated_resultado()))
