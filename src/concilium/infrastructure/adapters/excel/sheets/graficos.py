from __future__ import annotations

from ..styles import (
    _C,
    _auto_fit_columns,
    _border,
    _fill,
    _font,
    _header_row,
    _set_col_widths,
    _title_row,
)


def _rcf_build_analise(canonical):
    from concilium.domain.services.campaign.campanha_equipamento_builder import CampanhaEquipamentoBuilder

    analise = getattr(canonical, "analise_campanhas", None)
    if analise is None:
        try:
            analise = CampanhaEquipamentoBuilder().build(canonical)
        except Exception:
            analise = None
    return analise


def _rcf_render_unavailable_message(ws, row: int) -> int:
    ws.cell(row=row, column=1, value="Campanhas de permanencia nao disponiveis para este projeto.").font = _font(
        italic=True, size=9
    )
    return row + 2


def _rcf_render_summary_line(ws, row: int, analise) -> int:
    # #234 (P23 N38): sem economia/standby em float (custo legado do equipamento).
    ws.cell(
        row=row,
        column=1,
        value=f"Campanhas: {analise.n_campanhas}  |  Custos e economia: não avaliados (P23 N38).",
    ).font = _font(italic=True, size=9)
    return row + 2


def _rcf_equip_coverage_counts(canonical) -> tuple[int, int]:
    n_equip_tipos = len(
        {
            str(e.equip_id)
            for eq in (canonical.equipes_diretas or [])
            for e in (eq.equipamentos or [])
            if getattr(e, "equip_id", "")
        }
    )
    n_ativ_com_equip = sum(1 for eq in (canonical.equipes_diretas or []) if (eq.equipamentos or []))
    return n_equip_tipos, n_ativ_com_equip


def _rcf_render_zero_campanhas_message(ws, row: int, canonical, analise) -> int:
    if analise.n_campanhas != 0:
        return row
    n_equip_tipos, n_ativ_com_equip = _rcf_equip_coverage_counts(canonical)
    ws.cell(
        row=row,
        column=1,
        value=(
            "Nenhuma campanha detectada. Interpretação: cronograma sem gaps elegíveis para compartilhamento "
            f"(tipos equip.: {n_equip_tipos}; atividades com equipamento: {n_ativ_com_equip})."
        ),
    ).font = _font(italic=True, size=9)
    return row + 2


def _rcf_render_table_header(ws, row: int) -> int:
    _header_row(
        ws,
        row,
        [
            "Instancia",
            "Tipo Equip.",
            "Sem. Entrada",
            "Sem. Saida",
            "Sem. Ativas",
            "Sem. Standby",
            "Atividades",
        ],
    )
    row += 1
    ws.freeze_panes = f"A{row}"
    return row


def _rcf_render_campaign_row(ws, row: int, camp, fill) -> None:
    for j, v in enumerate(
        [
            camp.instancia_id,
            camp.tipo_id,
            camp.semana_entrada,
            camp.semana_saida,
            camp.semanas_ativas,
            camp.semanas_standby,
            " | ".join(camp.atividades),
        ],
        1,
    ):
        cell = ws.cell(row=row, column=j, value=v)
        cell.fill = fill
        cell.border = _border()


def _rcf_render_campaign_rows(ws, row: int, analise) -> int:
    fills = [_fill(_C["white"]), _fill(_C["row_alt"])]
    for i, camp in enumerate(analise.campanhas):
        _rcf_render_campaign_row(ws, row, camp, fills[i % 2])
        row += 1
    return row


def _rcf_render_analise(ws, row: int, canonical, analise, ncols: int) -> int:
    row = _rcf_render_summary_line(ws, row, analise)
    row = _rcf_render_zero_campanhas_message(ws, row, canonical, analise)
    row = _rcf_render_table_header(ws, row)
    # Os alertas VAL-CAMP-01 comparavam custos em float de standby e dismissal (#234, N38).
    _ = ncols
    return _rcf_render_campaign_rows(ws, row, analise)


def render_campanha_frota(wb, canonical) -> None:
    """CAMPANHA.FROTA — Plano de campanhas de permanência de equipamentos (ADR-059)."""
    analise = _rcf_build_analise(canonical)

    ws = wb.create_sheet("CAMPANHA.FROTA")
    NCOLS = 7
    _set_col_widths(ws, [22, 14, 10, 10, 10, 10, 30])
    row = 1
    _title_row(ws, row, "CAMPANHAS DE PERMANENCIA DE EQUIPAMENTOS (ADR-059)", NCOLS)
    row += 1
    if analise is None:
        row = _rcf_render_unavailable_message(ws, row)
    else:
        row = _rcf_render_analise(ws, row, canonical, analise, NCOLS)

    _auto_fit_columns(ws)
