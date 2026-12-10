"""N24 (#257): the exact per-item break-even matches the independent oracle."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from concilium.application.scheduling import exact_break_even
from concilium.application.scheduling.exact_break_even import break_even_from, build_exact_break_even

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_break_even_v1.json").read_text(encoding="utf-8")
)["vectors"]


@pytest.mark.parametrize("case", VECTORS, ids=lambda c: c["case_id"])
def test_production_matches_vector(case: dict) -> None:
    c = case["case"]
    assert break_even_from(c["custo"], c["envelope"], c["eap"], c["atividades"]) == case["expected"]


def test_builder_reads_eap_and_activities_from_the_canonical(monkeypatch) -> None:
    case = next(c for c in VECTORS if c["case_id"] == "activities_aggregate_to_item")["case"]
    monkeypatch.setattr(exact_break_even, "build_exact_activity_costs", lambda _c: case["custo"])
    monkeypatch.setattr(exact_break_even, "read_catalog_envelope", lambda _c: case["envelope"])
    canonical = {
        "eap": [{"item_id": "I1", "quantitativo": 7.5}],
        "atividades": [{"atividade_id": "a1", "eap_item_id": "I1"}, {"atividade_id": "a2", "eap_item_id": "I1"}],
    }
    got = build_exact_break_even(canonical)
    assert got["status"] == "AVALIADO"
    assert (got["itens"][0]["quantidade"], got["itens"][0]["pu_catalogo"]) == ("15/2", "8")


def test_persisted_legacy_break_even_is_dropped_on_read() -> None:
    from concilium.domain.models.canonical import CanonicalModel
    from tests.unit.domain.models.test_cubo_analitico import _make_canonical

    payload = _make_canonical(n_atividades=1, with_schedule=False).model_dump(mode="json")
    payload["ponto_equilibrio"] = [{"item_id": "I1", "custo_venda_cpu": 640000.0, "delta": -1.0}]
    loaded = CanonicalModel.model_validate(payload)
    assert "ponto_equilibrio" not in loaded.model_dump()
    assert "ponto_equilibrio" not in CanonicalModel.model_fields
