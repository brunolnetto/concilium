"""scurve_custo.png — curva S de custo exata (P23 N16, #231)."""

from __future__ import annotations

from fractions import Fraction

from concilium.application.runtime.deliverables.visualizations.cube import build_all
from concilium.application.runtime.deliverables.visualizations.cube.scurve_custo import build, monthly_series
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado


def test_monthly_series_is_the_exact_curve() -> None:
    meses, direto, indireto, acumulado = monthly_series(canonical(evaluated_resultado()))
    # 2026-W01 começa na segunda-feira 2025-12-29
    assert meses == ["2025-12"]
    assert (direto, indireto, acumulado) == ([Fraction(33, 2)], [Fraction(9)], [Fraction(51, 2)])


def test_not_evaluated_has_no_chart() -> None:
    assert monthly_series(canonical(unknown_resultado())) is None
    assert build(canonical(unknown_resultado())) is None
    assert "scurve_custo.png" not in build_all(None, canonical(unknown_resultado()))


def test_evaluated_chart_is_a_png_without_the_legacy_cube() -> None:
    png = build(canonical(evaluated_resultado()))
    assert png is not None and png.startswith(b"\x89PNG")
    assert build_all(None, canonical(evaluated_resultado()))["scurve_custo.png"].startswith(b"\x89PNG")
