"""N14 (#233): ``build_exact_bdi_memorial`` matches the independent oracle and its vector."""

from __future__ import annotations

import copy
import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_bdi_memorial import build_exact_bdi_memorial
from concilium.application.scheduling.markup_layers import LayerRates
from concilium.application.scheduling.pricing_report_adapter import apply_pricing_report_evidence
from tests.reference_formalism.bdi_memorial_reference import evaluate
from tests.support.exact_financial import _blank, canonical, evaluated_resultado, typed_context, unknown_resultado

ROOT = Path(__file__).resolve().parents[4]
VECTORS = {
    c["case_id"]: c
    for c in json.loads(
        (ROOT / "tests/reference_formalism/vectors/economic_bdi_memorial_v1.json").read_text(encoding="utf-8")
    )["vectors"]
}


def _taxed_resultado():
    ctx = typed_context()
    ctx["markup_layers"] = {
        "MO": LayerRates(F(0), F(0), F(0), F(1, 10)),
        "EQ": LayerRates(F(1, 10), F(1, 50), F(1, 100), F(1, 11), (("ISS", F(1, 20)), ("PIS", F(13, 2000)))),
        "MAT": LayerRates(F(1, 4), F(0), F(0), F(1, 5), (("COFINS", F(3, 100)),)),
        "COMB": LayerRates(F(1, 10), F(0), F(0), F(2, 11)),
        "IND": LayerRates(F(0), F(0), F(0), F(1, 4)),
    }
    ctx["bdi_by_category"] = {c: lr.beta for c, lr in ctx["markup_layers"].items()}
    result = _blank(None)
    apply_pricing_report_evidence(result, {"certification_intent": "PREVIEW", "p20_financial_sources": ctx}, [])
    return result


def _with_layers(resultado, layers):
    resultado.markup_layers = layers
    return resultado


def _json(value):
    return json.loads(json.dumps(value, default=str))


@pytest.mark.parametrize(
    ("case_id", "make"),
    [
        ("fixture_ledger_reproduces_price", evaluated_resultado),
        ("taxes_on_sale_price_enter_tcu_formula", _taxed_resultado),
    ],
)
def test_real_adapter_output_matches_vector(case_id, make) -> None:
    resultado = make()
    case = VECTORS[case_id]
    assert _json(resultado.markup_layers) == case["case"]["markup_layers"]
    assert _json(resultado.pricing_gates) == case["case"]["pricing_gates"]
    assert build_exact_bdi_memorial(canonical(resultado)) == case["expected"]


@pytest.mark.parametrize(
    "case_id",
    [
        "evaluated_without_layers",
        "missing_category_layers",
        "price_not_sum_of_parts",
        "rates_do_not_reproduce_price",
        "total_not_sum_of_categories",
        "no_floor_declared_never_below",
    ],
)
def test_tampered_layers_match_vector(case_id) -> None:
    case = VECTORS[case_id]
    resultado = _with_layers(evaluated_resultado(), copy.deepcopy(case["case"]["markup_layers"]))
    got = build_exact_bdi_memorial(canonical(resultado))
    expected = case["expected"]
    assert got["status"] == expected["status"]
    if expected["status"] == "AVALIADO":
        assert got == expected
    else:
        codes = [m["code"] for m in got["motivos"]]
        if case_id == "evaluated_without_layers":
            # N12.1: without layers the exact result itself is not evaluated, so the view's
            # reason comes first; the memorial guard (CAMADAS_AUSENTES) is defensive.
            assert codes == ["EVIDENCIA_EXATA_INCOMPLETA"]
        else:
            assert codes == [m["code"] for m in expected["motivos"]]
        assert set(got) == {"schema", "status", "motivos"}


def test_not_evaluated_result_yields_no_number() -> None:
    got = build_exact_bdi_memorial(canonical(unknown_resultado()))
    assert got["status"] == "NOT_EVALUATED" == VECTORS["not_evaluated_result_passes_reasons"]["expected"]["status"]
    assert set(got) == {"schema", "status", "motivos"}
    assert got["motivos"]


def test_absurd_legacy_fields_do_not_change_the_memorial() -> None:
    sane = evaluated_resultado(legacy={})
    absurd = evaluated_resultado()
    assert build_exact_bdi_memorial(canonical(sane)) == build_exact_bdi_memorial(canonical(absurd))


def test_vector_case_is_reproduced_by_oracle() -> None:
    for case in VECTORS.values():
        assert evaluate(case["case"]) == case["expected"]
