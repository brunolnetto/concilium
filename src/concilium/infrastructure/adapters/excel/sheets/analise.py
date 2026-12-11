from __future__ import annotations

from openpyxl import Workbook
from openpyxl.styles import PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from concilium.domain.models.canonical import CanonicalModel, EquipeDireta, ScheduledActivityCanonical

from ..styles import (
    _C,
    _align,
    _border,
    _fill,
    _font,
    _freeze,
    _header_row,
    _label,
    _set_col_widths,
    _title_row,
)
from .operacional import _wk_label


def _compute_equip_min_units(eq: EquipeDireta) -> int:
    """Normalize by minimum equipment unit count to recover composite-front count."""
    if not eq.equipamentos:
        return 1
    return min(
        (e.num_unidades for e in eq.equipamentos if (e.num_unidades or 0) > 0),
        default=1,
    )


def _aggregate_equip_demand(
    act: ScheduledActivityCanonical, eq: EquipeDireta, all_weeks: list, equip_data: dict
) -> None:
    """Accumulate equipment demand from one scheduled activity into equip_data."""
    _min_units = _compute_equip_min_units(eq)
    for equip in eq.equipamentos:
        if equip.equip_id not in equip_data:
            equip_data[equip.equip_id] = {
                "descricao": getattr(equip, "descricao", equip.equip_id) or equip.equip_id,
                "per_week": {wk: 0 for wk in all_weeks},
            }
        for wk, dist in act.distribuicao_semanal.items():
            n = getattr(dist, "num_equipes", 0)
            if n > 0 and wk in equip_data[equip.equip_id]["per_week"]:
                equip_data[equip.equip_id]["per_week"][wk] += round((n / _min_units) * equip.num_unidades)


def _write_hist_data_row(
    ws: Worksheet,
    row: int,
    id_key: str,
    data: dict,
    unit_label: str,
    all_weeks: list,
    fill: PatternFill,
    week_totals: dict,
) -> None:
    _label(ws, row, 1, id_key, fill)
    _label(ws, row, 2, data["descricao"], fill)
    _label(ws, row, 3, unit_label, fill, align="center")
    for j, wk in enumerate(all_weeks):
        v = data["per_week"].get(wk, 0)
        cell = ws.cell(row=row, column=4 + j, value=v if v > 0 else None)
        cell.fill = fill
        cell.border = _border()
        if v > 0:
            cell.alignment = _align("right")
            cell.number_format = "0"
        week_totals[wk] += v


def _write_hist_totals_row(ws: Worksheet, row: int, all_weeks: list, fill_tot: PatternFill, week_totals: dict) -> None:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
    cell = ws.cell(row=row, column=1, value="TOTAL SEMANAL")
    cell.fill = fill_tot
    cell.font = _font(bold=True, color=_C["white"])
    cell.alignment = _align("right")
    cell.border = _border()
    for j, wk in enumerate(all_weeks):
        v = week_totals[wk]
        cell = ws.cell(row=row, column=4 + j, value=v if v > 0 else None)
        cell.fill = fill_tot
        cell.border = _border()
        if v > 0:
            cell.font = _font(bold=True, color=_C["white"])
            cell.alignment = _align("right")
            cell.number_format = "0"


def render_histograma_eq(wb: Workbook, canonical: CanonicalModel) -> None:
    """ANALISE.HIST_EQUIP — Demanda semanal de equipamentos (un. × semana ISO)."""
    ws = wb.create_sheet("ANALISE.HIST_EQUIP")
    acts = canonical.cronograma.scheduled_activities if canonical.cronograma else []
    all_weeks = sorted({w for act in acts for w in act.distribuicao_semanal})
    if not all_weeks:
        ws.cell(row=1, column=1).value = "Sem dados de cronograma."
        return
    equipe_by_item = {eq.item_id: eq for eq in canonical.equipes_diretas}
    equip_data: dict[str, dict] = {}
    for act in acts:
        eq = equipe_by_item.get(act.activity_id)
        if eq is None:
            continue
        _aggregate_equip_demand(act, eq, all_weeks, equip_data)
    NCOLS = 3 + len(all_weeks)
    _set_col_widths(ws, [14, 32, 6] + [10] * len(all_weeks))
    _freeze(ws, "D3")
    row = 1
    _title_row(ws, row, "HISTOGRAMA DE EQUIPAMENTOS — DEMANDA SEMANAL (UN.)", NCOLS)
    row += 1
    _header_row(ws, row, ["Equip. ID", "Descrição", "Un."] + list(map(_wk_label, all_weeks)))
    row += 1
    ws.freeze_panes = f"D{row}"
    fill_colors = [_fill(_C["white"]), _fill(_C["row_alt"])]
    week_totals = dict.fromkeys(all_weeks, 0)
    for i, (eid, data) in enumerate(sorted(equip_data.items())):
        fill = fill_colors[i % 2]
        _write_hist_data_row(ws, row, eid, data, "un", all_weeks, fill, week_totals)
        row += 1
    row += 1
    _write_hist_totals_row(ws, row, all_weeks, _fill(_C["nav_dk"]), week_totals)


def _aggregate_labor_demand(
    act: ScheduledActivityCanonical, eq: EquipeDireta, all_weeks: list, func_data: dict
) -> None:
    """Accumulate labor demand from one scheduled activity into func_data."""
    _min_units = _compute_equip_min_units(eq)
    for func in eq.funcoes:
        if func.funcao_id not in func_data:
            func_data[func.funcao_id] = {
                "descricao": func.descricao or func.funcao_id,
                "per_week": {wk: 0 for wk in all_weeks},
            }
        for wk, dist in act.distribuicao_semanal.items():
            n = getattr(dist, "num_equipes", 0)
            if n > 0 and wk in func_data[func.funcao_id]["per_week"]:
                func_data[func.funcao_id]["per_week"][wk] += round((n / _min_units) * func.num_pessoas)


def render_histograma_mo(wb: Workbook, canonical: CanonicalModel) -> None:
    """ANALISE.HIST_MAO_OBRA — Demanda semanal de mão de obra (pessoas × semana ISO)."""
    ws = wb.create_sheet("ANALISE.HIST_MAO_OBRA")
    acts = canonical.cronograma.scheduled_activities if canonical.cronograma else []
    all_weeks = sorted({w for act in acts for w in act.distribuicao_semanal})
    if not all_weeks:
        ws.cell(row=1, column=1).value = "Sem dados de cronograma."
        return
    equipe_by_item = {eq.item_id: eq for eq in canonical.equipes_diretas}
    func_data: dict[str, dict] = {}
    for act in acts:
        eq = equipe_by_item.get(act.activity_id)
        if eq is None:
            continue
        _aggregate_labor_demand(act, eq, all_weeks, func_data)
    NCOLS = 3 + len(all_weeks)
    _set_col_widths(ws, [20, 32, 6] + [10] * len(all_weeks))
    _freeze(ws, "D3")
    row = 1
    _title_row(ws, row, "HISTOGRAMA DE MÃO DE OBRA — DEMANDA SEMANAL (PESSOAS)", NCOLS)
    row += 1
    _header_row(ws, row, ["Função ID", "Descrição", "Un."] + list(map(_wk_label, all_weeks)))
    row += 1
    ws.freeze_panes = f"D{row}"
    fill_colors = [_fill(_C["white"]), _fill(_C["row_alt"])]
    week_totals = dict.fromkeys(all_weeks, 0)
    for i, (fid, data) in enumerate(sorted(func_data.items())):
        fill = fill_colors[i % 2]
        _write_hist_data_row(ws, row, fid, data, "pax", all_weeks, fill, week_totals)
        row += 1
    row += 1
    _write_hist_totals_row(ws, row, all_weeks, _fill(_C["nav_dk"]), week_totals)


def render_curva_abc(wb, canonical) -> None:
    """ANALISE.CURVA_ABC — curva ABC exata por insumo de custo direto (P23 N15, #230).

    Derivada dos lançamentos exatos do P20; fora do estado ``AVALIADO`` só o aviso.
    Cada linha traz o valor exato (racional) ao lado do valor de exibição.
    """
    from concilium.application.scheduling.exact_abc_curve import build_exact_abc_curve
    from concilium.application.scheduling.exact_financial_view import display_float

    curva = build_exact_abc_curve(canonical)
    ws = wb.create_sheet("ANALISE.CURVA_ABC")
    NCOLS = 9
    _set_col_widths(ws, [8, 30, 10, 18, 12, 12, 8, 34, 22])
    row = 1
    _title_row(ws, row, "CURVA ABC EXATA POR INSUMO — CUSTO DIRETO DO LEDGER (P23 N15)", NCOLS)
    row += 2
    if curva["status"] != "AVALIADO":
        ws.cell(row=row, column=1, value="NÃO AVALIADO — nenhum valor é exibido (P23 N15).").font = _font(bold=True)
        for motivo in curva.get("motivos") or [{"message": "Motivo não registrado."}]:
            row += 1
            detalhe = f" ({motivo['detail']})" if motivo.get("detail") else ""
            ws.cell(row=row, column=1, value=f"{motivo.get('message') or motivo.get('code')}{detalhe}")
        return
    limiares = curva["limiares"]
    classes = curva["classes"]
    ws.cell(
        row=row,
        column=1,
        value=(
            f"Custo direto exato: {curva['total_direto']}  |  limiares A ≤ {limiares['a']}, B ≤ {limiares['b']}  |  "
            f"A: {classes['A']['n']}  B: {classes['B']['n']}  C: {classes['C']['n']}"
        ),
    ).font = _font(italic=True, size=9)
    row += 2
    _header_row(
        ws,
        row,
        ["#", "Insumo", "Categoria", "Valor (R$)", "% Custo", "% Acumulado", "Classe", "Naturezas", "Valor exato"],
    )
    row += 1
    ws.freeze_panes = f"A{row}"
    fills = [_fill(_C["white"]), _fill(_C["row_alt"])]
    classe_colors = {"A": _C["vermelho"], "B": _C["amarelo"], "C": _C["verde"]}
    for i, item in enumerate(curva["itens"]):
        fill = fills[i % 2]
        valores = [
            item["posicao"],
            item["source"],
            item["categoria"],
            display_float(item["valor"]),
            display_float(item["participacao"]),
            display_float(item["acumulada"]),
            item["classe"],
            ", ".join(item["naturezas"]),
            item["valor"],
        ]
        for j, v in enumerate(valores, 1):
            cell = ws.cell(row=row, column=j, value=v)
            cell.fill = fill
            cell.border = _border()
            if j == 4:
                cell.number_format = "R$ #,##0.00"
            if j in (5, 6):
                cell.number_format = "0.00%"
                cell.alignment = _align("right")
            if j == 7:
                cell.font = _font(bold=True, color=classe_colors.get(str(v), _C["preto"]))
                cell.alignment = _align("center")
        row += 1
    ws.cell(row=row + 1, column=1, value="Valores aproximados para exibição dos racionais exatos.").font = _font(
        italic=True, size=9
    )


def render_s_curve(wb, canonical) -> None:
    """ANALISE.S_CURVE — curva S de custo exata, semana a semana (P23 N16, #231).

    Derivada dos saldos semanais exatos do P20; fora do estado ``AVALIADO`` só o aviso.
    """
    from concilium.application.scheduling.exact_financial_view import display_float
    from concilium.application.scheduling.exact_s_curve import build_exact_s_curve

    curva = build_exact_s_curve(canonical)
    ws = wb.create_sheet("ANALISE.S_CURVE")
    NCOLS = 8
    _set_col_widths(ws, [12, 16, 16, 16, 18, 12, 40, 22])
    row = 1
    _title_row(ws, row, "CURVA S DE CUSTO EXATA — SALDOS SEMANAIS DO P20 (P23 N16)", NCOLS)
    row += 2
    if curva["status"] != "AVALIADO":
        ws.cell(row=row, column=1, value="NÃO AVALIADO — nenhum valor é exibido (P23 N16).").font = _font(bold=True)
        for motivo in curva.get("motivos") or [{"message": "Motivo não registrado."}]:
            row += 1
            detalhe = f" ({motivo['detail']})" if motivo.get("detail") else ""
            ws.cell(row=row, column=1, value=f"{motivo.get('message') or motivo.get('code')}{detalhe}")
        return
    ws.cell(
        row=row,
        column=1,
        value=(
            f"Custo total exato: {curva['total']}  |  direto: {curva['total_direto']}  |  "
            f"indireto: {curva['total_indireto']}  |  semanas: {curva['n_semanas']}"
        ),
    ).font = _font(italic=True, size=9)
    row += 2
    _header_row(
        ws,
        row,
        ["Semana", "Direto (R$)", "Indireto (R$)", "Custo (R$)", "Acumulado (R$)", "% Acum.", "Por categoria",
         "Acumulado exato"],
    )
    row += 1
    ws.freeze_panes = f"A{row}"
    fills = [_fill(_C["white"]), _fill(_C["row_alt"])]
    for i, semana in enumerate(curva["semanas"]):
        fill = fills[i % 2]
        valores = [
            semana["semana"],
            display_float(semana["direto"]),
            display_float(semana["indireto"]),
            display_float(semana["custo"]),
            display_float(semana["acumulado"]),
            display_float(semana["pct_acumulado"]),
            ", ".join(f"{k} {v}" for k, v in semana["por_categoria"].items()),
            semana["acumulado"],
        ]
        for j, v in enumerate(valores, 1):
            cell = ws.cell(row=row, column=j, value=v)
            cell.fill = fill
            cell.border = _border()
            if j in (2, 3, 4, 5):
                cell.number_format = "R$ #,##0.00"
            if j == 6:
                cell.number_format = "0.00%"
                cell.alignment = _align("right")
        row += 1
    ws.cell(row=row + 1, column=1, value="Valores aproximados para exibição dos racionais exatos.").font = _font(
        italic=True, size=9
    )


def render_fluxo_caixa(wb, canonical) -> None:
    """ANALISE.FC_CAIXA — fluxo de caixa exato (P23 N17, #231).

    Despesa = curva S exata por mês; receita = parcelas iguais do preço certificado com um
    mês de defasagem. Fora do estado ``AVALIADO`` só o aviso.
    """
    from concilium.application.scheduling.exact_cash_flow import build_exact_cash_flow
    from concilium.application.scheduling.exact_financial_view import display_float

    fluxo = build_exact_cash_flow(canonical)
    ws = wb.create_sheet("ANALISE.FC_CAIXA")
    NCOLS = 8
    _set_col_widths(ws, [10, 16, 16, 16, 18, 18, 18, 22])
    row = 1
    _title_row(ws, row, "FLUXO DE CAIXA EXATO — PARCELAS DO PREÇO CERTIFICADO (P23 N17)", NCOLS)
    row += 2
    if fluxo["status"] != "AVALIADO":
        ws.cell(row=row, column=1, value="NÃO AVALIADO — nenhum valor é exibido (P23 N17).").font = _font(bold=True)
        for motivo in fluxo.get("motivos") or [{"message": "Motivo não registrado."}]:
            row += 1
            detalhe = f" ({motivo['detail']})" if motivo.get("detail") else ""
            ws.cell(row=row, column=1, value=f"{motivo.get('message') or motivo.get('code')}{detalhe}")
        return
    metricas = [
        ("Preço certificado (exato)", fluxo["preco"]),
        ("Custo total (exato)", fluxo["custo_total"]),
        ("Meses de execução", fluxo["n_meses_execucao"]),
        ("Parcela mensal (meses 2 a n+1, exata)", fluxo["parcela"]),
        ("Exposição máxima (exata)", fluxo["exposicao_maxima"]),
        ("Mês da exposição máxima", fluxo["mes_exposicao_maxima"] or "—"),
        ("Saldo final (exato)", fluxo["saldo_final"]),
    ]
    for label, valor in metricas:
        ws.cell(row=row, column=1, value=label).font = _font(bold=True)
        ws.cell(row=row, column=4, value=valor)
        row += 1
    row += 1
    _header_row(
        ws,
        row,
        ["Mês", "Receita (R$)", "Despesa (R$)", "Saldo (R$)", "Rec. acum. (R$)", "Saldo acum. (R$)",
         "Exposição (R$)", "Exposição exata"],
    )
    row += 1
    ws.freeze_panes = f"A{row}"
    fills = [_fill(_C["white"]), _fill(_C["row_alt"])]
    for i, mes in enumerate(fluxo["meses"]):
        fill = fills[i % 2]
        valores = [
            mes["mes"],
            display_float(mes["receita"]),
            display_float(mes["despesa"]),
            display_float(mes["saldo"]),
            display_float(mes["receita_acumulada"]),
            display_float(mes["saldo_acumulado"]),
            display_float(mes["exposicao"]),
            mes["exposicao"],
        ]
        for j, v in enumerate(valores, 1):
            cell = ws.cell(row=row, column=j, value=v)
            cell.fill = fill
            cell.border = _border()
            if 2 <= j <= 7:
                cell.number_format = "R$ #,##0.00"
        row += 1
    ws.cell(row=row + 1, column=1, value="Valores aproximados para exibição dos racionais exatos.").font = _font(
        italic=True, size=9
    )


def render_cubo_comp(wb, canonical) -> None:
    """CUBO.COMP — composição exata do preço por categoria e por atividade (P23 N18, #232).

    Cada linha é uma face do cubo exato (custo e camadas TCU proporcionais ao custo);
    fora do estado ``AVALIADO`` só o aviso.
    """
    from concilium.application.scheduling.exact_cube import build_exact_cube, cube_face
    from concilium.application.scheduling.exact_financial_view import display_float

    cubo = build_exact_cube(canonical)
    ws = wb.create_sheet("CUBO.COMP")
    NCOLS = 4
    _set_col_widths(ws, [30, 18, 18, 24])
    row = 1
    _title_row(ws, row, "CUBO — COMPOSIÇÃO EXATA DO PREÇO (P23 N18)", NCOLS)
    row += 2
    if cubo["status"] != "AVALIADO":
        ws.cell(row=row, column=1, value="NÃO AVALIADO — nenhum valor é exibido (P23 N18).").font = _font(bold=True)
        for motivo in cubo.get("motivos") or [{"message": "Motivo não registrado."}]:
            row += 1
            detalhe = f" ({motivo['detail']})" if motivo.get("detail") else ""
            ws.cell(row=row, column=1, value=f"{motivo.get('message') or motivo.get('code')}{detalhe}")
        return
    ws.cell(
        row=row,
        column=1,
        value=f"Custo total exato: {cubo['total_custo']}  |  preço exato: {cubo['total_preco']}  |  "
        f"células: {cubo['n_celulas']}",
    ).font = _font(italic=True, size=9)
    row += 2
    fills = [_fill(_C["white"]), _fill(_C["row_alt"])]
    for face, titulo, chave in (
        ("categoria_componente", "POR CATEGORIA", "categoria"),
        ("atividade_componente", "POR ATIVIDADE", "atividade"),
    ):
        _title_row(ws, row, titulo, NCOLS)
        row += 1
        _header_row(ws, row, [chave.capitalize(), "Componente", "Valor (R$)", "Valor exato"])
        row += 1
        for i, linha in enumerate(cube_face(cubo, face, top_n=100_000)):
            valores = [linha[chave], linha["componente"], display_float(linha["valor"]), linha["valor"]]
            for j, v in enumerate(valores, 1):
                cell = ws.cell(row=row, column=j, value=v)
                cell.fill = fills[i % 2]
                cell.border = _border()
                if j == 3:
                    cell.number_format = "R$ #,##0.00"
            row += 1
        row += 1
    ws.cell(row=row, column=1, value="Valores aproximados para exibição dos racionais exatos.").font = _font(
        italic=True, size=9
    )


def render_equilibrio(wb, canonical) -> None:
    """EQUILIBRIO — ponto de equilíbrio por item exato (P23 N24, #257).

    Custo exato do item (N20) contra o envelope de catálogo (N22): gap, R_i com estado,
    alocação e PUs. Fora do estado ``AVALIADO`` só o aviso e os motivos. Gap e R_i
    exatos (racionais) ao lado dos valores de exibição.
    """
    from concilium.application.scheduling.exact_break_even import build_exact_break_even
    from concilium.application.scheduling.exact_financial_view import display_float

    pe = build_exact_break_even(canonical)
    ws = wb.create_sheet("EQUILIBRIO")
    NCOLS = 12
    _set_col_widths(ws, [14, 12, 18, 18, 16, 9, 9, 16, 14, 14, 26, 18])
    row = 1
    _title_row(ws, row, "PONTO DE EQUILÍBRIO POR ITEM — CUSTO EXATO × CATÁLOGO (P23 N24)", NCOLS)
    row += 2
    if pe["status"] != "AVALIADO":
        ws.cell(row=row, column=1, value="NÃO AVALIADO — nenhum valor é exibido (P23 N24).").font = _font(bold=True)
        for motivo in pe.get("motivos") or [{"message": "Motivo não registrado."}]:
            row += 1
            detalhe = f" ({motivo['detail']})" if motivo.get("detail") else ""
            ws.cell(row=row, column=1, value=f"{motivo.get('message') or motivo.get('code')}{detalhe}")
        return
    ws.cell(
        row=row,
        column=1,
        value="gap = custo − catálogo (positivo = mais caro que o catálogo); R = custo / catálogo: "
        "OK ≤ 1,25 < AVISO ≤ 1,5 < ERRO. Alocação = standby + mob/desmob.",
    ).font = _font(italic=True, size=9)
    row += 2
    _header_row(
        ws,
        row,
        ["Item", "Quantidade", "Custo (R$)", "Catálogo (R$)", "Gap (R$)", "R", "Estado", "Alocação (R$)",
         "PU catálogo", "PU operacional", "Gap exato", "R exato"],
    )
    row += 1
    ws.freeze_panes = f"A{row}"
    fills = [_fill(_C["white"]), _fill(_C["row_alt"])]
    cores = {"OK": _C["verde"], "AVISO": _C["amarelo"], "ERRO": _C["vermelho"]}
    linhas = [*pe["itens"], {"item": "TOTAL", "quantidade": None, **pe["totais"]}]
    for i, item in enumerate(linhas):
        fill = fills[i % 2]
        total = item["item"] == "TOTAL"
        valores = [
            item["item"],
            display_float(item["quantidade"]) if item.get("quantidade") else None,
            display_float(item["custo"]),
            display_float(item["catalogo"]),
            display_float(item["gap"]),
            display_float(item["razao"]),
            item["estado"],
            display_float(item["alocacao"]),
            display_float(item["pu_catalogo"]) if item.get("pu_catalogo") else None,
            display_float(item["pu_operacional"]) if item.get("pu_operacional") else None,
            item["gap"],
            item["razao"],
        ]
        for j, v in enumerate(valores, 1):
            cell = ws.cell(row=row, column=j, value=v)
            cell.fill = fill
            cell.border = _border()
            if total:
                cell.font = _font(bold=True)
            if j in (3, 4, 5, 8, 9, 10):
                cell.number_format = "R$ #,##0.00"
            if j == 6:
                cell.number_format = "0.0000"
            if j == 7:
                cell.font = _font(bold=True, color=cores.get(str(v), _C["preto"]))
                cell.alignment = _align("center")
        row += 1
    row = _render_decomposicao(ws, row + 1, pe["decomposicao"], fills)
    row = _render_backtracking(ws, row + 1, pe.get("backtracking") or {})
    ws.cell(row=row + 1, column=1, value="Valores aproximados para exibição dos racionais exatos.").font = _font(
        italic=True, size=9
    )


def _render_backtracking(ws, row: int, backtracking: dict) -> int:
    """Backtracking exato dos itens deficitários (P23 N26, #259, #281); devolve a próxima linha livre."""
    from fractions import Fraction

    from concilium.application.scheduling.exact_break_even_backtracking import CABECALHO

    ws.cell(row=row, column=1, value="BACKTRACKING (P23 N26) — ITENS DEFICITÁRIOS").font = _font(bold=True)
    row += 1
    if backtracking.get("status") != "AVALIADO":
        for motivo in backtracking.get("motivos") or [{"message": "Motivo não registrado."}]:
            detalhe = f" ({motivo['detail']})" if motivo.get("detail") else ""
            ws.cell(row=row, column=1, value=f"Não avaliado: {motivo.get('message') or motivo.get('code')}{detalhe}")
            row += 1
        return row
    _header_row(ws, row, [*CABECALHO, "W* exato"])
    row += 1
    formatos = {2: "R$ #,##0.00", 3: "R$ #,##0.00", 4: "0.0000", 5: "0.0000"}
    for item in backtracking.get("itens") or []:
        valores = [
            item["item"], *(
                float(Fraction(item[k])) if item[k] is not None else "inviável"
                for k in ("gap", "tarifa_efetiva", "frente_semanas", "frente_semanas_estrela")
            ), item["frente_semanas_estrela"] or "inviável",
        ]
        for j, v in enumerate(valores, 1):
            cell = ws.cell(row=row, column=j, value=v)
            cell.border = _border()
            if j in formatos and isinstance(v, float):
                cell.number_format = formatos[j]
        row += 1
    ws.cell(row=row, column=1, value="O catálogo não é ajustado por um plano (P23 N27).").font = _font(
        italic=True, size=9
    )
    return row + 1


def _render_decomposicao(ws, row: int, decomposicao: dict, fills: list) -> int:
    """Decomposição exata do gap por causa (P23 N25, #258); devolve a próxima linha livre."""
    from concilium.application.scheduling.exact_break_even_decomposition import (
        NOTA_BLOCOS,
        ROTULOS,
        ROTULOS_BLOCOS,
    )
    from concilium.application.scheduling.exact_financial_view import display_float

    ws.cell(row=row, column=1, value="DECOMPOSIÇÃO DO GAP (P23 N25) — R$").font = _font(bold=True)
    row += 1
    if decomposicao.get("status") != "AVALIADO":
        for motivo in decomposicao.get("motivos") or [{"message": "Motivo não registrado."}]:
            detalhe = f" ({motivo['detail']})" if motivo.get("detail") else ""
            ws.cell(row=row, column=1, value=f"Não avaliada: {motivo.get('message') or motivo.get('code')}{detalhe}")
            row += 1
        return row
    colunas = decomposicao["colunas"]
    _header_row(ws, row, ["Item", *(ROTULOS[c] for c in colunas)])
    row += 1
    for i, item in enumerate([*decomposicao["itens"], {"item": "TOTAL", **decomposicao["totais"]}]):
        for j, v in enumerate([item["item"], *(display_float(item[c]) for c in colunas)], 1):
            cell = ws.cell(row=row, column=j, value=v)
            cell.fill = fills[i % 2]
            cell.border = _border()
            if j > 1:
                cell.number_format = "R$ #,##0.00"
            if item["item"] == "TOTAL":
                cell.font = _font(bold=True)
        row += 1
    dominante = decomposicao.get("dominante")
    ws.cell(
        row=row, column=1,
        value=f"Causa dominante: {ROTULOS[dominante] if dominante else 'nenhuma (gap não positivo)'}.",
    ).font = _font(italic=True, size=9)
    row += 2
    _header_row(ws, row, ["Item", *ROTULOS_BLOCOS.values()])
    row += 1
    linhas: list[tuple[str, dict[str, str]]] = [(r["item"], r["blocos"]) for r in decomposicao["itens"]]
    for i, (nome, valores) in enumerate([*linhas, ("TOTAL", decomposicao["totais_blocos"])]):
        for j, v in enumerate([nome, *(display_float(valores[b]) for b in ROTULOS_BLOCOS)], 1):
            cell = ws.cell(row=row, column=j, value=v)
            cell.fill = fills[i % 2]
            cell.border = _border()
            if j > 1:
                cell.number_format = "R$ #,##0.00"
            if nome == "TOTAL":
                cell.font = _font(bold=True)
        row += 1
    ws.cell(row=row, column=1, value=NOTA_BLOCOS).font = _font(italic=True, size=9)
    return row + 1
