"""Excel sheets — resultado (parte extraída de resultado.py, grupo _referencia)."""

from __future__ import annotations

from typing import Any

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

    # ── Seção 2: ponte exata N1 → N4 (P23 N28, #226) ──
    row = _render_ponte(ws, row, fills, canonical, NCOLS)

    ws.freeze_panes = "A4"


def _linhas_ponte(ponte: dict) -> list[tuple[str, str]]:
    """(rótulo, racional exato) na ordem N1, +estrutural, N2, +circunstancial, N3, +alocação, N4."""
    from concilium.application.scheduling.exact_bridge import ROTULOS_NIVEIS, composicao_degrau

    degraus = ponte["degraus"]
    linhas = [(ROTULOS_NIVEIS["N1"], ponte["niveis"]["N1"])]
    for degrau, nivel in zip(degraus, ("N2", "N3", "N4"), strict=True):
        linhas.append((f"  + {composicao_degrau(degrau)}", degrau["valor"]))
        linhas.append((ROTULOS_NIVEIS[nivel], ponte["niveis"][nivel]))
    return linhas


def _render_ponte(ws, row: int, fills: list, canonical: Any, ncols: int) -> int:
    """Ponte exata N1→N4 (P23 N28): catálogo, + estrutural, + circunstancial, + alocação."""
    from fractions import Fraction

    from concilium.application.scheduling.exact_break_even import build_exact_break_even

    _section_row(ws, row, "PONTE N1 → N4 (P23 N28) — CATÁLOGO ATÉ O CUSTO EXATO", ncols)
    row += 1
    pe = build_exact_break_even(canonical)
    ponte: dict[str, Any] = pe.get("ponte") or {"status": "NOT_EVALUATED", "motivos": list(pe.get("motivos") or [])}
    if ponte.get("status") != "AVALIADO":
        motivos: list[dict[str, Any]] = list(ponte.get("motivos") or []) or [{"message": "Motivo não registrado."}]
        for motivo in motivos:
            detalhe = f" ({motivo['detail']})" if motivo.get("detail") else ""
            texto = f"não avaliada: {motivo.get('message') or motivo.get('code')}{detalhe}"
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
            cell = ws.cell(row=row, column=1, value=texto)
            cell.alignment = _align("left")
            cell.font = _font(italic=True, size=9)
            row += 1
        return row
    _header_row(ws, row, ["Nível / degrau", "Valor (aprox. do exato)", "Racional exato"])
    row += 1
    for i, (rotulo, exato) in enumerate(_linhas_ponte(ponte)):
        nivel = not rotulo.startswith("  +")
        for j, v in enumerate([rotulo, float(Fraction(exato)), exato], 1):
            cell = ws.cell(row=row, column=j, value=v)
            cell.fill = fills[i % 2]
            cell.border = _border()
            if j == 2:
                cell.number_format = "R$ #,##0.00"
            if nivel:
                cell.font = _font(bold=True)
        row += 1
    nota = (
        f"N4/N1 = {float(Fraction(ponte['razao'])):.4f} ({ponte['estado']}). O catálogo é a referência imutável "
        "(P23 N27); o bloco circunstancial é desta obra e não indica erro de catálogo."
    )
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    cell = ws.cell(row=row, column=1, value=nota)
    cell.alignment = _align("left")
    cell.font = _font(italic=True, size=9)
    return row + 1
