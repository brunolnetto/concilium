"""Excel sheets — resultado (parte extraída de resultado.py, grupo _referencia)."""

from __future__ import annotations

from ...styles import (
    _C,
    _align,
    _border,
    _fill,
    _font,
    _header_row,
    _section_row,
    _set_col_widths,
    _title_row,
)


def _valor_ou_traco(value: object) -> float | str:
    return float(value) if isinstance(value, (int, float)) else "—"


def _build_referencia_items(canonical) -> list[tuple[str, float | str, str, bool]]:
    """Linhas (label, valor, racional exato, is_pct) do ledger exato (#222); não avaliado → motivos."""
    from concilium.application.scheduling.exact_financial_document import (
        LINHAS,
        is_evaluated,
        not_evaluated_lines,
        resultado_section,
    )

    section = resultado_section(canonical)
    if not is_evaluated(section):
        return [("Financeiro exato", "não avaliado", motivo, False) for motivo in not_evaluated_lines(section)]
    valores, exato = section.get("valores") or {}, section.get("exato") or {}
    return [
        (
            label,
            _valor_ou_traco(valores.get(key)),
            f"racional exato: {exato.get(key) or '—'}",
            kind == "percent",
        )
        for key, label, kind in LINHAS
    ]


def _render_referencia_items_rows(ws, row: int, fills: list, items: list[tuple[str, float | str, str, bool]]) -> int:
    """Renderiza as linhas de resultados financeiros calculados e retorna a próxima linha livre."""
    for i, (label, value, note, is_pct) in enumerate(items):
        fill = fills[i % 2]
        fmt = "0.00%" if is_pct else "#,##0.00"
        if isinstance(value, str):
            fmt = "General"

        ws.cell(row=row, column=1, value=label).fill = fill
        ws.cell(row=row, column=1).border = _border()
        ws.cell(row=row, column=1).alignment = _align("left")
        ws.cell(row=row, column=1).font = _font(size=10)

        cell_val = ws.cell(row=row, column=2, value=value)
        cell_val.fill = fill
        cell_val.border = _border()
        cell_val.alignment = _align("right")
        cell_val.number_format = fmt
        cell_val.font = _font(bold=True, size=10)

        ws.cell(row=row, column=3, value=note).fill = fill
        ws.cell(row=row, column=3).border = _border()
        ws.cell(row=row, column=3).alignment = _align("left")
        ws.cell(row=row, column=3).font = _font(italic=True, size=9)
        row += 1
    return row


def render_referencia(wb, canonical) -> None:
    """REFERÊNCIA — valores calculados pelo Concilium com base de cálculo auditável.

    Porta a aba REFERÊNCIA do live_model: mostra os valores financeiros-chave
    do canonical com a explicação de como cada um é derivado, permitindo
    auditoria da formulação usada pelo sistema.
    """
    ws = wb.create_sheet("REFERÊNCIA")
    _set_col_widths(ws, [42, 20, 50])
    NCOLS = 3

    fills = [_fill(_C["white"]), _fill(_C["row_alt"])]
    row = 1

    _title_row(ws, row, "REFERÊNCIA — VALORES CALCULADOS PELO CONCILIUM (FORMULAÇÃO REFERENCIAL)", NCOLS)
    row += 2

    _section_row(ws, row, "RESULTADOS FINANCEIROS CALCULADOS", NCOLS)
    row += 1
    _header_row(ws, row, ["Indicador", "Valor (aprox. do exato)", "Racional exato (ledger certificado)"])
    row += 1

    items = _build_referencia_items(canonical)
    row = _render_referencia_items_rows(ws, row, fills, items)

    row += 1

    # ── Seção 2: Bridge N1 → N3 — não avaliado até a reconstrução exata (#226) ──
    from concilium.application.scheduling.exact_financial_document import analise_nao_avaliada

    _section_row(ws, row, "BRIDGE DE PRECIFICAÇÃO N1 → N2 → N3 (NEP-042)", NCOLS)
    row += 1
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=NCOLS)
    cell_nota = ws.cell(row=row, column=1, value=f"não avaliado: {analise_nao_avaliada('ponte_n1_n4')['motivo']}")
    cell_nota.alignment = _align("left")
    cell_nota.font = _font(italic=True, size=9)
    row += 1

    ws.freeze_panes = "A4"
