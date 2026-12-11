"""Seções complementares de calibração e insights do relatório."""

from __future__ import annotations

from typing import Any


def _f(value: Any) -> float:
    try:
        return float(value or 0.0)
    except Exception:
        return 0.0


def _format_insight_item(item: dict) -> str:
    titulo = item.get("titulo") or item.get("title") or "Insight"
    descricao = item.get("descricao") or item.get("description") or str(item)
    return f"- **{titulo}**: {descricao}"


def _render_dict_insights(insights: dict) -> list[str]:
    return [f"- **{key}**: {value}" for key, value in insights.items()]


def _render_list_insights(insights: list) -> list[str]:
    lines = []
    for item in insights:
        if isinstance(item, dict):
            lines.append(_format_insight_item(item))
        else:
            lines.append(f"- {item}")
    return lines


def render_equilibrium_section(
    ponto_equilibrio: list[dict[str, Any]] | None = None, status: dict[str, Any] | None = None
) -> list[str]:
    """Ponto de equilíbrio por item exato (P23 N24, #257): ``ponto_equilibrio`` são as linhas e
    ``status`` o bloco ``ponto_equilibrio_status`` do relatório (estado, motivos, totais)."""
    from fractions import Fraction

    from concilium.application.scheduling.exact_financial_view import format_money

    heading = "## Análise de Viabilidade (Ponto de Equilíbrio)"
    status = status or {}
    if status.get("status") != "AVALIADO":
        motivos = [
            f"{m.get('message') or m.get('code')}" + (f" ({m['detail']})" if m.get("detail") else "")
            for m in status.get("motivos") or []
            if isinstance(m, dict)
        ] or ["motivo não registrado."]
        return [heading, "", f"_Não avaliado_ (P23 N24): {'; '.join(motivos)}", "", "---", ""]

    def razao(value: str) -> str:
        return f"{float(Fraction(value)):.4f}".replace(".", ",")

    lines = [
        heading,
        "",
        "Custo exato do item contra o envelope de catálogo: gap = custo − catálogo (positivo = mais caro "
        "que o catálogo); R = custo / catálogo (OK ≤ 1,25 < AVISO ≤ 1,5 < ERRO); alocação = standby + mob/desmob.",
        "",
        "| Item | Custo (R$) | Catálogo (R$) | Gap (R$) | R | Estado | Alocação (R$) |",
        "|---|---:|---:|---:|---:|:---:|---:|",
    ]
    totais = status.get("totais") or {}
    for row in [*(ponto_equilibrio or []), {"item": "**Total**", **totais}]:
        lines.append(
            f"| {row['item']} | {format_money(row['custo'])} | {format_money(row['catalogo'])} | "
            f"{format_money(row['gap'])} | {razao(row['razao'])} | {row['estado']} | {format_money(row['alocacao'])} |"
        )
    lines += _decomposicao_lines(status.get("decomposicao") or {})
    lines += _backtracking_lines(status.get("backtracking") or {})
    lines += _ponte_lines(status.get("ponte") or {})
    return [*lines, "", "---", ""]


def _ponte_lines(ponte: dict[str, Any]) -> list[str]:
    """Ponte exata N1→N4 (P23 N28, #226)."""
    from concilium.application.scheduling.exact_bridge import composicao_degrau, linhas_exibicao

    if ponte.get("status") != "AVALIADO":
        motivos = [
            f"{m.get('message') or m.get('code')}" + (f" ({m['detail']})" if m.get("detail") else "")
            for m in ponte.get("motivos") or []
            if isinstance(m, dict)
        ] or ["motivo não registrado."]
        return ["", f"_Ponte N1→N4 não avaliada_ (P23 N28): {'; '.join(motivos)}"]
    return [
        "",
        "### Ponte N1→N4 — do catálogo ao custo exato (R$)",
        "",
        "| Nível | Degrau | Valor |",
        "|---|---:|---:|",
        *(f"| {rotulo} | {passo} | {valor} |" for rotulo, passo, valor in linhas_exibicao(ponte)),
        "",
        *(f"- {composicao_degrau(d)}" for d in ponte["degraus"]),
        "",
        f"N4/N1 = {razao_display(ponte['razao'])} ({ponte['estado']}). O catálogo é a referência imutável (P23 N27).",
    ]


def razao_display(value: str) -> str:
    from fractions import Fraction

    return f"{float(Fraction(value)):.4f}".replace(".", ",")


def _backtracking_lines(backtracking: dict[str, Any]) -> list[str]:
    """Backtracking exato dos itens deficitários (P23 N26, #259, #281)."""
    from concilium.application.scheduling.exact_break_even_backtracking import CABECALHO, linhas_exibicao

    if backtracking.get("status") != "AVALIADO":
        motivos = [
            f"{m.get('message') or m.get('code')}" + (f" ({m['detail']})" if m.get("detail") else "")
            for m in backtracking.get("motivos") or []
            if isinstance(m, dict)
        ] or ["motivo não registrado."]
        return ["", f"_Backtracking não avaliado_ (P23 N26): {'; '.join(motivos)}"]
    linhas = linhas_exibicao(backtracking)
    if not linhas:
        return ["", "Nenhum item deficitário: não há gap a fechar (P23 N26)."]
    return [
        "",
        "### Backtracking — o que fecharia o gap de cada item deficitário",
        "",
        "W* é o máximo de frente-semanas, à tarifa efetiva do item, com que ele caberia no catálogo "
        "(alavanca de plano). O catálogo não é ajustado (P23 N27).",
        "",
        "| " + " | ".join(CABECALHO) + " |",
        "|---|" + "---:|" * (len(CABECALHO) - 1),
        *("| " + " | ".join(linha) + " |" for linha in linhas),
    ]


def _decomposicao_lines(decomposicao: dict[str, Any]) -> list[str]:
    """Decomposição exata do gap por causa (P23 N25, #258)."""
    from concilium.application.scheduling.exact_break_even_decomposition import (
        NOTA_BLOCOS,
        ROTULOS,
        ROTULOS_BLOCOS,
    )
    from concilium.application.scheduling.exact_financial_view import format_money

    if decomposicao.get("status") != "AVALIADO":
        motivos = [
            f"{m.get('message') or m.get('code')}" + (f" ({m['detail']})" if m.get("detail") else "")
            for m in decomposicao.get("motivos") or []
            if isinstance(m, dict)
        ] or ["motivo não registrado."]
        return ["", f"_Decomposição do gap não avaliada_ (P23 N25): {'; '.join(motivos)}"]
    colunas = decomposicao["colunas"]
    lines = [
        "",
        "### Decomposição do gap por causa (R$)",
        "",
        "| Item | " + " | ".join(ROTULOS[c] for c in colunas) + " |",
        "|---|" + "---:|" * len(colunas),
    ]
    for row in [*decomposicao["itens"], {"item": "**Total**", **decomposicao["totais"]}]:
        lines.append(f"| {row['item']} | " + " | ".join(format_money(row[c]) for c in colunas) + " |")
    dominante = decomposicao.get("dominante")
    lines += ["", f"Causa dominante: {ROTULOS[dominante] if dominante else 'nenhuma (gap não positivo)'}."]
    blocos = list(ROTULOS_BLOCOS)
    lines += [
        "",
        "| Item | " + " | ".join(ROTULOS_BLOCOS[b] for b in blocos) + " |",
        "|---|" + "---:|" * len(blocos),
    ]
    linhas_blocos: list[tuple[str, dict[str, str]]] = [(r["item"], r["blocos"]) for r in decomposicao["itens"]]
    for item, valores in [*linhas_blocos, ("**Total**", decomposicao["totais_blocos"])]:
        lines.append(f"| {item} | " + " | ".join(format_money(valores[b]) for b in blocos) + " |")
    return [*lines, "", NOTA_BLOCOS]


def render_insights_section(insights: Any) -> list[str]:
    if not insights:
        return []
    lines = ["## Recomendações Técnicas", ""]
    if isinstance(insights, dict):
        lines.extend(_render_dict_insights(insights))
    elif isinstance(insights, list):
        lines.extend(_render_list_insights(insights))
    lines += ["", "---", ""]
    return lines
