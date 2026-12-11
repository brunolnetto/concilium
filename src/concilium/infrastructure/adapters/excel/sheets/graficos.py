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


def _rcf_instancias(canonical) -> list:
    """Instâncias de recurso da Skill 05, em ordem de tipo e número (#234, P23 N47)."""
    return sorted(
        getattr(canonical, "instancias_recurso", None) or [],
        key=lambda inst: (str(inst.tipo_id), int(inst.numero)),
    )


def _rcf_render_unavailable_message(ws, row: int) -> int:
    ws.cell(
        row=row,
        column=1,
        value="Sem instâncias de recurso (contrato de pool) para este projeto.",
    ).font = _font(italic=True, size=9)
    return row + 2


def _rcf_render_summary_line(ws, row: int, instancias: list) -> int:
    n_tipos = len({str(inst.tipo_id) for inst in instancias})
    ws.cell(
        row=row,
        column=1,
        value=(
            f"Instâncias: {len(instancias)}  |  Tipos de recurso: {n_tipos}  |  "
            "Permanência física das instâncias do contrato de pool (Skill 05); sem dinheiro."
        ),
    ).font = _font(italic=True, size=9)
    return row + 2


def _rcf_render_table_header(ws, row: int) -> int:
    _header_row(
        ws,
        row,
        [
            "Instancia",
            "Tipo Recurso",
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


def _rcf_render_instance_row(ws, row: int, inst, fill) -> None:
    for j, v in enumerate(
        [
            inst.instancia_id,
            inst.tipo_id,
            inst.semana_mobilizacao or inst.semana_entrada,
            inst.semana_desmobilizacao or inst.semana_saida,
            inst.semanas_ativas,
            inst.semanas_standby,
            " | ".join(inst.atividades_cobertas),
        ],
        1,
    ):
        cell = ws.cell(row=row, column=j, value=v)
        cell.fill = fill
        cell.border = _border()


def render_campanha_frota(wb, canonical) -> None:
    """CAMPANHA.FROTA — permanência física das instâncias de recurso (#234, P23 N47).

    A análise de campanhas ADR-059 (agrupamento pelo custo em float do equipamento) saiu;
    a aba lista as instâncias do contrato de pool da Skill 05, cuja entrada, saída e
    semanas ociosas seguem a tarifa P16 exata (N35) ou, sem ela, nenhuma ociosidade (N40).
    """
    instancias = _rcf_instancias(canonical)
    ws = wb.create_sheet("CAMPANHA.FROTA")
    NCOLS = 7
    _set_col_widths(ws, [22, 22, 10, 10, 10, 10, 30])
    row = 1
    _title_row(ws, row, "PERMANENCIA DAS INSTANCIAS DE RECURSO", NCOLS)
    row += 1
    if not instancias:
        row = _rcf_render_unavailable_message(ws, row)
    else:
        row = _rcf_render_summary_line(ws, row, instancias)
        row = _rcf_render_table_header(ws, row)
        fills = [_fill(_C["white"]), _fill(_C["row_alt"])]
        for i, inst in enumerate(instancias):
            _rcf_render_instance_row(ws, row, inst, fills[i % 2])
            row += 1
    _auto_fit_columns(ws)
