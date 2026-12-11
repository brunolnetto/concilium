"""Independent oracle for N36 (#234): legacy float money never reaches the documents.

Written from N36 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-legacy-money-documents/1"

INSTANCE_MONEY = (
    "custo_standby", "economia_desmobilizacao_antecipada", "semanas_antecipacao_possivel",
    "custo_ativo_mo", "custo_ativo_eq", "custo_ativo_comb", "custo_ativo_mat",
    "custo_idle_mo", "custo_idle_eq", "custo_mob_instancia", "custo_demob_instancia",
    "custo_instancia_total",
)
SUMMARY_MONEY = ("custo_standby_total",)
TEAM_ROW_FIELDS = ("equipe_id", "item_id", "cpu_id", "permanencia_meses")
PDF_LIFECYCLE_COLUMNS = ("Frente / Recurso", "Tipo", "Mob.", "Desmob.", "Sem. Ativas", "Utiliz.")


class DocumentsError(ValueError):
    """Input outside the N36 contract."""


def instance_record(record: dict[str, Any]) -> dict[str, Any]:
    """N36.1: the served instance record."""
    return {k: v for k, v in record.items() if k not in INSTANCE_MONEY}


def summary_record(record: dict[str, Any]) -> dict[str, Any]:
    """N36.1: the served contract-utilisation summary record."""
    return {k: v for k, v in record.items() if k not in SUMMARY_MONEY}


def team_row(team: dict[str, Any]) -> dict[str, Any]:
    """N36.2: the served EQUIPE row."""
    missing = [k for k in TEAM_ROW_FIELDS if k not in team]
    if missing:
        raise DocumentsError(f"team lacks {missing}")
    return {k: team[k] for k in TEAM_ROW_FIELDS}


def ratio_policy(declared: bool, has_teams: bool) -> list[dict[str, str]]:
    """N36.4: validations recorded for the indirect/direct ratio policy."""
    if not (declared and has_teams):
        return []
    return [{"codigo": "VAL-POL-INDIRETO", "status": "INFO", "marker": "NOT_EVALUATED"}]


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "instance_record":
        return instance_record(case["record"])
    if kind == "summary_record":
        return summary_record(case["record"])
    if kind == "team_row":
        return team_row(case["team"])
    if kind == "pdf_lifecycle_columns":
        return list(PDF_LIFECYCLE_COLUMNS)
    if kind == "ratio_policy":
        return ratio_policy(case["declared"], case["has_teams"])
    raise DocumentsError(f"unknown case kind {kind!r}")
