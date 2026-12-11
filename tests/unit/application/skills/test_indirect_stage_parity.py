"""Parity: production against the N43 goldens (P23, #234) — no float indirect stage."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from concilium.application.scenarios.runner_dv import generate_dv_variations
from concilium.domain.models.canonical import CanonicalModel
from concilium.domain.models.project.decision_variables import DecisionVariables
from tests.reference_formalism.indirect_stage_reference import REMOVED_CODES

ROOT = Path(__file__).resolve().parents[4]
VECTOR = ROOT / "tests/reference_formalism/vectors/economic_indirect_stage_v1.json"
SKILL06 = ROOT / "src/concilium/application/skills/manifests/06-resultado-financeiro"


def _cases(kind: str) -> list[dict]:
    # Error cases are oracle-only input checks.
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


def _skill06():
    from concilium.application.skills import _load

    _load("06-resultado-financeiro", "run_resultado_financeiro")
    return sys.modules["_concilium_skillpkg_06_resultado_financeiro.skill"]


@pytest.mark.parametrize("case", _cases("canonical_keys"), ids=lambda c: c["case_id"])
def test_persisted_canonical_drops_indirect_keys(case: dict) -> None:
    raw = json.loads((ROOT / "tests/samples/01-terraplenagem-feliz.json").read_text(encoding="utf-8"))
    raw["indiretos"] = [{"categoria": "ADM", "descricao": "adm", "custo_total": 1.0}]
    raw["indiretos_semanal"] = [{"semana": "2026-W01", "categoria": "ADM", "custo": 1.0}]
    raw["indiretos_com_bdi"] = [{"categoria": "ADM", "custo_sem_bdi": 1.0}]
    dumped = CanonicalModel.model_validate(raw).model_dump()
    assert [k for k in case["case"]["keys"] if k in dumped] == case["expected"]


@pytest.mark.parametrize("case", _cases("codes"), ids=lambda c: c["case_id"])
def test_skill06_sources_cannot_emit_removed_codes(case: dict) -> None:
    removed = [c for c in case["case"]["codes"] if c not in case["expected"]]
    assert tuple(removed) == REMOVED_CODES
    assert not (SKILL06 / "_indiretos").exists()
    for source in SKILL06.rglob("*.py"):
        text = source.read_text(encoding="utf-8")
        assert not any(f'"{code}"' in text for code in removed), source


@pytest.mark.parametrize("case", _cases("ratio_policy"), ids=lambda c: c["case_id"])
def test_ratio_policy(case: dict) -> None:
    spec = case["case"]
    perfil = {"razao_indireto_direto_alvo": {"min": 0.1, "max": 0.2}} if spec["declared"] else {}
    equipes = [SimpleNamespace(custo_total=1.0)] if spec["has_teams"] else []
    item = _skill06()._razao_indireto_direto_nao_avaliada(perfil, SimpleNamespace(equipes_diretas=equipes))
    got = [] if item is None else [{"codigo": item.codigo, "status": item.status, "marker": "NOT_EVALUATED"}]
    assert got == case["expected"]
    assert item is None or item.mensagem.startswith("NOT_EVALUATED")


@pytest.mark.parametrize("case", _cases("decision_variables"), ids=lambda c: c["case_id"])
def test_persisted_dv4_is_ignored(case: dict) -> None:
    assert DecisionVariables.model_validate(case["case"]["record"]).model_dump() == case["expected"]


@pytest.mark.parametrize("case", _cases("scenarios"), ids=lambda c: c["case_id"])
def test_scenarios_cover_dv1_to_dv3_only(case: dict) -> None:
    options = [{"A": {"2026-W01": i + 1}} for i in range(case["case"]["dv2_options"])]
    assert [c.nome for c in generate_dv_variations(None, options)] == case["expected"]
