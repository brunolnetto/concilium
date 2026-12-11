"""#222 — documents read only the exact financial view.

The legacy ``Resultado`` fields of these fixtures are poisoned with sentinel
numbers; no document surface may print them. Evaluated sections show the
exact rationals of the view; not-evaluated ones show only the reasons.
"""

from __future__ import annotations

from fractions import Fraction

from concilium.application.runtime.deliverables.reports.executive_summary import render_resumo_executivo
from concilium.application.runtime.deliverables.reports.financial_report_markdown import (
    render_financial_report_markdown,
)
from concilium.application.runtime.deliverables.reports.memorial_bdi_markdown import render_memorial_bdi_markdown
from concilium.application.scheduling.exact_financial_document import (
    AVALIADO,
    LINHAS,
    markdown_lines,
    resultado_section,
    summary_sentence,
    table_rows,
)
from concilium.application.scheduling.exact_financial_view import build_exact_financial_view
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

# Sentinel legacy values: if any of these leak into a document the test fails.
LEGACY = {
    "margem_pct": 0.987654,
    "status_margem": "VERDE",
    "resultado_financeiro": 7777777.0,
}
SENTINELS = ("7.777.777", "7777777", "98,77", "98.77", "VERDE", "🟢")


def _evaluated():
    return canonical(evaluated_resultado(legacy=LEGACY))


def _unknown():
    return canonical(unknown_resultado(legacy=LEGACY))


def _no_sentinel(text: str) -> None:
    for sentinel in SENTINELS:
        assert sentinel not in text, sentinel


class TestResultadoSection:
    def test_evaluated_section_carries_the_exact_view_rationals(self):
        model = _evaluated()
        section = resultado_section(model)
        view = build_exact_financial_view(model)
        assert section["financeiro_exato"] == AVALIADO
        assert section["exato"]["preco"] == view["price"] == "159/5"
        assert section["exato"]["custo_total"] == view["cost"]["total"] == "51/2"
        assert section["exato"]["camada_lucro"] == view["layers"]["profit"]
        assert section["exato"]["participacao_lucro_no_preco"] == view["profit_layer_share"]
        assert section["valores"]["preco"] == float(Fraction(159, 5))
        assert section["gates"]["status"] == view["gates"]["status"]
        assert "margem_pct" not in section and "status_margem" not in section

    def test_not_evaluated_section_has_reasons_and_no_number(self):
        section = resultado_section(_unknown())
        assert section["financeiro_exato"] == "NAO_AVALIADO"
        assert section["motivos"]
        assert "exato" not in section and "valores" not in section
        assert table_rows(section) == []

    def test_benchmark_reference_deltas_are_exact(self):
        section = resultado_section(_evaluated(), {"preco_venda": 30, "custo_total": "51/2"})
        ref = section["referencia"]
        assert ref["delta_preco_venda_exato"] == str((Fraction(159, 5) - 30) / 30)
        assert ref["delta_custo_total_exato"] == "0"
        assert ref["delta_custo_total_pct"] == 0.0

    def test_benchmark_without_reference_price_is_dropped(self):
        assert resultado_section(_evaluated(), {"custo_total": 10})["referencia"] is None


class TestMarkdown:
    def test_evaluated_markdown_lists_every_exact_line(self):
        lines = "\n".join(markdown_lines(resultado_section(_evaluated())))
        for _key, label, _kind in LINHAS:
            assert label in lines
        assert "`159/5`" in lines
        assert "Gates de preço (P21)" in lines
        _no_sentinel(lines)

    def test_not_evaluated_markdown_renders_reasons(self):
        section = resultado_section(_unknown())
        text = "\n".join(markdown_lines(section))
        assert "não avaliado" in text
        for motivo in section["motivos"]:
            assert motivo in text
        assert "R$" not in text

    def test_summary_sentence(self):
        assert "R$ 31,80" in summary_sentence(resultado_section(_evaluated()))
        assert "não foi avaliado" in summary_sentence(resultado_section(_unknown()))


def _relatorio(model) -> dict:
    return {
        "meta": {"framework": "concilium"},
        "resumo": {"projeto": "P"},
        "RESULTADO": resultado_section(model),
        "PLANEJAMENTO": [],
    }


class TestDocuments:
    def test_financial_report_markdown(self):
        text = render_financial_report_markdown(_relatorio(_evaluated()))
        assert "Dimensionamento Financeiro (exato)" in text
        assert "R$ 31,80" in text
        # #257: sem `ponto_equilibrio_status` no payload, a seção de PE é "não avaliado" (N24).
        assert "Ponto de Equilíbrio" in text and "_Não avaliado_ (P23 N24)" in text
        _no_sentinel(text)

    def test_financial_report_markdown_not_evaluated(self):
        text = render_financial_report_markdown(_relatorio(_unknown()))
        assert "não avaliado" in text
        _no_sentinel(text)

    def test_executive_summary_has_no_margin_traffic_light(self):
        text = render_resumo_executivo(_relatorio(_evaluated()))
        assert "R$ 31,80" in text
        assert "Margem" not in text
        assert "_sob demanda_" in text and "P23 N31" in text
        _no_sentinel(text)

    def test_memorial_not_evaluated(self):
        from concilium.application.scheduling.exact_bdi_memorial import build_exact_bdi_memorial
        from tests.support.exact_financial import canonical, unknown_resultado

        bloco = {"meta": {"projeto": "P"}, **build_exact_bdi_memorial(canonical(unknown_resultado()))}
        text = render_memorial_bdi_markdown(bloco)
        assert "_não avaliado_" in text and "R$" not in text
