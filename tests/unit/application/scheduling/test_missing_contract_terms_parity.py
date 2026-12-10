"""#224 (N8 → N11.1): production names the same declared contract term at fault as
the independent oracle, persists it with the contract, and the not-evaluated view
shows it per resource type in its action."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import pytest

from concilium.application.scheduling import p16_tariff_derivation as derivation
from concilium.application.scheduling.exact_financial_view import (
    CONTRACT_TERM_LABELS,
    build_exact_financial_view,
)
from tests.reference_formalism.not_evaluated_reason_reference import missing_contract_terms

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_missing_contract_terms_v1.json").read_text(encoding="utf-8")
)["vectors"]
INSUMO = {"codigo": "R", "tipo": "EQUIPAMENTO", "unidade": "mes", "preco_unitario": "1"}


def _production_terms(case: dict, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Run the production derivation with the catalog active tariff the case declares."""
    active = Fraction(case.get("catalog_active_week", "1"))
    monkeypatch.setattr(derivation, "hourly_contractual_rate", lambda insumo, hours, tipo: active / hours)
    declarations = (
        None
        if case.get("declared") is False
        else {"default": case.get("default", {}), "overrides": {"R": case.get("override", {})}}
    )
    try:
        derivation.derive_p16_tariff(
            "R",
            INSUMO,
            dias_semana=5,
            horas_dia=Fraction(8),
            declarations=declarations,
            currency="BRL",
            catalog_reference="c",
        )
    except derivation.UnknownContractError as exc:
        assert exc.origin == derivation.DECLARACAO
        assert exc.diagnosis() == {"origem": "DECLARACAO", "termos": list(exc.terms), "motivo": str(exc)}
        return list(exc.terms)
    return []


@pytest.mark.parametrize("case", VECTORS, ids=lambda c: c["case_id"])
def test_production_names_the_oracle_term(case: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    assert missing_contract_terms(case["case"]) == case["expected"]
    assert _production_terms(case["case"], monkeypatch) == case["expected"]


def test_every_term_production_can_blame_has_a_reader_label() -> None:
    blamed = {term for case in VECTORS for term in case["expected"]}
    assert blamed <= set(CONTRACT_TERM_LABELS)


def _canonical(*contracts: SimpleNamespace) -> SimpleNamespace:
    return SimpleNamespace(contratos_recurso=list(contracts), resultado=None, p18_consumption_preview=None)


def test_view_action_names_the_missing_terms_per_resource_type() -> None:
    eq = SimpleNamespace(
        contrato_id="C-EQ",
        tipo_id="EQ-ESCAVADEIRA",
        p16_global_assignment=None,
        p16_contrato_desconhecido={"origem": "DECLARACAO", "termos": ["mobilize", "demobilize"], "motivo": "x"},
    )
    mo = SimpleNamespace(
        contrato_id="C-MO",
        tipo_id="MO-OPERADOR",
        p16_global_assignment=None,
        p16_contrato_desconhecido={"origem": "DECLARACAO", "termos": ["regime"], "motivo": "y"},
    )
    ghost = SimpleNamespace(
        contrato_id="C-GH",
        tipo_id="EQ-GHOST",
        p16_global_assignment=None,
        p16_contrato_desconhecido={
            "origem": "CATALOGO",
            "termos": [],
            "motivo": "EQ-GHOST: resource is absent from the catalog",
        },
    )
    view = build_exact_financial_view(_canonical(eq, mo, ghost))
    (reason,) = [r for r in view["reasons"] if r["code"] == "CONTRATO_SEM_TESTEMUNHA_P16"]
    action = reason["action"]
    assert "EQ-ESCAVADEIRA: mobilização (`mobilize`), desmobilização (`demobilize`)" in action
    assert "MO-OPERADOR: regime de standby (`regime`)" in action
    assert "EQ-GHOST: catálogo — EQ-GHOST: resource is absent from the catalog" in action
    assert reason["detail"] == "C-EQ, C-GH, C-MO"
    assert view["status"] == "NAO_AVALIADO" and "price" not in view


def test_view_keeps_the_generic_action_when_no_cause_was_recorded() -> None:
    old = SimpleNamespace(contrato_id="C-OLD", tipo_id="EQ-OLD", p16_global_assignment=None)
    (reason,) = [
        r for r in build_exact_financial_view(_canonical(old))["reasons"] if r["code"] == "CONTRATO_SEM_TESTEMUNHA_P16"
    ]
    assert reason["action"].startswith("Declare os termos contratuais do projeto")
