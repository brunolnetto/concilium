"""Independent oracle for N41 (#234): no sharing-opportunity report.

Written from N41 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-sharing-report/1"

REPORT_KEY = "relatorio_oportunidades"
REMOVED_MODELS = ("RelatorioOportunidades", "OportunidadeCompartilhamento", "OportunidadeCompartilhamentoParalelo")
REMOVED_CODES = (
    "VAL-PRE-PROCESSAMENTO-OK",
    "VAL-PRE-PROCESSAMENTO-SKIP",
    "VAL-OPT-INVIAVEL",
    "VAL-OPP-PARALELO-OK",
)
MARKDOWN_SECTION = "Oportunidades de Compartilhamento de Recursos"


class SharingReportError(ValueError):
    """Input outside the N41 contract."""


def read_canonical(persisted: dict[str, Any]) -> dict[str, Any]:
    """N41.1: a persisted canonical keeps every key except the sharing report."""
    if not isinstance(persisted, dict):
        raise SharingReportError("persisted canonical must be an object")
    return {k: v for k, v in persisted.items() if k != REPORT_KEY}


def markdown_has_section(payload: dict[str, Any]) -> bool:
    """N41.3: the Markdown report never renders the sharing section."""
    if not isinstance(payload, dict):
        raise SharingReportError("report payload must be an object")
    return False


def emitted_codes(codes: list[str]) -> list[str]:
    """N41.2: of the validation codes a run could emit, the removed ones never appear."""
    return [c for c in codes if c not in REMOVED_CODES]


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "read_canonical":
        return read_canonical(case["persisted"])
    if kind == "markdown":
        return markdown_has_section(case["payload"])
    if kind == "codes":
        return emitted_codes(case["codes"])
    raise SharingReportError(f"unknown case kind {kind!r}")
