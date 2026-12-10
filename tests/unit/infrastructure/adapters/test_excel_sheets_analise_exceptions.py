"""render_curva_abc fora do estado avaliado (P23 N15) e exceção silenciosa em render_s_curve."""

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


def test_render_s_curve_swallows_builder_exception():
    wb = Workbook()
    canonical = _Empty()

    # canonical.s_curve é None e SCurveBuilder().build() lança AttributeError ao
    # acessar canonical_in.cronograma -> retorno silencioso.
    render_s_curve(wb, canonical)

    assert "ANALISE.S_CURVE" not in wb.sheetnames
