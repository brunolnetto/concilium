"""N12 (#223): production matches the independent oracle and its golden vector."""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_financial_document import analise_nao_avaliada
from concilium.application.services.concilium_service import ConciliumService
from concilium.application.services.concilium_service._cubo_analitico import (
    FACES_EXATAS,
    FACES_FISICAS,
    _cubo_nao_avaliado,
)
from concilium.domain.models.canonical import CanonicalModel, Resultado
from concilium.domain.models.canonical._canonical_model import LEGACY_FINANCIAL_ANALYTICS
from tests.reference_formalism.resultado_exact_only_reference import (
    LEGACY_ANALYTICS,
    MONETARY_FACES,
    PHYSICAL_FACES,
    REBUILT_ANALYTICS,
    REBUILT_FACES,
    RESULTADO_KEYS,
    exact_state,
    read_analytic,
)
from tests.support.exact_financial import evaluated_resultado, unknown_resultado

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_resultado_exact_only_v1.json").read_text(encoding="utf-8")
)["vectors"]


def _cases(kind: str) -> list[dict]:
    return [c for c in VECTORS if c["case"]["kind"] == kind and "expected" in c]


def _skill06_map() -> dict[str, str]:
    mod = importlib.import_module("concilium.application.skills.manifests.06-resultado-financeiro._consolidacao.skill")
    return mod._ANALISES_LEGADAS


def test_resultado_fields_are_exactly_the_n12_keys() -> None:
    assert set(Resultado.model_fields) == RESULTADO_KEYS


@pytest.mark.parametrize("make", [evaluated_resultado, unknown_resultado])
def test_p21_adapter_state_matches_the_oracle(make) -> None:
    result = make(legacy={})
    expected = exact_state(result.pricing_diagnostics)
    assert {"financeiro_exato": result.financeiro_exato, "motivo_nao_avaliado": result.motivo_nao_avaliado} == expected


@pytest.mark.parametrize("case", _cases("read_resultado"), ids=lambda c: c["case_id"])
def test_reading_a_persisted_result_matches_the_vector(case: dict) -> None:
    loaded = Resultado.model_validate(case["case"]["persisted"])
    assert loaded.model_dump(exclude_unset=True) == case["expected"]


def test_legacy_analytics_sets_agree() -> None:
    assert set(LEGACY_ANALYTICS) == set(_skill06_map())
    assert LEGACY_FINANCIAL_ANALYTICS == set(LEGACY_ANALYTICS) | set(REBUILT_ANALYTICS)
    assert not set(REBUILT_ANALYTICS) & set(CanonicalModel.model_fields)


@pytest.mark.parametrize("case", _cases("read_analytic"), ids=lambda c: c["case_id"])
def test_skill06_and_canonical_read_match_the_vector(case: dict) -> None:
    from tests.unit.domain.models.test_cubo_analitico import _make_canonical

    field = case["case"]["field"]
    if field in REBUILT_ANALYTICS:
        # N14: dropped on read, never persisted, derived on demand.
        assert read_analytic(field, None) == case["expected"]
        payload = _make_canonical(n_atividades=1, with_schedule=False).model_dump(mode="json")
        payload[field] = case["case"]["persisted"]
        assert field not in CanonicalModel.model_validate(payload).model_dump()
        return
    bloco = analise_nao_avaliada(_skill06_map()[field])
    assert (bloco["status"], bloco["rebuild_issue"]) == (case["expected"]["status"], case["expected"]["rebuild_issue"])
    assert read_analytic(field, None) == case["expected"]

    payload = _make_canonical(n_atividades=1, with_schedule=False).model_dump(mode="json")
    payload[field] = case["case"]["persisted"]
    assert getattr(CanonicalModel.model_validate(payload), field) == case["expected"]["value"]


@pytest.mark.parametrize("case", _cases("cube_face"), ids=lambda c: c["case_id"])
def test_cube_contract_matches_the_vector(case: dict) -> None:
    face = case["case"]["face"]
    contract = ConciliumService.get_cubo_projection_contract()["faces"]
    assert contract[face]["status"] == case["expected"]["status"]
    if case["expected"]["status"] == "NOT_EVALUATED":
        assert _cubo_nao_avaliado(face)["rebuild_issue"] == case["expected"]["rebuild_issue"]
    assert set(FACES_FISICAS) == PHYSICAL_FACES
    assert set(FACES_EXATAS) == set(REBUILT_FACES)
    assert set(contract) == PHYSICAL_FACES | set(MONETARY_FACES) | set(REBUILT_FACES)
