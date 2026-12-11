"""Excel adapter — aba OPERACIONAL — render_planejamento_ml (registro físico do planejamento, P23 N53)."""

from __future__ import annotations

from typing import Any

from openpyxl import Workbook

from concilium.domain.models.canonical import CanonicalModel

from ...styles import (
    _C,
    _align,
    _auto_fit_columns,
    _border,
    _fill,
    _font,
    _freeze,
    _header_row,
    _set_col_widths,
    _title_row,
)


def _xl_plan_row_fill(i: int, classe: str | None, CRIT_HEX: dict) -> Any:
    """Row fill based on criticidade class."""
    crit_hex = CRIT_HEX.get(classe) if classe else None
    return _fill(crit_hex) if crit_hex else (_fill(_C["white"]) if i % 2 == 0 else _fill(_C["row_alt"]))


def _xl_plan_row_vals(p: Any, eap_item: Any, classe: str | None, has_crit: bool) -> list[Any]:
    """Valores físicos de uma linha: o planejamento não carrega preço (#234, P23 N53)."""
    vals: list[Any] = [
        p.item_id,
        eap_item.descricao if eap_item else p.cpu_id,
        eap_item.unidade if eap_item else "un",
        p.quantitativo,
        p.produtividade_catalogo,
        p.beta_praticabilidade,
    ]
    if has_crit:
        vals.append(classe or "—")
    return vals


_FORMATOS = {4: "#,##0.##", 5: "#,##0.0000", 6: "0.0000"}


def _xl_plan_write_data_row(ws: Any, row: int, vals: list[Any], row_fill: Any) -> None:
    """Write one planning row with numeric formatting."""
    for col, v in enumerate(vals, 1):
        cell = ws.cell(row=row, column=col, value=v)
        cell.fill = row_fill
        cell.border = _border()
        if col in _FORMATOS:
            cell.number_format = _FORMATOS[col]
            cell.alignment = _align("right")
        else:
            cell.alignment = _align("left")


def render_planejamento_ml(wb: Workbook, canonical: CanonicalModel) -> None:
    """PLANEJAMENTO — EAP ordenada topologicamente, registro físico por item (#234, P23 N53).

    Colunas (sem criticidade = 6, com criticidade = 7): Item ID, Descrição, Un.,
    Quantitativo, ρ_i catálogo (un/h), β_i e Criticidade (se disponível). Os componentes
    de catálogo s/BDI em float e o nome `TOTAL_SEM_BDI` saíram; o custo de catálogo
    por item é só o envelope exato do P21 (N22).
    """
    ws = wb.create_sheet("PLANEJAMENTO")

    criticidade_lookup: dict[str, str] = {}
    if canonical.cost_criticality_report is not None:
        for prof in canonical.cost_criticality_report.atividades:
            criticidade_lookup[prof.atividade_id] = prof.classe
    has_crit = bool(criticidade_lookup)

    _CRIT_HEX = {"A+": "FF4444", "A": "FFA500", "B": "FFFF33"}

    # Ordenação topológica pelo campo EapItem.ordem
    eap_ordem: dict[str, int] = {e.item_id: (e.ordem if e.ordem is not None else 9999) for e in canonical.eap}
    eap_by_id = {e.item_id: e for e in canonical.eap}
    planejamento_sorted = sorted(canonical.planejamento, key=lambda p: eap_ordem.get(p.item_id, 9999))

    NCOLS = 7 if has_crit else 6
    _set_col_widths(ws, [12, 42, 6, 13, 16, 10, 12][:NCOLS])

    row = 1
    _title_row(ws, row, "PLANEJAMENTO — REGISTRO FÍSICO POR EAP", NCOLS)
    row += 1

    headers = ["Item ID", "Descrição", "Un.", "Quantitativo", "ρ_i catálogo (un/h)", "β_i"]
    if has_crit:
        headers.append("Criticidade")
    _header_row(ws, row, headers)
    row += 1
    _freeze(ws, f"C{row}")

    for i, p in enumerate(planejamento_sorted):
        classe = criticidade_lookup.get(p.item_id) if has_crit else None
        vals = _xl_plan_row_vals(p, eap_by_id.get(p.item_id), classe, has_crit)
        _xl_plan_write_data_row(ws, row, vals, _xl_plan_row_fill(i, classe, _CRIT_HEX))
        row += 1
    if not planejamento_sorted:
        ws.cell(row=row, column=1, value="Sem itens planejados.").font = _font(italic=True, size=9)
    _auto_fit_columns(ws)
