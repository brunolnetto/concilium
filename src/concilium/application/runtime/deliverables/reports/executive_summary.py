"""ADR-093 D5 — Resumo executivo de 1 página para decisores.

Documento curto, separado do relatório técnico, contendo o essencial para uma
decisão: status de aprovação, o financeiro exato (preço, custo, camadas e gates P21;
#222 — sem margem legada nem semáforo) e as atividades mais críticas. As alavancas exatas
são avaliadas sob demanda (P23 N31.5): o resumo aponta para a rota, sem número.

Best-effort: cada seção degrada graciosamente quando o dado não está disponível,
de modo que o resumo é sempre gerável a partir do payload de relatório + canônico.
"""

from __future__ import annotations

from typing import Any


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _top_criticas(canonical: Any, n: int = 3) -> list[dict[str, Any]]:
    """Top-N atividades mais críticas (menor rank_lexicografico)."""
    report = _get(canonical, "cost_criticality_report")
    atividades = _get(report, "atividades", []) or []
    norm: list[dict[str, Any]] = []
    for a in atividades:
        norm.append(
            {
                "atividade_id": _get(a, "atividade_id", "?"),
                "classe": _get(a, "classe", "?"),
                "rank": _get(a, "rank_lexicografico", 9999) or 9999,
                "interpretacao": _get(a, "interpretacao", "") or "",
            }
        )
    norm.sort(key=lambda x: x["rank"])
    return norm[:n]


def _res_sub_dict(relatorio: dict[str, Any], key: str) -> dict:
    """Extrai relatorio[key] com segurança (relatorio pode não ser dict)."""
    return relatorio.get(key, {}) if isinstance(relatorio, dict) else {}


def _res_projeto_header(meta: dict, resumo: dict) -> tuple[str, str, str]:
    """Resolve (nome, status, periodo) do cabeçalho a partir de resumo/meta."""
    nome = resumo.get("projeto") or meta.get("projeto") or "Projeto"
    status = resumo.get("status") or "—"
    periodo = resumo.get("periodo") or ""
    return nome, status, periodo


def _res_header_lines(relatorio: dict[str, Any]) -> list[str]:
    """Monta o cabeçalho + tabela de dimensionamento financeiro do resumo executivo."""
    meta = _res_sub_dict(relatorio, "meta")
    resumo = _res_sub_dict(relatorio, "resumo")
    resultado = _res_sub_dict(relatorio, "RESULTADO")
    nome, status, periodo = _res_projeto_header(meta, resumo)

    from concilium.application.scheduling.exact_financial_document import markdown_lines

    return [
        f"# Sumário Executivo — {nome}",
        "",
        f"**Status do plano:** {status}" + (f" · **Período:** {periodo}" if periodo else ""),
        "",
        *markdown_lines(resultado, heading="## Dimensionamento Financeiro (exato)"),
    ]


def _res_criticas_lines(canonical: Any | None) -> list[str]:
    """Monta a seção de atividades críticas do cronograma, ou [] se não houver."""
    report = _get(canonical, "cost_criticality_report")
    if report is not None and _get(report, "status") == "NOT_EVALUATED":
        motivos = _get(report, "motivos", []) or []
        texto = "; ".join(str(_get(m, "message") or _get(m, "code")) for m in motivos) or "motivo não registrado."
        return [
            "## Atividades Críticas do Cronograma",
            "",
            f"_Não avaliado_ (criticidade de custo exata, P23 N21): {texto}",
            "",
        ]
    criticas = _top_criticas(canonical, 3)
    if not criticas:
        return []
    lines = ["## Atividades Críticas do Cronograma", ""]
    for c in criticas:
        interp = c["interpretacao"][:90]
        lines.append(f"- **{c['atividade_id']}** (classe {c['classe']}) — {interp}")
    lines.append("")
    return lines


def _res_levers_lines(canonical: Any | None) -> list[str]:
    """Alavancas exatas: avaliadas sob demanda (P23 N31.5); o resumo só aponta para a rota."""
    from concilium.application.scheduling.exact_financial_document import (
        analise_markdown_lines,
        analise_nao_avaliada,
    )

    return analise_markdown_lines(
        analise_nao_avaliada("alavancas_equilibrio"), "## Alavancas de Viabilidade (Ponto de Equilíbrio)"
    )


def render_resumo_executivo(relatorio: dict[str, Any], canonical: Any | None = None) -> str:
    """Gera o ``resumo_executivo.md`` (1 página) a partir do relatório + canônico."""
    lines = _res_header_lines(relatorio)
    lines += _res_criticas_lines(canonical)
    lines += _res_levers_lines(canonical)
    lines += ["", "_Documento gerado automaticamente para decisores (ADR-093)._"]
    return "\n".join(lines)


__all__ = ["render_resumo_executivo"]
