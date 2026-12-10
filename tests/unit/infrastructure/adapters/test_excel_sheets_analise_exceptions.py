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


def test_render_fluxo_caixa_prints_the_exact_installments():
    from concilium.infrastructure.adapters.excel.sheets.analise import render_fluxo_caixa
    from tests.support.exact_financial import canonical, evaluated_resultado

    wb = Workbook()
    render_fluxo_caixa(wb, canonical(evaluated_resultado()))
    textos = [c.value for row in wb["ANALISE.FC_CAIXA"].iter_rows() for c in row if c.value is not None]
    # n = 1 mês de execução: receita 0 em 2025-12 e o preço inteiro (159/5) em 2026-01
    assert {"2025-12", "2026-01", "159/5", "63/10"} <= set(textos)
    assert not any(isinstance(t, str) and "NÃO AVALIADO" in t for t in textos)


def test_render_fluxo_caixa_without_exact_result_shows_only_the_notice():
    from concilium.infrastructure.adapters.excel.sheets.analise import render_fluxo_caixa

    wb = Workbook()
    render_fluxo_caixa(wb, _Empty())
    textos = [c.value for row in wb["ANALISE.FC_CAIXA"].iter_rows() for c in row if c.value is not None]
    assert any("NÃO AVALIADO" in str(t) for t in textos)
    assert not any(isinstance(t, (int, float)) for t in textos)


def test_render_cubo_comp_prints_the_exact_composition():
    from concilium.infrastructure.adapters.excel.sheets.analise import render_cubo_comp
    from tests.support.exact_financial import canonical, evaluated_resultado

    wb = Workbook()
    render_cubo_comp(wb, canonical(evaluated_resultado()))
    textos = [c.value for row in wb["CUBO.COMP"].iter_rows() for c in row if c.value is not None]
    # EQ: custo 14, overhead_ac 7/5, lucro 7/5; MAT (atividade A): custo 5/2, 5/8, 5/8
    assert {"EQ", "MAT", "IND", "A", "SEM_ATIVIDADE:INSTANCE", "7/5", "5/8", "9/4"} <= set(textos)
    assert not any(isinstance(t, str) and "NÃO AVALIADO" in t for t in textos)


def test_render_cubo_comp_without_exact_result_shows_only_the_notice():
    from concilium.infrastructure.adapters.excel.sheets.analise import render_cubo_comp

    wb = Workbook()
    render_cubo_comp(wb, _Empty())
    textos = [c.value for row in wb["CUBO.COMP"].iter_rows() for c in row if c.value is not None]
    assert any("NÃO AVALIADO" in str(t) for t in textos)
    assert not any(isinstance(t, (int, float)) for t in textos)
