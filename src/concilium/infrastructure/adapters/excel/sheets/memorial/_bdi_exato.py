"""Excel adapter — aba MEMORIAL.BDI do memorial de BDI exato (P23 N14, #233).

Fora do estado ``AVALIADO`` a aba traz só o aviso e os motivos, sem número.
Cada valor exibido vem acompanhado do racional exato do ledger.
"""

from __future__ import annotations

from typing import Any

from openpyxl import Workbook

from concilium.application.scheduling.exact_bdi_memorial import build_exact_bdi_memorial, display

from ...styles import _C, _align, _border, _fill, _font, _header_row, _section_row, _set_col_widths, _title_row

NCOLS = 10
_TAXAS = (("AC", "ac"), ("R+S+G", "rsg"), ("DF", "df"), ("L", "l"), ("T", "tributos_total"), ("BDI (β)", "bdi"))
_VALORES = (("Custo", "custo"), ("Overhead", "overhead"), ("Lucro", "lucro"), ("Tributos", "tributos_valor"),
            ("Preço", "preco"))


def _cell(ws: Any, row: int, col: int, value: Any, fmt: str | None = None, bold: bool = False) -> None:
    cell = ws.cell(row=row, column=col, value=value)
    cell.border = _border()
    cell.font = _font(bold=bold, size=9)
    cell.alignment = _align("right" if isinstance(value, float) else "left")
    if fmt:
        cell.number_format = fmt


def _nao_avaliado(ws: Any, row: int, memorial: dict[str, Any]) -> None:
    ws.cell(row=row, column=1, value="NÃO AVALIADO — nenhum valor é exibido (P23 N14).").font = _font(bold=True)
    for motivo in memorial.get("motivos") or [{"message": "Motivo não registrado."}]:
        row += 1
        texto = motivo.get("message") or motivo.get("code") if isinstance(motivo, dict) else str(motivo)
        detalhe = motivo.get("detail") if isinstance(motivo, dict) else None
        cell = ws.cell(row=row, column=1, value=f"{texto}{f' ({detalhe})' if detalhe else ''}")
        cell.alignment = _align("left")
        cell.font = _font(size=10)


def _secao_taxas(ws: Any, row: int, categorias: list[dict[str, Any]]) -> int:
    _section_row(ws, row, "1. TAXAS DECLARADAS E BDI — β = (1+AC+RSG)(1+DF)(1+L)/(1−T) − 1 (TCU)", NCOLS)
    row += 1
    _header_row(ws, row, ["Categoria", *(nome for nome, _ in _TAXAS), "Piso", "Abaixo do piso", "β exato"])
    for c in categorias:
        row += 1
        _cell(ws, row, 1, c["categoria"], bold=True)
        for col, (_nome, key) in enumerate(_TAXAS, start=2):
            _cell(ws, row, col, display(c[key]), "0.00%")
        _cell(ws, row, 8, display(c["piso"]) if c["piso"] is not None else "—", "0.00%")
        _cell(ws, row, 9, "SIM" if c["abaixo_do_piso"] else "não")
        _cell(ws, row, 10, c["bdi"])
    return row + 2


def _secao_valores(ws: Any, row: int, categorias: list[dict[str, Any]], total: dict[str, Any]) -> int:
    _section_row(ws, row, "2. VALORES DO LEDGER EXATO (R$)", NCOLS)
    row += 1
    _header_row(ws, row, ["Categoria", *(nome for nome, _ in _VALORES), "Preço exato"])
    fill_tot = _fill(_C["cinza_lt"])
    for c in [*categorias, {"categoria": "TOTAL", **total}]:
        row += 1
        is_total = c["categoria"] == "TOTAL"
        _cell(ws, row, 1, c["categoria"], bold=is_total)
        for col, (_nome, key) in enumerate(_VALORES, start=2):
            _cell(ws, row, col, display(c[key]), "#,##0.00", bold=is_total)
        _cell(ws, row, 7, c["preco"])
        if is_total:
            for col in range(1, 8):
                ws.cell(row=row, column=col).fill = fill_tot
    row += 1
    _cell(ws, row, 1, "BDI agregado (preço/custo − 1)", bold=True)
    _cell(ws, row, 2, display(total.get("bdi")) if total.get("bdi") is not None else "—", "0.00%")
    _cell(ws, row, 3, total.get("bdi") or "—")
    return row + 2


def _secao_gates(ws: Any, row: int, gates: dict[str, Any]) -> None:
    _section_row(ws, row, "3. GATES P21", NCOLS)
    linhas = (
        ("Regulatório", gates.get("regulatorio"), None),
        ("BDI regulatório", display(gates.get("bdi_regulatorio")), "0.00%"),
        ("Piso regulatório", display(gates.get("piso_regulatorio")), "0.00%"),
        ("Lucro", gates.get("lucro"), None),
        ("Participação do lucro no preço", display(gates.get("participacao_lucro_no_preco")), "0.00%"),
        ("Margem mínima da camada de lucro", display(gates.get("margem_minima_lucro")), "0.00%"),
    )
    for label, value, fmt in linhas:
        row += 1
        _cell(ws, row, 1, label, bold=True)
        _cell(ws, row, 2, value if value is not None else "—", fmt)


def render_memorial_bdi_exato(wb: Workbook, canonical: Any) -> None:
    """MEMORIAL.BDI — memorial de BDI derivado do resultado exato."""
    ws = wb.create_sheet("MEMORIAL.BDI")
    _set_col_widths(ws, [34, 14, 14, 14, 14, 14, 18, 12, 14, 22])
    _title_row(ws, 1, "MEMORIAL DE CÁLCULO DO BDI — RESULTADO EXATO (P23 N14)", NCOLS)
    memorial = build_exact_bdi_memorial(canonical)
    if memorial.get("status") != "AVALIADO":
        _nao_avaliado(ws, 3, memorial)
        return
    categorias = list(memorial["categorias"])
    row = _secao_taxas(ws, 3, categorias)
    row = _secao_valores(ws, row, categorias, dict(memorial["total"]))
    _secao_gates(ws, row, dict(memorial["gates"]))
    ws.cell(row=ws.max_row + 2, column=1, value="Valores aproximados para exibição dos racionais exatos.").font = (
        _font(italic=True, size=9)
    )


__all__ = ["render_memorial_bdi_exato"]
