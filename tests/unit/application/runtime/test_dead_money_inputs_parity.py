"""Parity: Skill 05 contract, runtime defaults and golden fixtures against the N54 goldens (P23, #234)."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from concilium.application.runtime.mixins.inputs import InputsMixin
from tests.reference_formalism.dead_money_inputs_reference import DEAD_SKILL05_INPUTS, evaluate

ROOT = Path(__file__).resolve().parents[4]
VECTOR = ROOT / "tests/reference_formalism/vectors/economic_dead_money_inputs_v1.json"
MANIFEST = ROOT / "src/concilium/application/skills/manifests/05-equipes-e-alocacao/skill.toml"
FIXTURES = sorted((ROOT / "tests/fixtures/formalism_golden_rfp").glob("spec*.json"))


def _cases(kind: str) -> list[dict]:
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


def test_skill05_contract_has_no_dead_money_input() -> None:
    declared = tomllib.loads(MANIFEST.read_text(encoding="utf-8"))["inputs"]["optional"]
    assert declared == evaluate({"kind": "skill05_optional", "declared": declared})
    assert not DEAD_SKILL05_INPUTS & set(declared)


@pytest.mark.parametrize("case", _cases("skill05_defaults"), ids=lambda c: c["case_id"])
def test_runtime_injects_no_encargos_default(case: dict) -> None:
    mixin = InputsMixin.__new__(InputsMixin)
    mixin.load_jurisdicao = MagicMock(return_value={"motor_encargos_sociais": case["case"]["jurisdicao"]})
    project = SimpleNamespace(meta={}, id="p", root=Path("."))
    contexto = SimpleNamespace(jurisdicao_id="BR")
    result = mixin._apply_runtime_defaults("05-equipes-e-alocacao", project, contexto, dict(case["case"]["inputs"]))
    assert result == case["expected"]
    mixin.load_jurisdicao.assert_not_called()


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_golden_fixtures_carry_no_dead_money_key(path: Path) -> None:
    assert len(FIXTURES) == 2
    assert evaluate({"kind": "fixture_keys", "document": json.loads(path.read_text(encoding="utf-8"))}) == []
