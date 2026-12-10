"""Relatório financeiro PDF (parte extraída de financial_report_pdf.py, grupo _fallback)."""

from __future__ import annotations

from io import BytesIO

from ._text_helpers import _safe_text


def _draw_fallback_resultado(c, resultado: dict, y: float, mm) -> None:
    """Desenha o bloco 'Resultado Financeiro' do PDF de fallback (canvas simples)."""
    if not resultado:
        return
    c.setFont("Helvetica-Bold", 11)
    c.drawString(16 * mm, y, "Resultado Financeiro")
    y -= 8 * mm

    from concilium.application.scheduling.exact_financial_document import (
        is_evaluated,
        not_evaluated_lines,
        table_rows,
    )

    c.setFont("Helvetica", 9)
    # #222: só a seção exata; não avaliado → motivos, nenhum número.
    if not is_evaluated(resultado):
        lines = ["Financeiro exato: não avaliado", *(f"- {line}"[:110] for line in not_evaluated_lines(resultado))]
    else:
        lines = [f"{label}: {shown}" for label, shown, _exact in table_rows(resultado)[:7]]
    for line in lines:
        c.drawString(16 * mm, y, _safe_text(line))
        y -= 5 * mm


def _draw_fallback_content(c, relatorio: dict, title: str, w: float, h: float, mm) -> None:
    """Desenha o conteúdo completo do PDF de fallback (modo resiliente sem Platypus)."""
    c.setFont("Helvetica-Bold", 16)
    c.drawString(16 * mm, h - 20 * mm, _safe_text("Relatório Financeiro"))

    c.setFont("Helvetica", 9)
    y = h - 30 * mm

    resumo = relatorio.get("resumo", {}) if isinstance(relatorio, dict) else {}
    projeto = _safe_text(resumo.get("projeto", "") or title or "Sem título")
    c.drawString(16 * mm, y, f"Projeto: {projeto}")
    y -= 6 * mm

    tipo = _safe_text(resumo.get("tipo_obra", "-") or "-")
    c.drawString(16 * mm, y, f"Tipo: {tipo}")
    y -= 6 * mm

    local = _safe_text(resumo.get("localizacao", "-") or "-")
    c.drawString(16 * mm, y, f"Local: {local}")
    y -= 12 * mm

    resultado = relatorio.get("RESULTADO", {}) if isinstance(relatorio, dict) else {}
    _draw_fallback_resultado(c, resultado, y, mm)

    c.setFont("Helvetica", 7)
    c.setFillGray(0.7)
    c.drawString(16 * mm, 12 * mm, "Relatório gerado em modo resiliente")


def _render_fallback_pdf(relatorio: dict, title: str) -> bytes | None:
    """PDF de fallback minimalista via reportlab.pdfgen, usado quando o Platypus falha."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import mm
        from reportlab.pdfgen import canvas

        fallback_buf = BytesIO()
        c = canvas.Canvas(fallback_buf, pagesize=A4)
        w, h = A4

        _draw_fallback_content(c, relatorio, title, w, h, mm)

        c.showPage()
        c.save()
        return fallback_buf.getvalue()
    except Exception:
        return None
