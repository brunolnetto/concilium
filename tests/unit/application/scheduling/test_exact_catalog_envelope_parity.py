"""N22 (#255): the persisted per-item catalog envelope and its reader match the oracle."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import pytest

from concilium.application.scheduling import exact_catalog_envelope
from concilium.application.scheduling.catalog_cost_envelope import ActivityCatalogCost, CatalogCostEnvelope
from concilium.application.scheduling.exact_catalog_envelope import read_catalog_envelope
from tests.reference_formalism.catalog_envelope_items_reference import digest

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_catalog_envelope_items_v1.json").read_text(encoding="utf-8")
)["vectors"]


@pytest.mark.parametrize("case", VECTORS, ids=lambda c: c["case_id"])
def test_reader_matches_vector(case: dict, monkeypatch) -> None:
    c = case["case"]
    view = {"status": c["exato"]["status"], "reasons": c["exato"]["motivos"],
            "catalog_benchmark": c["catalog_benchmark"]}
    monkeypatch.setattr(exact_catalog_envelope, "build_exact_financial_view", lambda _canonical: view)
    got = read_catalog_envelope({"resultado": {"catalog_envelope": c["envelope"]}})
    assert got == case["expected"]


def test_producer_persists_what_the_oracle_reads() -> None:
    """The persisted form of the production envelope has the oracle's fingerprint (N22.1)."""
    envelope = CatalogCostEnvelope((
        ActivityCatalogCost("B", Fraction(28), Fraction(150)),
        ActivityCatalogCost("A", Fraction(290), Fraction(200)),
    ))
    persisted = envelope.persisted()
    assert [i["item"] for i in persisted["itens"]] == ["B", "A"]  # EAP order, not sorted
    assert persisted["total"] == "668"
    assert persisted["fingerprint"] == envelope.fingerprint() == digest(persisted["itens"], "668")


def test_pricing_unknown_clears_the_envelope() -> None:
    from concilium.application.scheduling.pricing_report_adapter import _unknown
    from concilium.domain.models.canonical import Resultado

    result = Resultado(catalog_envelope={"schema": "x"})
    _unknown(result, [], "PREVIEW", "sem evidência")
    assert result.catalog_envelope is None
