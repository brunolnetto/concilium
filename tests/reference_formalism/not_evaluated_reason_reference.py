"""Independent oracle: classification of a recorded not-evaluated cause (N11).

The recorded text (``pricing_diagnostics.reason``) is classified by an ordered
table of markers; the first row with a marker in the text wins, case-insensitive.
Stdlib only; written from the N11 table (and, for #224, the N8 contract-term rule), not from production code.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

VERSION = "formalism-not-evaluated-reason/1"

GENERIC = "missing p21_pricing_evidence"
TABLE: tuple[tuple[tuple[str, ...], str], ...] = (
    (("site_indirects", "site-indirects", "site indirects"), "ESCOPO_INDIRETOS_CANTEIRO"),
    (("bdi_projeto_exato", "floating point", "exact form"), "BDI_PROJETO_NAO_EXATO"),
    (
        (
            "precificacao_exata",
            "tabela_bdi",
            "piso_bdi_regulatorio",
            "escopo_estoque",
            "faixa_margem_aceitavel",
            "regulatory bdi floor",
            "work type",
        ),
        "TERMOS_DE_PRECO_DO_PERFIL",
    ),
    (("markup layers", "markup_layers"), "CAMADAS_MARKUP_NAO_DECLARADAS"),
    (("p18_consumption_preview_enabled",), "LEDGERS_EXATOS_DESATIVADOS"),
)


class ReasonError(ValueError):
    pass


def classify_recorded_reason(case: dict[str, Any]) -> str:
    recorded = case.get("recorded")
    if not isinstance(recorded, str) or not recorded.strip():
        raise ReasonError("a recorded reason must be nonempty text")
    text = recorded.lower()
    if GENERIC in text:
        return "DECLARACAO_PRECO_AUSENTE" if case.get("unwitnessed_contracts") else "MOTIVO_NAO_REGISTRADO"
    for markers, code in TABLE:
        if any(marker in text for marker in markers):
            return code
    return "P21_NAO_AVALIADO"


# ---------------------------------------------------------------------------
# #224: which declared contract term is missing, per resource (N8 → N11)
# ---------------------------------------------------------------------------

CONTRACT_TERMS_VERSION = "formalism-contract-missing-terms/1"
REQUIRED_TERMS = ("regime", "mobilize", "demobilize", "max_idle_gap", "source")
STANDBY_REGIMES = ("FULL_RATE_STANDBY", "DISCOUNTED_STANDBY")


def _exact(value: Any) -> Fraction | None:
    """A finite decimal or ``a/b`` string; floats and anything else are not exact."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        amount = Fraction(value)
    except (ValueError, ZeroDivisionError):
        return None
    return amount if amount >= 0 else None


def missing_contract_terms(case: dict[str, Any]) -> list[str]:
    """Declared terms at fault for one resource, in N8 order; [] when its terms are complete.

    ``declared: false`` = the project declares no contract terms at all. ``default`` and
    ``override`` merge field by field. Without a declared ``active_week`` the active tariff
    is the catalog's, given exactly as ``catalog_active_week``.
    """
    if case.get("declared") is False:
        return list(REQUIRED_TERMS)
    terms = {**case.get("default", {}), **case.get("override", {})}
    missing = [term for term in REQUIRED_TERMS if term not in terms]
    if missing:
        return missing
    if terms["regime"] not in STANDBY_REGIMES:
        return ["regime"]
    gap = terms["max_idle_gap"]
    if type(gap) is not int or gap < 0:
        return ["max_idle_gap"]
    if not isinstance(terms["source"], str) or not terms["source"].strip():
        return ["source"]
    if "active_week" in terms:
        active = _exact(terms["active_week"])
        if active is None:
            return ["active_week"]
    else:
        active = Fraction(case["catalog_active_week"])
    if terms["regime"] == "FULL_RATE_STANDBY":
        if "idle_week" in terms and _exact(terms["idle_week"]) != active:
            return ["idle_week"]
    else:
        idle = _exact(terms.get("idle_week"))
        if idle is None or idle >= active:
            return ["idle_week"]
    feasible = terms.get("gap_max_viavel", gap)
    if type(feasible) is not int or feasible < 0:
        return ["gap_max_viavel"]
    for term in ("mobilize", "demobilize"):
        if _exact(terms[term]) is None:
            return [term]
    return []
