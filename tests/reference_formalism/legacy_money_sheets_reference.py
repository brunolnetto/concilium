"""Independent oracle for N38 (#234): result-workbook sheets without legacy team money.

Written from N38 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-legacy-money-sheets/1"

COLUMNS: dict[str, list[str]] = {
    "EQUIPE.DIRETO": ["Item ID", "CPU ID", "Nome / Tipo", "Papel", "Qtd", "Perm. (m)", "Nº Eq."],
    "DIRETOS.DET": ["Tipo", "Código", "Descrição", "Papel", "Qtd", "Perm. (meses)"],
    "MEMORIAL.MAO_OBRA": ["Funcao ID", "Descricao", "Papel", "Qtd Base"],
    "MEMORIAL.EQUIPAMENTOS": ["Equip ID", "Descricao", "Qtd Base", "Consumo (L/h)"],
    "MEMORIAL.CATALOGO/2": ["Item ID", "CPU ID", "Função ID", "Descrição", "Num. Pessoas", "Cat. Sindical"],
    "MEMORIAL.CATALOGO/3": ["Item ID", "CPU ID", "Equip. ID", "Descrição", "Num. Unidades", "Consumo (L/h)"],
    "CAMPANHA.FROTA": [
        "Instancia", "Tipo Equip.", "Sem. Entrada", "Sem. Saida", "Sem. Ativas", "Sem. Standby", "Atividades",
    ],
}


class SheetsError(ValueError):
    """Input outside the N38 contract."""


def columns(sheet: str) -> list[str]:
    """N38.1: the header of a sheet (or catalog section)."""
    if sheet not in COLUMNS:
        raise SheetsError(f"unknown sheet {sheet!r}")
    return list(COLUMNS[sheet])


def fuel_row(consumption_l_h: float) -> dict[str, Any]:
    """N38.2: a DIRETOS.DET fuel row exists iff consumption is declared, and carries it."""
    if consumption_l_h > 0:
        return {"row": True, "label": f"Diesel S-10 ({consumption_l_h:.1f} L/h)"}
    return {"row": False}


def leaked(cell_values: list[Any], legacy_values: list[float]) -> list[float]:
    """N38.4: the legacy money values that appear in the cells (must be empty)."""
    present = {v for v in cell_values if isinstance(v, (int, float)) and not isinstance(v, bool)}
    return [v for v in legacy_values if v in present]


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "columns":
        return columns(case["sheet"])
    if kind == "fuel_row":
        return fuel_row(case["consumo"])
    if kind == "leaked":
        return leaked(case["cells"], case["legacy"])
    if kind == "defined_names":
        return sorted(n for n in case["names"] if n != "TOTAL_DIRETO")
    raise SheetsError(f"unknown case kind {kind!r}")
