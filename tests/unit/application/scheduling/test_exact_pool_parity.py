"""N19 (#232): ``build_exact_pool`` and its faces match the independent oracle."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_pool import FACES_SEM_TESTEMUNHA, build_exact_pool, pool_face
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_pool_v1.json").read_text(encoding="utf-8")
)["vectors"]


def _canonical_for(case: dict):
    resultado = evaluated_resultado()
    p20 = dict(resultado.p20_financial_reconciliation)
    p20["postings"] = case["postings"]
    p20["event_attribution"] = case["event_attribution"]
    resultado.p20_financial_reconciliation = p20
    resultado.markup_layers = {**resultado.markup_layers, "by_category": case["by_category"]}
    resultado.pricing_diagnostics = {
        **resultado.pricing_diagnostics,
        "operational_price": case["price"],
        "total_cost": case["total_cost"],
    }
    return canonical(resultado)


def _expected_pool(case: dict) -> dict:
    return case["expected"].get("pool", case["expected"])


@pytest.mark.parametrize(
    "case",
    [c for c in VECTORS if c["case"]["financeiro"]["status"] == "AVALIADO"],
    ids=lambda c: c["case_id"],
)
def test_production_matches_vector(case: dict) -> None:
    got = build_exact_pool(_canonical_for(case["case"]))
    expected = _expected_pool(case)
    if expected["status"] == "AVALIADO":
        assert got == expected
    else:
        assert got["status"] == expected["status"]
        assert [m["code"] for m in got["motivos"]] == [m["code"] for m in expected["motivos"]]
        assert set(got) == {"schema", "status", "motivos"}
    if "face" in case["case"]:
        f = case["case"]["face"]
        assert pool_face(
            got, f["nome"], f.get("top_n", 300), instancia=f.get("instancia"), recurso=f.get("recurso")
        ) == case["expected"]["linhas"]


def test_fixture_pool_is_the_real_adapter_output() -> None:
    case = next(c for c in VECTORS if c["case_id"] == "fixture_real_adapter_pool")
    assert build_exact_pool(canonical(evaluated_resultado())) == case["expected"]


def test_not_evaluated_result_yields_no_number() -> None:
    got = build_exact_pool(canonical(unknown_resultado()))
    assert got["status"] == "NOT_EVALUATED" and set(got) == {"schema", "status", "motivos"} and got["motivos"]
    assert pool_face(got, "instancia_ciclo_vida") == []


def test_faces_without_exact_witness_are_declared() -> None:
    assert {f: r["code"] for f, r in FACES_SEM_TESTEMUNHA.items()} == {
        "economia_pool": "CONTRAFACTUAL_AUTONOMO_AUSENTE",
        "causa_custo": "IMPUTACAO_NAO_REGISTRADA",
    }
    with pytest.raises(ValueError):
        pool_face(build_exact_pool(canonical(evaluated_resultado())), "economia_pool")
