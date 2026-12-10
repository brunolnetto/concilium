"""Coverage batch 34 — precificacao skill helpers, resultado.py render functions."""

from __future__ import annotations

from types import SimpleNamespace

from openpyxl import Workbook

# resultado.py line 159: _xl_resultado_ref with ref_row not None
# resultado.py line 179: _xl_resultado_indirect_cats body
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------


# resultado.py lines 418-491: render_bdi
# ---------------------------------------------------------------------------


class TestRenderBdi:
    def test_render_bdi_creates_sheet(self):
        """Lines 418-491: render_bdi writes BDI sheet using DEFAULT_BDI_TABELA."""
        from concilium.infrastructure.adapters.excel.sheets.resultado import render_bdi

        wb = Workbook()
        render_bdi(wb, canonical=None)

        assert "BDI" in wb.sheetnames
        ws = wb["BDI"]
        # Header row should have category names
        assert ws.cell(row=1, column=1).value is not None  # title row


# ---------------------------------------------------------------------------


# resultado.py lines 768-769: render_cronograma_res early return (no months)
# ---------------------------------------------------------------------------


class TestRenderCronogramaRes:
    def test_early_return_when_no_months(self):
        """Lines 768-769: canonical with no cronograma and no projeto → early return."""
        from concilium.infrastructure.adapters.excel.sheets.resultado import render_cronograma_res

        canonical = SimpleNamespace(
            cronograma=None,
            projeto=None,
            eap=[],
            indiretos=None,
            resultado=None,
            ponto_equilibrio=[],
        )

        wb = Workbook()
        render_cronograma_res(wb, canonical)

        ws = wb["CRONOGRAMA.RES"]
        assert ws.cell(row=1, column=1).value == "Sem dados de cronograma."


# ---------------------------------------------------------------------------


# resultado.py lines 817-841: render_equilibrio with ponto_equilibrio and bpe
# ---------------------------------------------------------------------------




# ---------------------------------------------------------------------------


# resultado.py lines 876-877: render_referencia body (indireto_total)
# ---------------------------------------------------------------------------


class TestRenderReferencia:
    def test_render_referencia_with_null_resultado(self):
        """Lines 876-877: render_referencia with canonical.resultado=None runs without error."""
        from concilium.infrastructure.adapters.excel.sheets.resultado import render_referencia

        canonical = SimpleNamespace(
            resultado=None,
            indiretos=None,
            ponto_equilibrio=[],
            eap=[],
        )
        wb = Workbook()
        render_referencia(wb, canonical)

        assert "REFERÊNCIA" in wb.sheetnames

    def test_render_referencia_sv_exception_falls_back_to_default(self):
        """Lines 884-885: _sv's inner except branch — a field whose value cannot be
        coerced to float (e.g. a non-numeric string) falls back to the default 0.0
        instead of propagating."""
        from concilium.infrastructure.adapters.excel.sheets.resultado import render_referencia

        custo = SimpleNamespace(
            direto_equipes="not-a-number",  # float("not-a-number") raises ValueError
            direto_pool=0.0,
            indireto_total=0.0,
            total=0.0,
        )
        venda = SimpleNamespace(total_sem_bdi=0.0, total_com_bdi=0.0)
        resultado = SimpleNamespace(custo=custo, venda=venda, margem_pct=0.0)
        canonical = SimpleNamespace(
            resultado=resultado,
            indiretos=None,
            ponto_equilibrio=[],
            eap=[],
        )
        wb = Workbook()
        render_referencia(wb, canonical)

        assert "REFERÊNCIA" in wb.sheetnames


# ---------------------------------------------------------------------------
# Issue #124: nota da aba REFERÊNCIA — gap climático diagnosticado (N1→N2→N3)
# nunca é cobrado no custo operacional real (N4).
# ---------------------------------------------------------------------------
