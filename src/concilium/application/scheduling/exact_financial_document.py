"""Exact financial figures for documents (#222, W3).

Every document (Skill 09 ``relatorio.json``, the markdown/PDF report, the executive
summary, the Excel workbook) shows the project's financial headline from the one
exact view (:mod:`exact_financial_view`) and never from the legacy ``Resultado``
fields. This module builds the document section once:

* ``resultado_section(canonical)`` → the ``RESULTADO`` block of ``relatorio.json``:
  the exact rationals (``exato``), their display approximations (``valores``), the
  P21 gate states and, when not evaluated, only the reasons (``motivos``) — no number.
* ``markdown_lines`` / ``summary_sentence`` / ``table_rows`` render that block for the
  markdown, PDF and Excel surfaces, so all of them agree by construction.

There is no margin (P − C)/P, no margin traffic light and no "resultado bruto": the
profit is the exact profit layer and its share of the price, judged by the P21 gates.
"""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from typing import Any

from concilium.application.scheduling.exact_financial_view import (
    AVALIADO,
    NAO_AVALIADO,
    build_exact_financial_view,
    display_float,
    format_money,
    format_percent,
    reason_lines,
)

SCHEMA = "concilium.resultado-documento.v2"
NAO_AVALIADO_TEXTO = "não avaliado"
APROXIMACAO_TEXTO = "Valores aproximados para exibição dos racionais exatos do ledger certificado."

# (key, label, kind) in document order; kind drives the display format.
LINHAS: tuple[tuple[str, str, str], ...] = (
    ("preco", "Preço de venda", "money"),
    ("custo_total", "Custo total", "money"),
    ("custo_direto", "Custo direto", "money"),
    ("custo_indireto", "Custo indireto", "money"),
    ("camada_overhead", "Camada de overhead", "money"),
    ("camada_lucro", "Camada de lucro", "money"),
    ("camada_tributos", "Camada de tributos", "money"),
    ("participacao_lucro_no_preco", "Participação do lucro no preço", "percent"),
    ("lucro_minimo_no_preco", "Mínimo do perfil (lucro no preço)", "percent"),
    ("referencia_catalogo", "Referência de catálogo (PU×Q)", "money"),
    ("bdi_sobre_catalogo", "BDI sobre o catálogo", "percent"),
    ("piso_bdi_ponderado", "Piso regulatório ponderado de BDI", "percent"),
)


def _map(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _exatos(view: Mapping[str, Any]) -> dict[str, str | None]:
    cost, layers = _map(view.get("cost")), _map(view.get("layers"))
    return {
        "preco": view.get("price"),
        "custo_total": cost.get("total"),
        "custo_direto": cost.get("direct"),
        "custo_indireto": cost.get("indirect"),
        "camada_overhead": layers.get("overhead"),
        "camada_lucro": layers.get("profit"),
        "camada_tributos": layers.get("taxes"),
        "participacao_lucro_no_preco": view.get("profit_layer_share"),
        "lucro_minimo_no_preco": view.get("minimum_profit_margin"),
        "referencia_catalogo": view.get("catalog_benchmark"),
        "bdi_sobre_catalogo": view.get("bdi_on_catalog"),
        "piso_bdi_ponderado": view.get("regulatory_bdi_floor"),
    }


def _delta_pct(ours: str | None, reference: Any) -> str | None:
    """Exact (ours − ref)/ref as a rational string; None without both sides or with ref ≤ 0."""
    if ours is None or reference is None or isinstance(reference, bool):
        return None
    try:
        ref = Fraction(str(reference))
    except (ValueError, ZeroDivisionError):
        return None
    if ref <= 0:
        return None
    return str((Fraction(ours) - ref) / ref)


def _referencia(exato: Mapping[str, str | None], projection: Any) -> dict[str, Any] | None:
    """Benchmark confrontation (display only): reference values and exact deltas."""
    ref = _map(projection)
    if not ref:
        return None
    pairs = {
        "custo_direto": ("referencia_catalogo", ref.get("custo_direto")),
        "custo_indireto": ("custo_indireto", ref.get("custo_indireto")),
        "custo_total": ("custo_total", ref.get("custo_total")),
        "preco_venda": ("preco", ref.get("preco_venda")),
    }
    out: dict[str, Any] = {}
    for name, (ours_key, ref_value) in pairs.items():
        delta = _delta_pct(exato.get(ours_key), ref_value)
        out[name] = ref_value
        out[f"delta_{name}_exato"] = delta
        out[f"delta_{name}_pct"] = round(float(Fraction(delta)) * 100, 2) if delta is not None else None
    return out if out.get("preco_venda") else None


def resultado_section(canonical: Any, benchmark_reference_projection: Any = None) -> dict[str, Any]:
    """The ``RESULTADO`` block of a document, from the exact view only (#222)."""
    view = build_exact_financial_view(canonical)
    if view.get("status") != AVALIADO:
        return {
            "schema": SCHEMA,
            "financeiro_exato": str(view.get("status") or NAO_AVALIADO),
            "motivos": reason_lines(view) or ["Motivo não registrado."],
            "referencia": None,
        }
    exato = _exatos(view)
    gates = _map(view.get("gates"))
    return {
        "schema": SCHEMA,
        "financeiro_exato": AVALIADO,
        "motivos": [],
        "moeda": view.get("currency"),
        "exato": exato,
        "valores": {key: display_float(value) for key, value in exato.items()},
        "gates": {
            "status": gates.get("status"),
            "regulatorio": gates.get("regulatory_status"),
            "lucro": gates.get("profitability_status"),
            "motivos": [str(r) for r in gates.get("reasons") or []],
        },
        "categorias_abaixo_do_piso": list(view.get("categories_below_floor") or []),
        "referencia": _referencia(exato, benchmark_reference_projection),
    }


def is_evaluated(section: Any) -> bool:
    return _map(section).get("financeiro_exato") == AVALIADO


def not_evaluated_lines(section: Any) -> list[str]:
    return [str(m) for m in _map(section).get("motivos") or []] or ["Motivo não registrado."]


def format_value(section: Any, key: str, kind: str) -> str:
    """Display text of one exact value of the section (pt-BR, from the exact rational)."""
    exact = _map(_map(section).get("exato")).get(key)
    if kind == "percent":
        return format_percent(exact)
    text = format_money(exact)
    return text if text == "—" else f"R$ {text}"


def table_rows(section: Any) -> list[tuple[str, str, str]]:
    """``(label, display, exact)`` rows of an evaluated section; [] when not evaluated."""
    if not is_evaluated(section):
        return []
    exato = _map(_map(section).get("exato"))
    return [
        (label, format_value(section, key, kind), str(exato.get(key)) if exato.get(key) is not None else "—")
        for key, label, kind in LINHAS
    ]


def gate_line(section: Any) -> str:
    gates = _map(_map(section).get("gates"))
    line = (
        f"Gates de preço (P21): {gates.get('status') or '—'} "
        f"(piso regulatório {gates.get('regulatorio') or '—'}, camada de lucro {gates.get('lucro') or '—'})"
    )
    motivos = gates.get("motivos") or []
    return line + (": " + "; ".join(str(m) for m in motivos) if motivos else "")


def summary_sentence(section: Any) -> str:
    """One paragraph for executive summaries: exact figures, or the reasons when not evaluated."""
    if not is_evaluated(section):
        return "O financeiro exato **não foi avaliado**: " + " ".join(not_evaluated_lines(section))
    return (
        f"O preço de venda exato totaliza **{format_value(section, 'preco', 'money')}** sobre um custo total de "
        f"{format_value(section, 'custo_total', 'money')} (direto {format_value(section, 'custo_direto', 'money')}, "
        f"indireto {format_value(section, 'custo_indireto', 'money')}). A camada de lucro é "
        f"**{format_value(section, 'camada_lucro', 'money')}**, "
        f"{format_value(section, 'participacao_lucro_no_preco', 'percent')} do preço "
        f"(mínimo do perfil {format_value(section, 'lucro_minimo_no_preco', 'percent')}). {gate_line(section)}."
    )


def markdown_lines(section: Any, *, heading: str = "## Dimensionamento Financeiro (exato)") -> list[str]:
    """Markdown block: exact table + gates, or 'não avaliado' with the reasons."""
    lines = [heading, ""]
    if not is_evaluated(section):
        lines.append(f"**Financeiro exato {NAO_AVALIADO_TEXTO}.** Nenhum valor é exibido sem o ledger exato.")
        lines.append("")
        lines.extend(f"- {motivo}" for motivo in not_evaluated_lines(section))
        lines += ["", "---", ""]
        return lines
    lines += ["| Indicador | Valor | Racional exato |", "|-----------|-------|----------------|"]
    lines.extend(f"| {label} | {shown} | `{exact}` |" for label, shown, exact in table_rows(section))
    lines += ["", gate_line(section) + "."]
    below = _map(section).get("categorias_abaixo_do_piso") or []
    if below:
        lines.append(f"Categorias abaixo do piso de BDI: {', '.join(str(c) for c in below)}.")
    lines += ["", f"_{APROXIMACAO_TEXTO}_", "", "---", ""]
    return lines


# Analytics still computed from the legacy ledgers until their W4 rebuild (#225-#233).
ANALISES_W4: dict[str, tuple[str, str]] = {
    # O ponto de equilíbrio por item (P23 N24, #257), a decomposição do seu gap (N25, #258) e o
    # backtracking (N26, #259) e a ponte N1→N4 (N28, #226) foram reconstruídos; segue pendente a
    # simulação de cenários.
    "simulacao_pe": ("Simulação de cenário sobre o ponto de equilíbrio", "#267"),
}


# Exact analytics evaluated on demand, outside the run (P23 N31.5): each lever candidate costs
# one 04 → 06 re-run, so the run's documents point to the evaluation and show no number.
ANALISES_SOB_DEMANDA: dict[str, tuple[str, str]] = {
    "alavancas_equilibrio": ("Alavancas de equilíbrio", "alavancas-exatas"),
}
SOB_DEMANDA = "SOB_DEMANDA"


# Analytics with no exact witness at all (P23 N19.5): never evaluated, no rebuild issue.
ANALISES_SEM_TESTEMUNHA: dict[str, str] = {
    "economia_pool": "economia_pool",
    "causa_custo_pool": "causa_custo",
}


def analise_nao_avaliada(chave: str) -> dict[str, Any]:
    """Explicit NOT_EVALUATED block for an analytic whose exact rebuild has not landed (#222),
    or that has no exact witness (P23 N19.5)."""
    if chave in ANALISES_SOB_DEMANDA:
        titulo, rota = ANALISES_SOB_DEMANDA[chave]
        return {
            "status": SOB_DEMANDA,
            "analise": titulo,
            "motivo": (
                f"{titulo}: avaliadas sob demanda sobre os ledgers exatos (P23 N31); cada candidato "
                f"reexecuta as skills 04 → 06. Consulte a rota `{rota}`. Nenhum número é exibido neste documento."
            ),
            "consulta": rota,
            "rebuild_issue": None,
        }
    if chave in ANALISES_SEM_TESTEMUNHA:
        from concilium.application.scheduling.exact_pool import FACES_SEM_TESTEMUNHA

        motivo = FACES_SEM_TESTEMUNHA[ANALISES_SEM_TESTEMUNHA[chave]]
        return {
            "status": "NOT_EVALUATED",
            "analise": chave,
            "motivo": motivo["message"],
            "code": motivo["code"],
            "rebuild_issue": None,
        }
    titulo, issue = ANALISES_W4[chave]
    return {
        "status": "NOT_EVALUATED",
        "analise": titulo,
        "motivo": (
            f"{titulo}: ainda calculado sobre os campos financeiros legados; não é exibido até a "
            f"reconstrução sobre os ledgers exatos ({issue})."
        ),
        "rebuild_issue": issue,
    }


def analise_markdown_lines(bloco: Any, heading: str) -> list[str]:
    """Markdown notice for an analytic that is not evaluated (no number is shown)."""
    data = _map(bloco)
    rotulo = "sob demanda" if data.get("status") == SOB_DEMANDA else NAO_AVALIADO_TEXTO
    return [heading, "", f"_{rotulo}_: {data.get('motivo') or 'motivo não registrado.'}", "", "---", ""]
