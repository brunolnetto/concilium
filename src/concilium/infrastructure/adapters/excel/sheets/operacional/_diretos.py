"""Excel adapter — aba OPERACIONAL — render_diretos (equipes diretas: mão de obra, equipamento, material)."""

from __future__ import annotations

from openpyxl import Workbook
from openpyxl.styles import PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from concilium.domain.models.canonical import CanonicalModel, EquipeDireta

from ...helpers import _find_eap_item
from ...styles import (
    _C,
    _auto_fit_columns,
    _fill,
    _freeze,
    _header_row,
    _label,
    _section_row,
    _set_col_widths,
    _title_row,
)


def _xl_diretos_labor(
    ws: Worksheet, row: int, eq: EquipeDireta, fill_base: PatternFill | None, PAPEL_COLOR: dict
) -> int:
    for func in eq.funcoes:
        papel = getattr(func, "papel", "direto") or "direto"
        papel_color = PAPEL_COLOR.get(papel, _C["preto"])
        _label(ws, row, 1, "MÃO DE OBRA", fill_base)
        _label(ws, row, 2, func.funcao_id, fill_base)
        _label(ws, row, 3, func.descricao or func.funcao_id, fill_base)
        _label(ws, row, 4, papel.upper(), fill_base, bold=True, color=papel_color, align="center")
        _label(ws, row, 5, func.num_pessoas, fill_base, align="right")
        _label(ws, row, 6, round(eq.permanencia_meses, 2), fill_base, align="right")
        row += 1
    return row


def _xl_diretos_equip(ws: Worksheet, row: int, eq: EquipeDireta, fill_base: PatternFill | None) -> int:
    for equip in eq.equipamentos:
        n_un = getattr(equip, "num_unidades", 1) or 1
        _label(ws, row, 1, "EQUIPAMENTO", fill_base)
        _label(ws, row, 2, equip.equip_id, fill_base)
        _label(ws, row, 3, getattr(equip, "descricao", equip.equip_id), fill_base)
        _label(ws, row, 4, "—", fill_base, align="center")
        _label(ws, row, 5, n_un, fill_base, align="right")
        _label(ws, row, 6, round(eq.permanencia_meses, 2), fill_base, align="right")
        row += 1
        consumo = getattr(equip, "consumo_litros_hora", None) or 0.0
        if consumo > 0:  # #234: linha física de combustível (L/h), não mais o custo em float
            _label(ws, row, 1, "COMBUSTÍVEL", fill_base, bold=False, color=_C["orange"])
            _label(ws, row, 2, equip.equip_id, fill_base)
            _label(ws, row, 3, f"Diesel S-10 ({consumo:.1f} L/h)", fill_base)
            _label(ws, row, 4, "—", fill_base, align="center")
            _label(ws, row, 5, n_un, fill_base, align="right")
            _label(ws, row, 6, round(eq.permanencia_meses, 2), fill_base, align="right")
            row += 1
    return row


def render_diretos(wb: Workbook, canonical: CanonicalModel) -> None:
    """DIRETOS — composição física por item EAP: mão de obra (com papel), equipamento e
    combustível (L/h).

    #234 (P23 N38): sem custos em float da equipe, subtotais, total nem o nome definido
    ``TOTAL_DIRETO``; o custo direto exato está em RESULTADO (ledger exato).
    """
    ws = wb.create_sheet("DIRETOS.DET")
    NCOLS = 6
    _set_col_widths(ws, [14, 20, 36, 10, 6, 10])
    _freeze(ws, "A3")
    row = 1
    _title_row(ws, row, "DIRETOS — EQUIPES E RECURSOS", NCOLS)
    row += 1
    _header_row(ws, row, ["Tipo", "Código", "Descrição", "Papel", "Qtd", "Perm. (meses)"])
    row += 1
    ws.freeze_panes = f"A{row}"
    _PAPEL_COLOR = {"direto": _C["verde"], "indireto": _C["nav_md"], "gestao": _C["orange"]}
    for i_eq, eq in enumerate(canonical.equipes_diretas):
        eap_item = _find_eap_item(canonical.eap, eq.item_id)
        descricao_item = eap_item.descricao if eap_item else eq.item_id
        _section_row(ws, row, f"{eq.item_id} — {descricao_item}", NCOLS)
        row += 1
        fill_base = _fill(_C["white"]) if i_eq % 2 == 0 else _fill(_C["row_alt"])
        row = _xl_diretos_labor(ws, row, eq, fill_base, _PAPEL_COLOR)
        row = _xl_diretos_equip(ws, row, eq, fill_base)
    _auto_fit_columns(ws)
