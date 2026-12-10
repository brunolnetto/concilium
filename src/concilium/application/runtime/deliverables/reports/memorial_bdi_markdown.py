"""Memorial de BDI exato em Markdown (P23 N14, #233).

Renderiza o memorial derivado por ``build_exact_bdi_memorial``: taxas declaradas por
camada, BDI de cada categoria pela fórmula do TCU e os valores do ledger exato. Fora
do estado ``AVALIADO`` só o aviso e os motivos — nenhum número.
"""

from __future__ import annotations

from typing import Any

from concilium.application.scheduling.exact_financial_view import format_money, format_percent

_CATEGORIA_TEXTO = {
    "MO": "Mão de obra",
    "EQ": "Equipamentos (serviços)",
    "MAT": "Material",
    "COMB": "Combustível",
    "IND": "Indiretos",
}


def _pct(value: Any) -> str:
    return format_percent(value) if value is not None else "—"


def _brl(value: Any) -> str:
    text = format_money(value)
    return text if text == "—" else f"R$ {text}"


def _header(memorial: dict[str, Any]) -> list[str]:
    meta = memorial.get("meta") or {}
    projeto = meta.get("projeto") or ""
    return [f"# Memorial de Cálculo do BDI{' — ' + projeto if projeto else ''}", ""]


def _nao_avaliado(memorial: dict[str, Any]) -> list[str]:
    motivos = memorial.get("motivos") or []
    linhas = ["_não avaliado_: nenhum valor é exibido sem o resultado exato coerente (P23 N14).", ""]
    for m in motivos:
        if isinstance(m, dict):
            texto = m.get("message") or m.get("code") or "motivo não registrado"
            detalhe = f" ({m['detail']})" if m.get("detail") else ""
            linhas.append(f"- {texto}{detalhe}")
        else:
            linhas.append(f"- {m}")
    if not motivos:
        linhas.append("- motivo não registrado.")
    return [*linhas, ""]


def _taxas(categorias: list[dict[str, Any]]) -> list[str]:
    linhas = [
        "## Taxas declaradas e BDI por categoria",
        "",
        "β = (1 + AC + R+S+G)(1 + DF)(1 + L)/(1 − T) − 1 (TCU, Acórdão 2622/2013).",
        "",
        "| Categoria | AC | R+S+G | DF | L | T | BDI (β) | Piso | Abaixo do piso |",
        "|-----------|---:|------:|---:|--:|--:|--------:|-----:|:--------------:|",
    ]
    for c in categorias:
        linhas.append(
            f"| {_CATEGORIA_TEXTO.get(c['categoria'], c['categoria'])} | {_pct(c['ac'])} | {_pct(c['rsg'])} | "
            f"{_pct(c['df'])} | {_pct(c['l'])} | {_pct(c['tributos_total'])} | {_pct(c['bdi'])} | "
            f"{_pct(c['piso'])} | {'sim' if c['abaixo_do_piso'] else 'não'} |"
        )
    tributos = sorted({nome for c in categorias for nome in c.get("tributos") or {}})
    if tributos:
        linhas += ["", "Tributos sobre o preço de venda: " + ", ".join(tributos) + "."]
    return [*linhas, ""]


def _valores(categorias: list[dict[str, Any]], total: dict[str, Any]) -> list[str]:
    linhas = [
        "## Valores do ledger exato",
        "",
        "| Categoria | Custo | Overhead | Lucro | Tributos | Preço |",
        "|-----------|------:|---------:|------:|---------:|------:|",
    ]
    for c in [*categorias, {"categoria": "TOTAL", **total}]:
        nome = "**Total**" if c["categoria"] == "TOTAL" else _CATEGORIA_TEXTO.get(c["categoria"], c["categoria"])
        linhas.append(
            f"| {nome} | {_brl(c['custo'])} | {_brl(c['overhead'])} | {_brl(c['lucro'])} | "
            f"{_brl(c['tributos_valor'])} | {_brl(c['preco'])} |"
        )
    linhas += ["", f"BDI agregado (preço/custo − 1): {_pct(total.get('bdi'))}.", ""]
    return linhas


def _gates(gates: dict[str, Any]) -> list[str]:
    return [
        "## Gates P21",
        "",
        f"- Regulatório: {gates.get('regulatorio') or '—'} "
        f"(BDI {_pct(gates.get('bdi_regulatorio'))}, piso {_pct(gates.get('piso_regulatorio'))}).",
        f"- Lucro: {gates.get('lucro') or '—'} (participação da camada de lucro no preço "
        f"{_pct(gates.get('participacao_lucro_no_preco'))}, mínimo {_pct(gates.get('margem_minima_lucro'))}).",
        "",
        "_Valores aproximados para exibição dos racionais exatos do ledger._",
        "",
    ]


def render_memorial_bdi_markdown(memorial: dict) -> str:
    """Markdown do memorial exato (``concilium.exact-bdi-memorial.v1``)."""
    lines = _header(memorial)
    if memorial.get("status") != "AVALIADO":
        return "\n".join([*lines, *_nao_avaliado(memorial)])
    categorias = list(memorial.get("categorias") or [])
    lines += _taxas(categorias)
    lines += _valores(categorias, dict(memorial.get("total") or {}))
    lines += _gates(dict(memorial.get("gates") or {}))
    return "\n".join(lines)


__all__ = ["render_memorial_bdi_markdown"]
