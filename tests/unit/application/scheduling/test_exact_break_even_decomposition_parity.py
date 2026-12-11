"""Parity of production N25 (#258) with the independent oracle's vector."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_break_even import break_even_from
from concilium.application.scheduling.exact_break_even_decomposition import decomposition_from

VECTOR = Path(__file__).parents[4] / "tests/reference_formalism/vectors/economic_break_even_decomposition_v2.json"


def _cases() -> list[dict]:
    return json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]


@pytest.mark.parametrize("case", _cases(), ids=lambda c: c["case_id"])
def test_production_matches_the_oracle_vector(case: dict) -> None:
    c = deepcopy(case["case"])
    envelope = {"status": "AVALIADO", "itens": [{"item": e["item"], "total": e["total"]} for e in c["envelope_itens"]]}
    pe = break_even_from(c["custo"], envelope, c["eap"], c["atividades"])
    got = decomposition_from(
        pe, c["custo"], c["envelope_itens"], c["regime"], c["cronograma"], c["fontes"], c["eap"], c["atividades"]
    )
    assert got == case["expected"]


def test_per_front_rate_witness_sources() -> None:
    """N25.1: catalog decimal (exact), element graph (6-decimal derivation), flow graph and fallback (None)."""
    from importlib import import_module

    mod = import_module("concilium.application.skills.manifests.04-cronograma._skill_helpers._exact_witness")
    lookup = {"P1": {"id": "P1", "producao_horaria": 99.6}}
    assert mod.per_front_rate_witness({"producao_id_ref": "P1"}, lookup) == "498/5"
    flow = {"P2": {"id": "P2", "producao_horaria": 10.0, "grafo_sinergia": {"arestas_fluxo": [{"x": 1}]}}}
    assert mod.per_front_rate_witness({"producao_id_ref": "P2"}, flow) is None
    assert mod.per_front_rate_witness({"codigo": "SEM-PRODUCAO"}, lookup) is None
    assert mod.per_front_rate_witness(None, lookup) is None


def test_builder_without_persisted_rates_is_not_evaluated(monkeypatch) -> None:
    """An envelope persisted before N22.1 carried the rates: TAXAS_AUSENTES, the gap stays exact."""
    from concilium.application.scheduling import exact_break_even

    case = next(c for c in _cases() if c["case_id"] == "hand_checked_all_columns")["case"]
    envelope = {"status": "AVALIADO", "itens": [{"item": "I1", "total": "640"}]}
    monkeypatch.setattr(exact_break_even, "build_exact_activity_costs", lambda _c: case["custo"])
    monkeypatch.setattr(exact_break_even, "read_catalog_envelope", lambda _c: envelope)
    sem_taxas = {"itens": [{"item": "I1", "contratual": "550", "consumivel": "90"}]}
    canonical = {"eap": [{"item_id": "I1", "quantitativo": 110}], "atividades": [],
                 "resultado": {"catalog_envelope": sem_taxas}}
    pe = exact_break_even.build_exact_break_even(canonical)
    assert pe["status"] == "AVALIADO" and pe["totais"]["gap"] == "330"
    assert pe["decomposicao"]["status"] == "NOT_EVALUATED"
    assert [m["code"] for m in pe["decomposicao"]["motivos"]] == ["TAXAS_AUSENTES"]
