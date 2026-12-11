"""Parity: production against the N44 goldens (P23, #234) — no float BDI resolution."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from concilium.application.skills import load_skill_stage, run_resultado_financeiro
from concilium.domain.models.canonical import CanonicalModel
from tests.reference_formalism.legacy_bdi_reference import RUNTIME_KEY
from tests.unit.application.skills.test_nep041_f4_resultado_financeiro import (
    _PERFIL,
    _base_canonical,
    _catalogo_minimo,
)

ROOT = Path(__file__).resolve().parents[4]
VECTOR = ROOT / "tests/reference_formalism/vectors/economic_legacy_bdi_v1.json"
SKILL06 = ROOT / "src/concilium/application/skills/manifests/06-resultado-financeiro"


def _cases(kind: str) -> list[dict]:
    # Error cases are oracle-only input checks.
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


@pytest.mark.parametrize("case", _cases("pricing"), ids=lambda c: c["case_id"])
def test_legacy_bdi_inputs_do_not_change_the_catalog_price(case: dict) -> None:
    run_precificacao = load_skill_stage("06-resultado-financeiro", "_precificacao", "run_precificacao_unitaria")
    base = run_precificacao(_base_canonical(), {}, _catalogo_minimo(), _PERFIL)
    legacy = run_precificacao(_base_canonical(), case["case"]["inputs"], _catalogo_minimo(), _PERFIL)
    assert base.canonical.planejamento  # not vacuous
    dumped = [p.model_dump() for p in legacy.canonical.planejamento]
    assert dumped == [p.model_dump() for p in base.canonical.planejamento]
    assert [(v.codigo, v.status) for v in legacy.validacoes] == [(v.codigo, v.status) for v in base.validacoes]


@pytest.mark.parametrize("case", _cases("codes"), ids=lambda c: c["case_id"])
def test_skill06_emits_no_removed_code(case: dict) -> None:
    removed = [c for c in case["case"]["codes"] if c not in case["expected"]]
    inputs = {"bdi_aplicado": {"material": 0, "diesel": 1.5, "mao_obra": 1.5, "equipamentos": 1.5}}
    result = run_resultado_financeiro(_base_canonical(), inputs, _catalogo_minimo(), _PERFIL)
    codes = {v.codigo for v in result.validacoes}
    assert "VAL-CONSOL-OK" in codes  # both stages ran: not vacuous
    assert not codes & set(removed)
    for source in SKILL06.rglob("*.py"):
        text = source.read_text(encoding="utf-8")
        assert not any(f'"{code}"' in text for code in removed), source


@pytest.mark.parametrize("case", _cases("canonical_keys"), ids=lambda c: c["case_id"])
def test_persisted_canonical_drops_tabela_bdi_efetiva(case: dict) -> None:
    raw = json.loads((ROOT / "tests/samples/01-terraplenagem-feliz.json").read_text(encoding="utf-8"))
    raw["tabela_bdi_efetiva"] = {"mao_obra": {"ac": 0.04}}
    dumped = CanonicalModel.model_validate(raw).model_dump()
    assert [k for k in case["case"]["keys"] if k in dumped] == case["expected"]


@pytest.mark.parametrize("case", _cases("runtime"), ids=lambda c: c["case_id"])
def test_runtime_adds_no_float_bdi_rates(case: dict) -> None:
    from concilium.application.runtime.mixins.inputs import InputsMixin

    mixin = InputsMixin.__new__(InputsMixin)
    aliquotas = case["case"]["aliquotas"]
    motor = {} if aliquotas is None else {"motor_tributario_bdi": {"aliquotas": aliquotas}}
    mixin.load_jurisdicao_com_fallback = MagicMock(return_value=(motor, []))
    project = MagicMock()
    project.meta = {"nome": "Test", "tipo_obra": "terraplenagem"}
    project.read_json.return_value = {}
    project.id = "proj-1"
    contexto = MagicMock()
    contexto.jurisdicao_id = "jur-1"
    result = mixin._apply_runtime_defaults("06-resultado-financeiro", project, contexto, {})
    assert [k for k in (RUNTIME_KEY,) if k in result] == case["expected"]
    mixin.load_jurisdicao_com_fallback.assert_not_called()
