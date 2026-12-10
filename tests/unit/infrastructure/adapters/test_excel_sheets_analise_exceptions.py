"""render_curva_abc (P23 N15) e render_s_curve (P23 N16) sobre o resultado exato."""

from __future__ import annotations

from openpyxl import Workbook

from concilium.infrastructure.adapters.excel.sheets.analise import render_curva_abc, render_s_curve


class _Empty:
    """Objeto sem qualquer atributo esperado pelos builders (dispara AttributeError)."""


def test_render_curva_abc_without_exact_result_shows_only_the_notice():
    wb = Workbook()

    # Sem resultado exato a curva ABC (P23 N15) não é avaliada: só o aviso, nenhum valor.
    render_curva_abc(wb, _Empty())

    ws = wb["ANALISE.CURVA_ABC"]
    textos = [c.value for row in ws.iter_rows() for c in row if c.value is not None]
    assert any("NÃO AVALIADO" in str(t) for t in textos)
    assert not any(isinstance(t, (int, float)) for t in textos)


def test_render_s_curve_without_exact_result_shows_only_the_notice():
    wb = Workbook()

    # Sem resultado exato a curva S (P23 N16) não é avaliada: só o aviso, nenhum valor.
    render_s_curve(wb, _Empty())

    textos = [c.value for row in wb["ANALISE.S_CURVE"].iter_rows() for c in row if c.value is not None]
    assert any("NÃO AVALIADO" in str(t) for t in textos)
    assert not any(isinstance(t, (int, float)) for t in textos)


def test_render_s_curve_prints_the_exact_weeks():
    from tests.support.exact_financial import canonical, evaluated_resultado

    wb = Workbook()
    render_s_curve(wb, canonical(evaluated_resultado()))
    textos = [c.value for row in wb["ANALISE.S_CURVE"].iter_rows() for c in row if c.value is not None]
    assert "2026-W01" in textos and "51/2" in textos
    assert not any(isinstance(t, str) and "NÃO AVALIADO" in t for t in textos)
