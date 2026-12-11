"""Independent oracle for N44 (#234): no float BDI resolution in Skill 06.

Written from N44 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-legacy-bdi/1"

LEGACY_INPUTS = ("bdi_aplicado", "tax_scenario", "tabela_bdi", "aliquotas_bdi_jurisdicao")
REMOVED_PRICING_CODES = (
    "VAL-POL-BDI",
    "VAL-BDI-FONTE",
    "VAL-BDI-PARSE",
    "VAL-BDI-JURISDICAO",
    "VAL-BDI-REGIME",
    "VAL-BDI-MARGEM-INSUFICIENTE",
)
REMOVED_CONSOLIDATION_CODES = (
    "VAL-CONSOL-BDI-FONTE",
    "VAL-CONSOL-BDI-PARSE",
    "VAL-CONSOL-BDI-PERFIL",
    "VAL-CONSOL-BDI-JURISDICAO",
    "VAL-CONSOL-BDI-REGIME",
)
REMOVED_CODES = REMOVED_PRICING_CODES + REMOVED_CONSOLIDATION_CODES
DROPPED_CANONICAL_KEY = "tabela_bdi_efetiva"
RUNTIME_KEY = "aliquotas_bdi_jurisdicao"


class LegacyBdiError(ValueError):
    """Input outside the N44 contract."""


def planejamento_after(planejamento: list[dict[str, Any]], inputs: dict[str, Any]) -> list[dict[str, Any]]:
    """N44.1: the catalog planejamento does not depend on any legacy BDI input."""
    unknown = set(inputs) - set(LEGACY_INPUTS)
    if unknown:
        raise LegacyBdiError(f"not a legacy BDI input: {sorted(unknown)}")
    return [dict(item) for item in planejamento]


def codes_kept(codes: list[str]) -> list[str]:
    """N44.1/N44.2: validation codes Skill 06 may still emit."""
    return [c for c in codes if c not in REMOVED_CODES]


def canonical_keys_kept(keys: list[str]) -> list[str]:
    """N44.2: top-level canonical keys kept on read."""
    return [k for k in keys if k != DROPPED_CANONICAL_KEY]


def runtime_keys_added(jurisdiction_aliquotas: dict[str, Any] | None) -> list[str]:
    """N44.3: the runtime adds no float BDI rates to Skill 06, whatever the jurisdiction declares."""
    _ = jurisdiction_aliquotas
    return []


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "pricing":
        return planejamento_after(case["planejamento"], case["inputs"])
    if kind == "codes":
        return codes_kept(case["codes"])
    if kind == "canonical_keys":
        return canonical_keys_kept(case["keys"])
    if kind == "runtime":
        return runtime_keys_added(case.get("aliquotas"))
    raise LegacyBdiError(f"unknown case kind {kind!r}")
