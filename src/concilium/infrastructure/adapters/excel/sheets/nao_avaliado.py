"""Abas analíticas "não avaliado" (#222).

Estas análises ainda são calculadas sobre os campos financeiros legados. Até a
reconstrução sobre os ledgers exatos (W4: #225–#233), a aba é mantida no
workbook — mesmo nome e posição — mas só traz o aviso e a issue de reconstrução,
sem nenhum número.
"""

from __future__ import annotations

from openpyxl import Workbook

from concilium.application.scheduling.exact_financial_document import analise_nao_avaliada

from ..styles import _align, _font, _title_row

# aba → chave da análise em exact_financial_document.ANALISES_W4
ABAS_NAO_AVALIADAS: dict[str, str] = {
    "MEMORIAL.BDI": "memorial_bdi",
    "CUBO.COMP": "cubo_analitico",
    "ANALISE.CURVA_ABC": "curva_abc",
    "ANALISE.S_CURVE": "curva_s",
    "EQUILIBRIO": "ponto_equilibrio",
    "ANALISE.FC_CAIXA": "curva_s",
}


def render_nao_avaliado(wb: Workbook, titulo_aba: str) -> None:
    """Cria a aba ``titulo_aba`` com o aviso de análise não avaliada."""
    bloco = analise_nao_avaliada(ABAS_NAO_AVALIADAS[titulo_aba])
    ws = wb.create_sheet(titulo_aba)
    ws.column_dimensions["A"].width = 120
    _title_row(ws, 1, f"{titulo_aba} — NÃO AVALIADO", 1)
    cell = ws.cell(row=3, column=1, value=bloco["motivo"])
    cell.alignment = _align("left")
    cell.font = _font(size=10)
    ws.cell(row=4, column=1, value=f"Reconstrução: {bloco['rebuild_issue']}").font = _font(italic=True, size=9)
