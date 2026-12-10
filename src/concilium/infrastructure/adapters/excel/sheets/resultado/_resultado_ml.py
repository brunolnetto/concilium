"""Excel sheets — RESULTADO (#222: só o financeiro exato).

A aba mostra o preço, os custos, as camadas de markup e os gates P21 da visão
financeira exata única; quando ela não foi avaliada, mostra apenas os motivos.
Não há margem (P − C)/P, semáforo de margem, capital de giro nem alavancas
calculadas sobre os campos legados: essas análises ficam "não avaliado" até a
reconstrução sobre os ledgers exatos (#225, #231).
"""

from __future__ import annotations

from typing import Any

from openpyxl import Workbook

from concilium.application.scheduling.exact_financial_document import (
    APROXIMACAO_TEXTO,
    LINHAS,
    analise_nao_avaliada,
    gate_line,
    is_evaluated,
    not_evaluated_lines,
    resultado_section,
)
from concilium.domain.models.canonical import CanonicalModel

from ...styles import (
    _C,
    _align,
    _auto_fit_columns,
    _border,
    _fill,
    _font,
    _freeze,
    _label,
    _section_row,
    _set_col_widths,
    _title_row,
)


def render_resultado_ml(
    wb: Workbook,
    canonical: CanonicalModel,
    diretos_total_row: int | None = None,
    indiretos_refs: dict[str, int] | None = None,
    planejamento_total_row: int | None = None,
) -> None:
    """RESULTADO — financeiro exato consolidado (#222).

    Os parâmetros de referência cruzada são mantidos por compatibilidade de
    assinatura; os valores vêm do ledger exato e não de fórmulas sobre as abas
    de catálogo.
    """
    ws = wb.create_sheet("RESULTADO")
    _set_col_widths(ws, [44, 22, 40])
    _freeze(ws, "A3")

    row = 1
    _title_row(ws, row, "RESULTADO FINANCEIRO (EXATO)", 3)
    row += 2

    def bloco(titulo: str) -> None:
        nonlocal row
        _section_row(ws, row, titulo, 3)
        row += 1

    def linha(label: str, valor: Any, nota: str = "", *, destaque: bool = False, fmt: str | None = None) -> None:
        nonlocal row
        fill = _fill(_C["white"]) if row % 2 == 0 else _fill(_C["row_alt"])
        _label(ws, row, 1, label, fill, bold=destaque)
        cell = ws.cell(row=row, column=2, value=valor)
        cell.fill = fill
        cell.border = _border()
        cell.font = _font(bold=destaque, color=_C["preto"])
        if fmt and isinstance(valor, (int, float)):
            cell.number_format = fmt
            cell.alignment = _align("right")
        else:
            cell.alignment = _align("left")
        _label(ws, row, 3, nota, fill, color=_C["nav_md"])
        row += 1

    proj = canonical.projeto
    bloco("PROJETO")
    linha("Nome", proj.nome)
    linha("Tipo de obra", proj.tipo_obra)
    linha("Localização", str(proj.localizacao) if proj.localizacao is not None else "")
    linha("Período", f"{proj.data_inicio} -> {proj.data_termino}")
    linha("Regime", f"{proj.regime_trabalho.dias_semana} dias/sem · {proj.regime_trabalho.horas_dia} h/dia")
    row += 1

    section = resultado_section(canonical)
    bloco("FINANCEIRO EXATO")
    if not is_evaluated(section):
        linha("Financeiro exato", "não avaliado", "Nenhum valor é exibido sem o ledger exato.", destaque=True)
        for motivo in not_evaluated_lines(section):
            linha("Motivo", motivo)
    else:
        valores = section.get("valores") or {}
        exato = section.get("exato") or {}
        for key, label, kind in LINHAS:
            value = valores.get(key)
            if value is not None and kind == "percent":
                value = value * 100
            fmt = '0.00"%"' if kind == "percent" else "R$ #,##0.00"
            linha(label, value, f"exato: {exato.get(key) or '—'}", destaque=key in {"preco", "custo_total"}, fmt=fmt)
        linha("Gates de preço (P21)", (section.get("gates") or {}).get("status"), gate_line(section), destaque=True)
        linha("Nota", APROXIMACAO_TEXTO)
    row += 1

    bloco("ANÁLISES PENDENTES DE RECONSTRUÇÃO EXATA")
    for chave in ("fluxo_caixa", "alavancas_equilibrio"):
        nao = analise_nao_avaliada(chave)
        linha(nao["analise"], "não avaliado", nao["motivo"])
    _auto_fit_columns(ws)
