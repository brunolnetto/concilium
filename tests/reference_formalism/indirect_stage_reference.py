"""Independent oracle for N43 (#234): no float indirect stage in Skill 06.

Written from N43 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-indirect-stage/1"

DROPPED_CANONICAL_KEYS = frozenset({"indiretos", "indiretos_semanal", "indiretos_com_bdi"})
REMOVED_CODES = ("VAL-IND-OK", "VAL-IND-PRECONDICAO", "VAL-IND-POL-01", "VAL-INDIR-MOB-BLOQUEADO")
REMOVED_REPORT_KEY = "INDIRETOS"
REMOVED_SHEETS = (
    "INDIRETOS.DET",
    "EQUIPE.INDIRETO.QSMS",
    "EQUIPE.INDIRETO.TOP",
    "EQUIPE.INDIRETO.LAB",
    "EQUIPE.INDIRETO.ADM",
)
KEPT_SHEET = "INDIRETOS.RES"
DECISION_VARIABLES = ("dv1_crew_template", "dv2_num_equipes", "dv3_start_offset")


class IndirectStageError(ValueError):
    """Input outside the N43 contract."""


def canonical_keys_kept(keys: list[str]) -> list[str]:
    """N43.1 (extends N13.1): top-level canonical keys kept on read."""
    return [k for k in keys if k not in DROPPED_CANONICAL_KEYS]


def codes_kept(codes: list[str]) -> list[str]:
    """N43.2: validation codes Skill 06 may still emit."""
    return [c for c in codes if c not in REMOVED_CODES]


def ratio_policy(declared: bool, has_teams: bool) -> list[dict[str, str]]:
    """N43.2 / N36.4: the declared ratio policy is recorded once as not evaluated."""
    if declared and has_teams:
        return [{"codigo": "VAL-POL-INDIRETO", "status": "INFO", "marker": "NOT_EVALUATED"}]
    return []


def decision_variables_read(record: dict[str, Any]) -> dict[str, Any]:
    """N43.3: a persisted DV4 is ignored; DV1-DV3 kept, missing ones are null."""
    if not isinstance(record, dict):
        raise IndirectStageError("decision variables must be an object")
    return {k: record.get(k) for k in DECISION_VARIABLES}


def scenario_names(dv2_options: int) -> list[str]:
    """N43.3: the base scenario plus one per DV2 option; no DV4 policy scenario."""
    if dv2_options < 0:
        raise IndirectStageError("dv2 option count must be non-negative")
    return ["base_dv"] + [f"dv2_var_{i + 1}" for i in range(dv2_options)]


def report_keys_kept(keys: list[str]) -> list[str]:
    """N43.4: relatorio.json top-level keys."""
    return [k for k in keys if k != REMOVED_REPORT_KEY]


def sheets_kept(names: list[str]) -> list[str]:
    """N43.4: workbook sheets; INDIRETOS.RES stays (exact KPIs only)."""
    return [n for n in names if n not in REMOVED_SHEETS]


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "canonical_keys":
        return canonical_keys_kept(case["keys"])
    if kind == "codes":
        return codes_kept(case["codes"])
    if kind == "ratio_policy":
        return ratio_policy(case["declared"], case["has_teams"])
    if kind == "decision_variables":
        return decision_variables_read(case["record"])
    if kind == "scenarios":
        return scenario_names(case["dv2_options"])
    if kind == "report_keys":
        return report_keys_kept(case["keys"])
    if kind == "sheets":
        return sheets_kept(case["names"])
    raise IndirectStageError(f"unknown case kind {kind!r}")
