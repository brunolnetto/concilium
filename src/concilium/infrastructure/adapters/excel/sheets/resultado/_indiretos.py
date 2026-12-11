"""Excel sheets — resultado (parte extraída de resultado.py, grupo _indiretos)."""

from __future__ import annotations

from openpyxl import Workbook

from concilium.domain.models.canonical import CanonicalModel

from ...styles import (
    _C,
    _align,
    _border,
    _fill,
    _freeze,
    _label,
    _money,
    _section_row,
    _set_col_widths,
    _title_row,
)


def _rir_kpis(canonical) -> list[tuple[str, float | str, bool]]:
    """KPIs de composição do ledger exato (#222); não avaliado → só o aviso."""
    from fractions import Fraction

    from concilium.application.scheduling.exact_financial_document import (
        is_evaluated,
        not_evaluated_lines,
        resultado_section,
    )

    section = resultado_section(canonical)
    if not is_evaluated(section):
        return [("FINANCEIRO EXATO NÃO AVALIADO", "; ".join(not_evaluated_lines(section)), False)]
    exato = section["exato"]

    def frac(key: str) -> Fraction | None:
        return Fraction(exato[key]) if exato.get(key) is not None else None

    cd, ci, preco = frac("custo_direto"), frac("custo_indireto"), frac("preco")
    kpis: list[tuple[str, float | str, bool]] = [
        ("CUSTO DIRETO (ledger exato)", float(cd) if cd is not None else "—", False),
        ("CUSTO INDIRETO (ledger exato)", float(ci) if ci is not None else "—", False),
    ]
    if cd and ci is not None:
        kpis.append(("RAZÃO CI / CD", float(ci / cd * 100), True))
    kpis.append(("PREÇO DE VENDA (exato)", float(preco) if preco is not None else "—", False))
    if preco and ci is not None:
        kpis.append(("CI / PREÇO", float(ci / preco * 100), True))
    return kpis


def _rir_render_kpis(ws, row: int, canonical, ncols: int) -> int:
    """Render KPI indicators section in INDIRETOS.RES from the exact ledger. Returns next row."""
    for label, val, is_pct in _rir_kpis(canonical):
        fm = _fill(_C["cinza_lt"])
        _label(ws, row, 1, label, fm, bold=True)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)
        if isinstance(val, str):
            cell = ws.cell(row=row, column=3, value=val)
            cell.fill = fm
            cell.border = _border()
            cell.alignment = _align("left")
        elif is_pct:
            cell = ws.cell(row=row, column=3, value=round(val, 2))
            cell.fill = fm
            cell.border = _border()
            cell.number_format = '0.00"%"'
            cell.alignment = _align("right")
        else:
            _money(ws, row, 3, val, fm, bold=True)
        ws.merge_cells(start_row=row, start_column=3, end_row=row, end_column=ncols)
        row += 1
    return row


def render_indiretos_res(wb: Workbook, canonical: CanonicalModel) -> None:
    """INDIRETOS.RES — indicadores de composição do ledger exato (#222).

    #234 (P23 N43): a tabela por categoria vinha do estágio de indiretos em float e saiu;
    o custo indireto é o do ledger exato (P20, N10).
    """
    ws = wb.create_sheet("INDIRETOS.RES")
    NCOLS = 4
    _set_col_widths(ws, [14, 36, 18, 14])
    _freeze(ws, "A3")
    row = 1
    _title_row(ws, row, "INDIRETOS — INDICADORES DO LEDGER EXATO", NCOLS)
    row += 2
    _section_row(ws, row, "INDICADORES DE COMPOSIÇÃO DE CUSTO", NCOLS)
    row += 1
    _rir_render_kpis(ws, row, canonical, NCOLS)
