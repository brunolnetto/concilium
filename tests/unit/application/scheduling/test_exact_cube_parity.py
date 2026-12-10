"""N18 (#232): ``build_exact_cube`` and its faces match the independent oracle."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_cube import build_exact_cube, cube_face
from concilium.application.services.analytics.cube_projection_views import (
    exact_categoria,
    exact_componente,
    resolve_exact_cube_rows,
)
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_cube_v1.json").read_text(encoding="utf-8")
)["vectors"]


def _canonical_for(case: dict):
    resultado = evaluated_resultado()
    p20 = dict(resultado.p20_financial_reconciliation)
    p20["postings"] = case["postings"]
    if case["event_attribution"] is None:
        p20.pop("event_attribution")
    else:
        p20["event_attribution"] = case["event_attribution"]
    resultado.p20_financial_reconciliation = p20
    resultado.markup_layers = {**resultado.markup_layers, "by_category": case["by_category"]}
    resultado.pricing_diagnostics = {
        **resultado.pricing_diagnostics,
        "operational_price": case["price"],
        "total_cost": case["total_cost"],
    }
    return canonical(resultado)


def _expected_cube(case: dict) -> dict:
    return case["expected"].get("cubo", case["expected"])


@pytest.mark.parametrize(
    "case",
    [c for c in VECTORS if c["case"]["financeiro"]["status"] == "AVALIADO"],
    ids=lambda c: c["case_id"],
)
def test_production_matches_vector(case: dict) -> None:
    got = build_exact_cube(_canonical_for(case["case"]))
    expected = _expected_cube(case)
    if expected["status"] == "AVALIADO":
        assert got["status"] == "AVALIADO"
        assert {k: v for k, v in got.items() if k != "celulas"} == {k: v for k, v in expected.items() if k != "celulas"}
        for g, e in zip(got["celulas"], expected["celulas"], strict=True):
            assert g == e
    else:
        assert got["status"] == expected["status"]
        assert [m["code"] for m in got["motivos"]] == [m["code"] for m in expected["motivos"]]
        assert set(got) == {"schema", "status", "motivos"}
    if "face" in case["case"]:
        f = case["case"]["face"]
        assert cube_face(
            got,
            f["nome"],
            f.get("granularidade", "mes"),
            f.get("top_n", 300),
            categoria=f.get("categoria"),
            componente=f.get("componente"),
            atividade=f.get("atividade"),
        ) == case["expected"]["linhas"]


def test_fixture_cells_are_the_real_adapter_output() -> None:
    case = next(c for c in VECTORS if c["case_id"] == "fixture_real_adapter_cells")
    assert build_exact_cube(canonical(evaluated_resultado())) == case["expected"]


def test_not_evaluated_result_yields_no_number() -> None:
    got = build_exact_cube(canonical(unknown_resultado()))
    assert got["status"] == "NOT_EVALUATED" and set(got) == {"schema", "status", "motivos"} and got["motivos"]


def test_legacy_filter_vocabulary_maps_to_exact_codes() -> None:
    assert [exact_categoria(c) for c in ("mao_obra", "equipamento", "material", "diesel", "EQ")] == [
        "MO", "EQ", "MAT", "COMB", "EQ"
    ]
    assert [exact_componente(c) for c in ("custo_direto", "overhead_r", "overhead_cr", "margem_l", "tributo_iss")] == [
        "custo", "overhead_rsg", "overhead_rsg", "lucro", "tributo:ISS"
    ]


def test_api_rows_carry_exact_values_and_filters() -> None:
    case = next(c for c in VECTORS if c["case_id"] == "face_filters_and_top_n")
    rows, cols, hint, unit, meta = resolve_exact_cube_rows(
        _canonical_for(case["case"]), "atividade_componente", "mes", 1,
        categoria="equipamento", componente="margem_l",
    )
    assert [(r["atividade_id"], r["componente_bdi"], r["valor_exato"]) for r in rows] == [
        (linha["atividade"], linha["componente"], linha["valor"]) for linha in case["expected"]["linhas"]
    ]
    assert hint == "heatmap" and unit == "currency_brl" and meta["status"] == "AVALIADO"
    assert {c["id"] for c in cols} == {"atividade_id", "componente_bdi", "valor_rs", "valor_exato"}
    empty, *_rest, meta_ne = resolve_exact_cube_rows(canonical(unknown_resultado()), "tempo_natureza", "mes", 10)
    assert empty == [] and meta_ne["status"] == "NOT_EVALUATED"
