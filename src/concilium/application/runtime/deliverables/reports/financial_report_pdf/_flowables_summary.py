"""Relatório financeiro PDF (parte extraída de financial_report_pdf.py, grupo _flowables_summary)."""

from __future__ import annotations

from ._text_helpers import _brl, _fmt_localizacao, _safe_text


def _build_header_flowables(resumo: dict, meta: dict, title: str, styles: dict, rl: dict) -> list:
    """Título do relatório + linha de metadados + bloco 'Resumo Executivo'."""
    Paragraph = rl["Paragraph"]
    Spacer = rl["Spacer"]
    mm = rl["mm"]

    proj_nome = _safe_text(resumo.get("projeto", "") or title or "Relatório Financeiro")
    flowables = [Paragraph(f"Relatório Financeiro — {proj_nome}", styles["title"])]

    gerado_em = str(meta.get("gerado_em", ""))[:19].replace("T", " ")
    framework = _safe_text(meta.get("framework", "concilium"))
    flowables.append(
        Paragraph(
            f"Gerado em: {_safe_text(gerado_em)} | Framework: {framework}",
            styles["body"],
        )
    )

    flowables.append(Spacer(1, 2 * mm))
    flowables.append(Paragraph("Resumo Executivo", styles["h2"]))

    tipo_obra_map = {
        "terraplenagem": "Terraplenagem",
        "pavimentacao": "Pavimentação Asfáltica",
        "pavimentação": "Pavimentação Asfáltica",
        "saneamento": "Saneamento Básico",
        "edificacao": "Edificação",
        "edificação": "Edificação",
        "infraestrutura": "Infraestrutura",
    }
    tipo_raw = resumo.get("tipo_obra", "") or ""
    tipo = _safe_text(tipo_obra_map.get(tipo_raw.lower(), tipo_raw or "-"))
    local = _safe_text(_fmt_localizacao(resumo.get("localizacao")))
    descricao = resumo.get("descricao") or resumo.get("objetivo") or ""
    info_lines = f"<b>Projeto:</b> {proj_nome}<br/><b>Tipo de Obra:</b> {tipo}<br/><b>Localização:</b> {local}"
    if descricao:
        info_lines += f"<br/><b>Descrição:</b> {_safe_text(str(descricao))}"
    flowables.append(Paragraph(info_lines, styles["body"]))
    flowables.append(Spacer(1, 1 * mm))
    return flowables


def _build_resultado_financeiro_flowables(resultado: dict, styles: dict, rl: dict, usable_w: float) -> list:
    """Tabela 'Resultado Financeiro' (preço de venda, custos, margem)."""
    Paragraph = rl["Paragraph"]
    Table = rl["Table"]
    TableStyle = rl["TableStyle"]
    KeepTogether = rl["KeepTogether"]
    Spacer = rl["Spacer"]
    colors = rl["colors"]
    mm = rl["mm"]
    st_body = styles["body"]
    st_money = styles["money"]

    from concilium.application.scheduling.exact_financial_document import (
        APROXIMACAO_TEXTO,
        gate_line,
        is_evaluated,
        not_evaluated_lines,
        table_rows,
    )

    # #222: só a seção exata; não avaliado → motivos, nenhum número.
    if not is_evaluated(resultado):
        notice = "<b>Financeiro exato não avaliado.</b> Nenhum valor é exibido sem o ledger exato.<br/>" + "<br/>".join(
            f"• {_safe_text(line)}" for line in not_evaluated_lines(resultado)
        )
        return [KeepTogether([Paragraph("Resultado Financeiro (exato)", styles["h2"]), Paragraph(notice, st_body)])]
    fin_table_data = [[Paragraph("<b>Indicador</b>", st_body), Paragraph("<b>Valor</b>", st_money)]]
    fin_table_data += [
        [Paragraph(_safe_text(label), st_body), Paragraph(_safe_text(shown), st_money)]
        for label, shown, _exact in table_rows(resultado)
    ]

    fin_tbl = Table(fin_table_data, colWidths=[usable_w * 0.62, usable_w * 0.38])
    fin_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9e2ec")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#102a43")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bcccdc")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7fa")]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    # Issue 4: KeepTogether para não separar título da tabela
    footer = Paragraph(_safe_text(f"{gate_line(resultado)}. {APROXIMACAO_TEXTO}"), styles["caption"])
    return [KeepTogether([Paragraph("Resultado Financeiro (exato)", styles["h2"]), Spacer(1, 1 * mm), fin_tbl, footer])]


def _build_viabilidade_flowables(
    ponto_equilibrio: list, styles: dict, rl: dict, usable_w: float, status: dict | None = None
) -> list:
    """'Análise de Viabilidade': ponto de equilíbrio por item exato (P23 N24, #257).

    ``ponto_equilibrio`` são as linhas do relatório e ``status`` o bloco
    ``ponto_equilibrio_status``; fora de ``AVALIADO`` só os motivos, nenhum número.
    """
    from fractions import Fraction

    from concilium.application.scheduling.exact_financial_view import format_money

    Paragraph, Table, TableStyle, colors = rl["Paragraph"], rl["Table"], rl["TableStyle"], rl["colors"]
    status = status or {}
    titulo = Paragraph("Análise de Viabilidade", styles["h2"])
    if status.get("status") != "AVALIADO":
        motivos = [
            str(m.get("message") or m.get("code")) for m in status.get("motivos") or [] if isinstance(m, dict)
        ] or ["motivo não registrado."]
        return [titulo, Paragraph(f"<i>não avaliado</i> (P23 N24): {_safe_text('; '.join(motivos))}", styles["body"])]
    st_body, st_money = styles["body"], styles["money"]
    cab = ["Item", "Custo (R$)", "Catálogo (R$)", "Gap (R$)", "R", "Estado", "Alocação (R$)"]
    data = [[Paragraph(f"<b>{c}</b>", st_body) for c in cab]]
    for row in [*(ponto_equilibrio or []), {"item": "Total", **(status.get("totais") or {})}]:
        razao = f"{float(Fraction(row['razao'])):.4f}".replace(".", ",")
        data.append([
            Paragraph(_safe_text(str(row["item"])), st_body),
            Paragraph(format_money(row["custo"]), st_money),
            Paragraph(format_money(row["catalogo"]), st_money),
            Paragraph(format_money(row["gap"]), st_money),
            Paragraph(razao, st_money),
            Paragraph(_safe_text(str(row["estado"])), st_body),
            Paragraph(format_money(row["alocacao"]), st_money),
        ])
    widths = [0.16, 0.16, 0.16, 0.14, 0.10, 0.10, 0.18]
    tbl = Table(data, colWidths=[usable_w * w for w in widths])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9e2ec")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bcccdc")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7fa")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    nota = Paragraph(
        _safe_text(
            "gap = custo − catálogo (positivo = mais caro que o catálogo); R = custo / catálogo "
            "(OK ≤ 1,25 < AVISO ≤ 1,5 < ERRO); alocação = standby + mob/desmob. "
            "Valores aproximados dos racionais exatos."
        ),
        styles["caption"],
    )
    return [
        titulo, tbl, nota,
        *_decomposicao_flowables(status.get("decomposicao") or {}, styles, rl, usable_w),
        *_backtracking_flowables(status.get("backtracking") or {}, styles, rl, usable_w),
        *_ponte_flowables(status.get("ponte") or {}, styles, rl, usable_w),
    ]


def _ponte_flowables(ponte: dict, styles: dict, rl: dict, usable_w: float) -> list:
    """Ponte exata N1→N4 (P23 N28, #226)."""
    from fractions import Fraction

    from concilium.application.scheduling.exact_bridge import composicao_degrau, linhas_exibicao

    Paragraph, Table, TableStyle, colors = rl["Paragraph"], rl["Table"], rl["TableStyle"], rl["colors"]
    if ponte.get("status") != "AVALIADO":
        motivos = [
            str(m.get("message") or m.get("code")) for m in ponte.get("motivos") or [] if isinstance(m, dict)
        ] or ["motivo não registrado."]
        return [Paragraph(f"<i>Ponte N1→N4 não avaliada</i> (P23 N28): {_safe_text('; '.join(motivos))}",
                          styles["body"])]
    st_body, st_money = styles["body"], styles["money"]
    data = [[Paragraph(f"<b>{c}</b>", st_body) for c in ("Nível", "Degrau (R$)", "Valor (R$)")]]
    data += [
        [Paragraph(_safe_text(rotulo), st_body), Paragraph(passo, st_money), Paragraph(valor, st_money)]
        for rotulo, passo, valor in linhas_exibicao(ponte)
    ]
    tbl = Table(data, colWidths=[usable_w * 0.6, usable_w * 0.2, usable_w * 0.2])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9e2ec")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bcccdc")),
    ]))
    razao = f"{float(Fraction(ponte['razao'])):.4f}".replace(".", ",")
    nota = Paragraph(
        _safe_text(
            "Ponte N1→N4 (P23 N28). " + " | ".join(composicao_degrau(d) for d in ponte["degraus"])
            + f". N4/N1 = {razao} ({ponte['estado']}); o catálogo é a referência imutável (P23 N27)."
        ),
        styles["caption"],
    )
    return [tbl, nota]


def _backtracking_flowables(backtracking: dict, styles: dict, rl: dict, usable_w: float) -> list:
    """Backtracking exato dos itens deficitários (P23 N26, #259, #281)."""
    from concilium.application.scheduling.exact_break_even_backtracking import CABECALHO, linhas_exibicao

    Paragraph, Table, TableStyle, colors = rl["Paragraph"], rl["Table"], rl["TableStyle"], rl["colors"]
    if backtracking.get("status") != "AVALIADO":
        motivos = [
            str(m.get("message") or m.get("code")) for m in backtracking.get("motivos") or [] if isinstance(m, dict)
        ] or ["motivo não registrado."]
        return [Paragraph(f"<i>Backtracking não avaliado</i> (P23 N26): {_safe_text('; '.join(motivos))}",
                          styles["body"])]
    linhas = linhas_exibicao(backtracking)
    if not linhas:
        return [Paragraph("Nenhum item deficitário: não há gap a fechar (P23 N26).", styles["body"])]
    st_body = styles["body"]
    data = [[Paragraph(f"<b>{_safe_text(c)}</b>", st_body) for c in CABECALHO]]
    data += [[Paragraph(_safe_text(v), st_body) for v in linha] for linha in linhas]
    tbl = Table(data, colWidths=[usable_w / len(CABECALHO)] * len(CABECALHO))
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9e2ec")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bcccdc")),
    ]))
    nota = Paragraph(
        _safe_text("W*: máximo de frente-semanas, à tarifa efetiva, com que o item caberia no catálogo "
                   "(alavanca de plano, P23 N26). O catálogo não é ajustado (P23 N27)."),
        styles["caption"],
    )
    return [tbl, nota]


def _decomposicao_flowables(decomposicao: dict, styles: dict, rl: dict, usable_w: float) -> list:
    """Decomposição exata do gap por causa (P23 N25, #258)."""
    from concilium.application.scheduling.exact_break_even_decomposition import (
        NOTA_BLOCOS,
        ROTULOS,
        ROTULOS_BLOCOS,
    )
    from concilium.application.scheduling.exact_financial_view import format_money

    Paragraph, Table, TableStyle, colors = rl["Paragraph"], rl["Table"], rl["TableStyle"], rl["colors"]
    if decomposicao.get("status") != "AVALIADO":
        motivos = [
            str(m.get("message") or m.get("code")) for m in decomposicao.get("motivos") or [] if isinstance(m, dict)
        ] or ["motivo não registrado."]
        return [Paragraph(
            f"<i>Decomposição do gap não avaliada</i> (P23 N25): {_safe_text('; '.join(motivos))}", styles["body"]
        )]
    colunas = decomposicao["colunas"]
    st_body, st_money = styles["body"], styles["money"]
    data = [[Paragraph(f"<b>{_safe_text(c)}</b>", st_body) for c in ["Item", *(ROTULOS[c] for c in colunas)]]]
    for row in [*decomposicao["itens"], {"item": "Total", **decomposicao["totais"]}]:
        data.append([
            Paragraph(_safe_text(str(row["item"])), st_body),
            *(Paragraph(format_money(row[c]), st_money) for c in colunas),
        ])
    largura = usable_w / (len(colunas) + 1)
    tbl = Table(data, colWidths=[largura] * (len(colunas) + 1))
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9e2ec")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bcccdc")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    dominante = decomposicao.get("dominante")
    nota = Paragraph(
        _safe_text(
            "Decomposição do gap por causa (R$, P23 N25). Causa dominante: "
            f"{ROTULOS[dominante] if dominante else 'nenhuma (gap não positivo)'}."
        ),
        styles["caption"],
    )
    dados_blocos = [[Paragraph(f"<b>{_safe_text(c)}</b>", st_body) for c in ["Item", *ROTULOS_BLOCOS.values()]]]
    linhas_blocos: list[tuple[str, dict[str, str]]] = [(r["item"], r["blocos"]) for r in decomposicao["itens"]]
    for item, valores in [*linhas_blocos, ("Total", decomposicao["totais_blocos"])]:
        dados_blocos.append([
            Paragraph(_safe_text(str(item)), st_body),
            *(Paragraph(format_money(valores[b]), st_money) for b in ROTULOS_BLOCOS),
        ])
    tbl_blocos = Table(dados_blocos, colWidths=[usable_w / 4] * 4)
    tbl_blocos.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9e2ec")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bcccdc")),
    ]))
    return [tbl, nota, tbl_blocos, Paragraph(_safe_text(NOTA_BLOCOS), styles["caption"])]


def _distribuicao_totais(planejamento: list) -> tuple[float, float, float, float, float]:
    """Soma os subtotais sem BDI por categoria (MO/EQ/Diesel/Mat) e o total geral."""
    total_mo = sum(float(it.get("subtotal_sem_bdi_mo", 0.0) or 0.0) for it in planejamento)
    total_eq = sum(float(it.get("subtotal_sem_bdi_eq", 0.0) or 0.0) for it in planejamento)
    total_diesel = sum(float(it.get("subtotal_sem_bdi_diesel", 0.0) or 0.0) for it in planejamento)
    total_mat = sum(float(it.get("subtotal_sem_bdi_mat", 0.0) or 0.0) for it in planejamento)
    total_all = total_mo + total_eq + total_diesel + total_mat or 1.0
    return total_mo, total_eq, total_diesel, total_mat, total_all


def _build_distribuicao_flowables(planejamento: list, styles: dict, rl: dict, usable_w: float) -> list:
    """Tabela 'Distribuição de Custos por Tipo de Serviço' (Issue 6b)."""
    if not (isinstance(planejamento, list) and planejamento):
        return []

    Paragraph = rl["Paragraph"]
    Table = rl["Table"]
    TableStyle = rl["TableStyle"]
    KeepTogether = rl["KeepTogether"]
    Spacer = rl["Spacer"]
    colors = rl["colors"]
    ParagraphStyle = rl["ParagraphStyle"]
    mm = rl["mm"]
    base = styles["base"]

    total_mo, total_eq, total_diesel, total_mat, total_all = _distribuicao_totais(planejamento)

    st_small = ParagraphStyle("small2", parent=base["Normal"], fontName="Helvetica", fontSize=8, leading=10)
    st_small_right = ParagraphStyle(
        "small_right2", parent=base["Normal"], fontName="Helvetica", fontSize=8, leading=10, alignment=2
    )

    dist_data = [
        [
            Paragraph("<b>Categoria</b>", st_small),
            Paragraph("<b>Subtotal (R$)</b>", st_small_right),
            Paragraph("<b>Participação (%)</b>", st_small_right),
        ]
    ]
    for label, value in [
        ("Mão de Obra (MO)", total_mo),
        ("Equipamentos (EQ)", total_eq),
        ("Combustível (DIESEL)", total_diesel),
        ("Materiais (MAT)", total_mat),
    ]:
        dist_data.append(
            [
                Paragraph(label, st_small),
                Paragraph(_brl(value), st_small_right),
                Paragraph(f"{100.0 * value / total_all:.1f}%", st_small_right),
            ]
        )

    dist_tbl = Table(
        dist_data,
        colWidths=[usable_w * 0.45, usable_w * 0.30, usable_w * 0.25],
    )
    dist_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9e2ec")),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#bcccdc")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7fa")]),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return [
        KeepTogether(
            [
                Paragraph("Distribuição de Custos por Tipo de Serviço", styles["h2"]),
                Spacer(1, 1 * mm),
                dist_tbl,
            ]
        )
    ]


def _collect_recs_from_list(val: list) -> list[str]:
    """Coleta textos de recomendação de uma lista (str ou dict com descrição/texto/título)."""
    found: list[str] = []
    for v in val:
        if isinstance(v, str) and v.strip():
            found.append(v.strip())
        elif isinstance(v, dict):
            txt = v.get("descricao") or v.get("texto") or v.get("titulo") or ""
            if txt:
                found.append(str(txt).strip())
    return found


def _collect_recs_from_section(sec: dict) -> list[str]:
    """Coleta recomendações de uma seção de ACTIONABLE_INSIGHTS (criticidade/sensibilidade/intervencao)."""
    if not isinstance(sec, dict):
        return []
    found: list[str] = []
    # Try common keys for recommendation text
    for field in ("notas_engenheiro", "recomendacao_primaria", "passos_repair"):
        val = sec.get(field)
        if isinstance(val, str) and val.strip():
            found.append(val.strip())
        elif isinstance(val, list):
            found.extend(_collect_recs_from_list(val))
    return found


def _collect_recomendacoes(actionable_insights: dict) -> list[str]:
    """Reúne as recomendações textuais de todas as seções de ACTIONABLE_INSIGHTS."""
    if not isinstance(actionable_insights, dict):
        return []
    recs: list[str] = []
    for section_key in ("criticidade", "sensibilidade", "intervencao"):
        sec = actionable_insights.get(section_key, {})
        recs.extend(_collect_recs_from_section(sec))
    return recs


def _build_recomendacoes_flowables(actionable_insights: dict, styles: dict, rl: dict) -> list:
    """Bloco 'Recomendações Técnicas' (Issue 6c), no máximo 5 itens."""
    recs = _collect_recomendacoes(actionable_insights)
    if not recs:
        return []

    Paragraph = rl["Paragraph"]
    KeepTogether = rl["KeepTogether"]
    rec_paragraphs: list = [Paragraph("Recomendações Técnicas", styles["h2"])]
    for i, rec in enumerate(recs[:5]):
        rec_paragraphs.append(Paragraph(f"{i + 1}. {_safe_text(rec)}", styles["body"]))
    return [KeepTogether(rec_paragraphs)]
