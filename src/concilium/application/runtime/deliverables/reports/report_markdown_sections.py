"""Base sections for financial report generation in Markdown format.

Provides utilities to build structured financial report paragraphs and tables from
canonical resultado (financial summary) and metadata. Handles:
  - Executive summary narrative (identity + financial overview + cost structure)
  - Header section (project name, generation timestamp, framework)
  - Financial metrics table (price, costs, margins, ratios)
  - Formatting of currencies (BRL), percentages, and numeric values

Key sections:
  - Executive Summary: contextual paragraphs (3-part narrative)
  - Header: project identity & metadata
  - Resultado Table: key financial KPIs
  - Cronograma Table: monthly execution schedule
  - Equipes Table: team/labor structure
  - And others (as added to functions below)

All rendering functions return list[str] (lines to join with newline) for
flexible Markdown composition.
"""

from __future__ import annotations

from typing import Any, cast


def _brl(value: Any) -> str:
    """Format numeric value as Brazilian Real (BRL) currency string.

    Handles None, non-numeric, and unparseable inputs gracefully by returning
    str(value) as fallback.
    """
    try:
        return f"R$ {float(value):,.2f}"
    except Exception:
        return str(value)


def _pct(value: Any) -> str:
    """Format numeric value as percentage string with auto-scaling.

    If value is in range [-1.0, 1.0], assumes it's a decimal fraction (0.17 = 17%)
    and multiplies by 100. Otherwise, uses value as-is (e.g., 17.5 = 17.5%).
    Gracefully handles None and unparseable inputs.
    """
    try:
        v = float(value)
        # margem_pct is stored as a decimal fraction (0.17 = 17%); multiply to get display %
        if -1.0 <= v <= 1.0:
            v *= 100
        return f"{v:.1f}%"
    except Exception:
        return str(value)


def _exec_summary_parag1(resumo: dict[str, Any]) -> str:
    """Project identity paragraph for the executive summary."""
    nome = resumo.get("projeto") or "Projeto"
    tipo_obra = resumo.get("tipo_obra") or ""
    localizacao = resumo.get("localizacao") or ""
    periodo = resumo.get("periodo") or ""
    status = resumo.get("status") or ""

    tipo_label = {
        "terraplenagem": "obra de terraplenagem",
        "pavimentacao": "obra de pavimentacao",
        "saneamento": "obra de saneamento",
    }.get(tipo_obra, tipo_obra)
    parag1_parts = [f"O orçamento operacional contempla {tipo_label} denominada **{nome}**"]
    if localizacao:
        parag1_parts.append(f"localizada em {localizacao}")
    if periodo:
        parag1_parts.append(f"com execução prevista para o período {periodo}")
    if status:
        parag1_parts.append(f"(status atual: {status})")
    return ", ".join(parag1_parts[:1]) + (", " + ", ".join(parag1_parts[1:]) if len(parag1_parts) > 1 else "") + "."


def _exec_summary_financeiro(resultado: dict[str, Any]) -> str:
    """Parágrafo financeiro do sumário: números exatos, ou os motivos quando não avaliado (#222)."""
    from concilium.application.scheduling.exact_financial_document import summary_sentence

    return summary_sentence(resultado)


def render_executive_summary(resumo: dict[str, Any], resultado: dict[str, Any]) -> list[str]:
    """Generate executive summary section (Markdown header + 3 paragraphs).

    Combines project identity (parag1), financial overview (parag2), and cost
    structure (parag3). Returns list of Markdown lines for composition into report.
    Gracefully handles missing/invalid data by returning empty list.
    """
    if not isinstance(resumo, dict) or not isinstance(resultado, dict):
        return []

    # Compose contextual paragraphs
    lines: list[str] = ["## Sumário Executivo", ""]

    lines.append(_exec_summary_parag1(resumo))
    lines.append("")

    lines.append(_exec_summary_financeiro(resultado))
    lines.append("")

    lines += ["---", ""]
    return lines


def render_header(meta: dict[str, Any], resumo: dict[str, Any]) -> list[str]:
    """Generate report header section with title, generation timestamp, and framework.

    Returns list of Markdown lines with H1 title, metadata attributes, and
    horizontal divider.
    """
    nome = resumo.get("projeto") or meta.get("framework", "Projeto")
    gerado = str(meta.get("gerado_em", ""))[:19].replace("T", " ")
    return [
        f"# Relatório Técnico-Financeiro -- {nome}",
        "",
        f"**Gerado em:** {gerado}  ",
        f"**Framework:** {meta.get('framework', '')}  ",
        "",
        "---",
        "",
    ]


def render_resultado(resultado: dict[str, Any]) -> list[str]:
    """Tabela financeira do relatório: só a seção exata (#222); não avaliado → motivos."""
    if not isinstance(resultado, dict) or not resultado:
        return []
    from concilium.application.scheduling.exact_financial_document import markdown_lines

    return markdown_lines(resultado)


def render_planejamento_table(plan: list[dict[str, Any]]) -> list[str]:
    if not isinstance(plan, list) or not plan:
        return []
    lines = [
        "## Quantitativos e Composição de Custos",
        "",
        "| Item | Descricao | Catálogo s/BDI (R$) |",
        "|------|-----------|-----------:|",
    ]
    for item in plan:
        item_id = item.get("item_id", "-")
        desc = str(item.get("descricao") or "")[:72]
        total = _brl(item.get("subtotal_sem_bdi", 0))
        lines.append(f"| {item_id} | {desc} | {total} |")
    lines += ["", "---", ""]
    return lines


def _cronograma_resumo_exec(
    makespan_base: int, makespan_otimo: int, delta_max: int, poupanca_max: float, n_viaveis: int, c_semana: float
) -> list[str]:
    """Resumo executivo da análise de compressão de cronograma."""
    if delta_max > 0:
        return [
            f"**Potencial identificado:** {makespan_base}w → **{makespan_otimo}w** "
            f"({delta_max}w de compressao, poupanca de **{_brl(poupanca_max)}**) "
            f"com {n_viaveis} atividade(s) candidata(s).",
            "",
            f"Custo semanal de referencia: {_brl(c_semana)}/semana.",
            "",
        ]
    return [
        "Nenhuma atividade apresenta compressao de makespan via k-scaling com os recursos atuais.",
        "O schedule e limitado pelas precedencias — aumento de pool nao reduz o prazo.",
        "",
    ]


_CRONOGRAMA_CLS_ICON = {
    "PC": "CP",
    "RC": "RC",
    "GW": "Gateway",
    "Bloqueada": "Bloqueada",
    "Livre": "Livre",
}


def _cronograma_mksp_str(k_ot: Any, delta: int, makespan_base: int) -> str:
    return str(makespan_base - delta) if (k_ot and delta > 0) else "—"


def _cronograma_roi_str(k_ot: Any, roi: Any) -> str:
    if roi is not None:
        return f"{roi:.0f}x"
    return "—" if not k_ot else "inf"


def _cronograma_decisao_str(k_ot: Any, roi: Any) -> str:
    if k_ot and roi and roi > 1:
        return f"**k={k_ot}** compensa"
    return "avaliar" if k_ot else "—"


def _cronograma_item_row(item: Any, makespan_base: int) -> str:
    """Formata uma linha da tabela principal de compressão de cronograma."""
    aid = str(item.get("activity_id") or "")
    tipo = str(item.get("tipo_recurso") or "")
    d = int(item.get("duration_base") or 0)
    tf = float(item.get("float_rcpsp") or 0)
    cls = str(item.get("criticality_class") or "")
    k_ot = item.get("k_otimo")
    gamma = item.get("gamma_otimo")
    delta = int(item.get("delta_makespan") or 0)
    roi = item.get("roi")

    k_str = str(k_ot) if k_ot else "—"
    mksp_str = _cronograma_mksp_str(k_ot, delta, makespan_base)
    g_str = f"{gamma:.2f}" if gamma is not None else "—"
    if item.get("status_monetario") == "NOT_EVALUATED":  # P23 N37.3: sem tarifa P16 declarada
        roi_str, dec = "não avaliado", "—"
    else:
        roi_str = _cronograma_roi_str(k_ot, roi)
        dec = _cronograma_decisao_str(k_ot, roi)
    cls_str = _CRONOGRAMA_CLS_ICON.get(cls, cls)

    return f"| {aid} | {tipo} | {d} | {tf:.0f} | {cls_str} | {k_str} | {mksp_str} | {g_str} | {roi_str} | {dec} |"


def _cronograma_tabela_principal(itens: list[Any], makespan_base: int) -> list[str]:
    lines = [
        "| Atividade | Recurso | d (sem) | Float RCPSP | Classe | k* | Mksp(k*) | gamma | ROI | Decisao |",
        "|-----------|---------|:-------:|:-----------:|:------:|:--:|:--------:|:-----:|:---:|---------|",
    ]
    for item in itens:
        lines.append(_cronograma_item_row(item, makespan_base))
    lines += [""]
    return lines


def _cronograma_detalhe_item(item: Any) -> list[str]:
    """Bloco de detalhamento de uma atividade candidata viável."""
    aid = item.get("activity_id", "")
    tipo = item.get("tipo_recurso", "")
    n = int(item.get("n_base") or 1)
    k_ot = int(item.get("k_otimo"))
    delta = int(item.get("delta_makespan") or 0)
    poup = float(item.get("poupanca") or 0)
    roi = float(item.get("roi") or 0)
    gamma = float(item.get("gamma_otimo") or 0)

    return [
        f"**{aid}** — `{tipo}` (base: {n} unidade(s))",
        f"- Recomendacao: aumentar para **{n * k_ot} unidades** (k={k_ot})",
        f"- Duracao: {item.get('duration_base')}w → {item.get('duration_base') // k_ot}w",
        f"- Reducao de makespan: **{delta} semana(s)** | gamma={gamma:.2f}",
        f"- Poupanca: **{_brl(poup)}** | ROI: **{roi:.1f}x**",
        "",
    ]


def _cronograma_detalhamento_viaveis(itens: list[Any]) -> list[str]:
    """Seção de detalhamento das atividades viáveis (roi > 1)."""
    viáveis = [i for i in itens if i.get("k_otimo") and i.get("roi") and float(i.get("roi") or 0) > 1]
    if not viáveis:
        return []
    lines = ["### Detalhamento das Atividades Candidatas à Compressão", ""]
    for item in viáveis:
        lines += _cronograma_detalhe_item(item)
    return lines


def render_compressao_cronograma(compressao: dict | None) -> list[str]:
    """NEP-038 — Seção de oportunidades de compressão de cronograma por k-scaling.

    Exibe a tabela de atividades com γ, ROI e recomendação de k ótimo.
    Retorna lista vazia quando não há análise ou nenhuma atividade viável.
    """
    if not isinstance(compressao, dict):
        return []

    itens = compressao.get("itens") or []
    if not itens:
        return []

    makespan_base = int(compressao.get("makespan_base") or 0)
    makespan_otimo = int(compressao.get("makespan_otimo") or makespan_base)
    delta_max = int(compressao.get("delta_makespan_max") or 0)
    poupanca_max = float(compressao.get("poupanca_total_max") or 0)
    n_viaveis = int(compressao.get("n_viáveis") or 0)
    c_semana = float(compressao.get("custo_semana") or 0)

    lines: list[str] = [
        "## Oportunidades de Aceleração do Cronograma (k-scaling)",
        "",
        "> NEP-038 — k-scaling de equipes: dobrar os recursos de uma atividade reduz"
        " sua duracao produtiva pela metade sem alterar o custo direto (invariante"
        " `custo_direto = k * c * (d/k) = c*d`). O beneficio vem da reducao do"
        " overhead semanal do projeto (`gamma * delta_d * C_semana`).",
        "",
    ]

    lines += _cronograma_resumo_exec(makespan_base, makespan_otimo, delta_max, poupanca_max, n_viaveis, c_semana)
    n_nao_avaliados = int(compressao.get("n_nao_avaliados") or 0)
    if n_nao_avaliados:
        lines += [
            f"{n_nao_avaliados} atividade(s) sem tarifa P16 declarada para o recurso gargalo: "
            "custo extra e ROI não avaliados (P23 N37).",
            "",
        ]
    lines += _cronograma_tabela_principal(itens, makespan_base)
    lines += _cronograma_detalhamento_viaveis(itens)

    lines += ["---", ""]
    return lines


def _opp_get(obj: object, key: str, default: Any = None) -> Any:
    """Acesso uniforme a campo de oportunidade (aceita dict ou objeto Pydantic)."""
    if isinstance(obj, dict):
        # cast: isinstance(x, dict) sobre object vira dict[Unknown, Unknown] no ty,
        # que não unifica a chave str com _KT — limitação conhecida do checker.
        return cast("dict[str, Any]", obj).get(key, default)
    return getattr(obj, key, default)


def _oportunidades_gap_max_section(gap_max_dict: dict[str, Any]) -> list[str]:
    if not gap_max_dict:
        return []
    lines = [
        "### gap_r^max por Tipo de Recurso",
        "",
        "| Tipo | gap_max (sem.) | Interpretação |",
        "|------|:--------------:|---------------|",
    ]
    for tipo, gmax in sorted(gap_max_dict.items()):
        interp = "∞ — sem custo idle" if gmax >= 9999 else f"Perpetuar ≤ {gmax}w é viável"
        lines.append(f"| {tipo} | {gmax if gmax < 9999 else '∞'} | {interp} |")
    lines += [""]
    return lines


def _oportunidades_viavel_str(o: object, gap_max: Any) -> str:
    viavel = _opp_get(o, "economicamente_viavel", True)
    return "✅" if viavel else f"❌ >{gap_max}w"


def _oportunidades_par_row(o: object) -> str:
    """Formata a linha da tabela de uma oportunidade de compartilhamento par a par."""
    ai = _opp_get(o, "atividade_i", "?") or "?"
    aj = _opp_get(o, "atividade_j", "?") or "?"
    tipo = _opp_get(o, "tipo_id", "?") or "?"
    gap = _opp_get(o, "gap_semanas", 0) or 0
    gap_max = _opp_get(o, "gap_max_semanas", 9999) or 9999
    eta = _opp_get(o, "eta", 0.0) or 0.0
    omega = _opp_get(o, "omega_bundle", 0.0) or 0.0
    delta = _opp_get(o, "delta_c_pot", 0.0) or 0.0
    l0 = _opp_get(o, "lambda0", 0.0) or 0.0
    viavel_str = _oportunidades_viavel_str(o, gap_max)
    return f"| {ai} | {aj} | {tipo} | {gap}w | {eta:.3f} | {omega:.2f} | {_brl(delta)} | {_brl(l0)} | {viavel_str} |"


def _oportunidades_pares_section(
    relatorio: object, total: int, podadas: int, total_econ: float, lambda0_total: float
) -> list[str]:
    lines = [
        "### Oportunidades de Compartilhamento por Par de Atividades",
        "",
        f"Total: **{total}** oportunidades avaliadas · "
        f"**{total - podadas}** viáveis · **{podadas}** podadas · "
        f"Economia pot.: **{_brl(total_econ)}** · λ_0 total: **{_brl(lambda0_total)}**",
        "",
        "| Atividade i | Atividade j | Tipo | Gap | η | Ω | ΔC Potencial (R$) | λ_0 (R$) | Viável? |",
        "|-------------|-------------|------|:---:|:-:|:-:|------------------:|---------:|:-------:|",
    ]

    opps = _opp_get(relatorio, "oportunidades", []) or []
    for o in opps if isinstance(opps, list) else []:
        lines.append(_oportunidades_par_row(o))

    return lines


def render_oportunidades(relatorio: object | None) -> list[str]:
    """ADR-078 — Seção do grafo de oportunidades de compartilhamento de recursos.

    Aceita um ``RelatorioOportunidades`` (Pydantic) ou o dict equivalente.
    Retorna lista vazia quando não há relatório ou nenhuma oportunidade.
    """
    if relatorio is None:
        return []

    total = _opp_get(relatorio, "total_oportunidades", 0) or 0
    if total == 0:
        return []

    total_econ = _opp_get(relatorio, "total_economia_pot", 0.0) or 0.0
    podadas = _opp_get(relatorio, "oportunidades_podadas", 0) or 0
    lambda0_total = _opp_get(relatorio, "lambda0_total", 0.0) or 0.0
    gap_max_dict = _opp_get(relatorio, "gap_max_por_tipo", {}) or {}

    lines: list[str] = [
        "## Oportunidades de Compartilhamento de Recursos",
        "",
        "> ADR-078 — Pré-processamento estrutural: pares de atividades com potencial de"
        " economia via perpetuação de recursos. `η` = eficiência (desconta custo idle);"
        " `Ω` = sobreposição do bundle; `ΔC pot` = economia potencial; `λ_0` = penalidade"
        " inicial para Scheduling Modo B.",
        "",
    ]

    lines += _oportunidades_gap_max_section(gap_max_dict)
    lines += _oportunidades_pares_section(relatorio, total, podadas, total_econ, lambda0_total)

    lines += ["", "---", ""]
    return lines


def render_pool_economia_origem(canonical: object | None) -> list[str]:
    """Origem da economia do pool: sem testemunha exata, não avaliada (P23 N19.5, #232)."""
    if not (getattr(canonical, "contratos_recurso", None) or getattr(canonical, "instancias_recurso", None)):
        return []
    from concilium.application.scheduling.exact_financial_document import (
        analise_markdown_lines,
        analise_nao_avaliada,
    )

    return analise_markdown_lines(analise_nao_avaliada("economia_pool"), "## Origem da Economia do Pool")


# ── Cubo de estoque consumível (ADR-128 F6 / ADR-184) ──────────────────────────────


def _estoque_consumivel_resolve_projection(canonical: object) -> dict[str, Any] | None:
    """Resolve a face resumo_por_recurso do cubo de estoque; ``None`` em caso de erro
    (mesmo padrão de degradação graciosa de `_pool_economia_resolve_projections`)."""
    try:
        from concilium.application.services.analytics.cubo_estoque_consumivel_projection import (
            resolve_cubo_estoque_consumivel_projection,
        )

        return resolve_cubo_estoque_consumivel_projection(canonical, face="resumo_por_recurso", top_n=300)
    except Exception:
        return None


def _estoque_consumivel_row(row: dict[str, Any]) -> str:
    resource_id = str(row.get("resource_id", "") or "-")
    status = str(row.get("status_estoque", "") or "-")
    estoque_medio = float(row.get("estoque_medio", 0.0) or 0.0)
    estoque_minimo = float(row.get("estoque_minimo", 0.0) or 0.0)
    delay = int(row.get("delay_total_semanas", 0) or 0)
    custo_deficit = float(row.get("custo_deficit_externo", 0.0) or 0.0)
    custo_str = _brl(custo_deficit) if custo_deficit > 0 else "-"
    return f"| {resource_id} | {status} | {estoque_medio:,.2f} | {estoque_minimo:,.2f} | {delay} | {custo_str} |"


def render_estoque_consumivel(canonical: object | None) -> list[str]:
    """Resumo de saúde de estoque de recursos consumíveis (ADR-128 F6) — inclui o
    custo de déficit provisionado externamente quando precificado (ADR-184).

    Retorna `[]` sem cronograma/canonical, sem recurso consumível restrito, ou em
    caso de erro na projeção — o relatório nunca falha por causa desta seção
    (mesmo princípio de `render_pool_economia_origem`)."""
    if canonical is None:
        return []
    proj = _estoque_consumivel_resolve_projection(canonical)
    if proj is None:
        return []
    rows = proj.get("rows") or []
    if not rows:
        return []

    custo_deficit_total = sum(float(r.get("custo_deficit_externo", 0.0) or 0.0) for r in rows)
    lines: list[str] = [
        "## Estoque de Recursos Consumíveis",
        "",
        "| Recurso | Status | Estoque médio | Estoque mínimo | Semanas de atraso | Custo déficit externo |",
        "|---------|--------|--------------:|---------------:|-------------------:|----------------------:|",
    ]
    for row in rows:
        lines.append(_estoque_consumivel_row(row))
    lines.append("")
    if custo_deficit_total > 0:
        lines.append(f"Custo total de déficit de estoque provisionado externamente: **{_brl(custo_deficit_total)}**.")
        lines.append("")
    lines += ["---", ""]
    return lines
