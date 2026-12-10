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
    ponto_equilibrio: list[dict[str, Any]] | None = None, resultado: dict[str, Any] | None = None
) -> list[str]:
    """Ponto de equilíbrio por item: não avaliado até a reconstrução exata (#227, #222)."""
    from concilium.application.scheduling.exact_financial_document import (
        analise_markdown_lines,
        analise_nao_avaliada,
    )

    return analise_markdown_lines(
        analise_nao_avaliada("ponto_equilibrio"), "## Análise de Viabilidade (Ponto de Equilíbrio)"
    )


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
