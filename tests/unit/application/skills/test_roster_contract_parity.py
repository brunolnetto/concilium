"""Parity: Skill 05 pool contracts under ``inputs["roster_mo"]`` against the N42 goldens (P23, #234)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

import concilium.application.skills as _skills_pkg
from concilium.domain.models.canonical import RecursoContrato
from concilium.domain.services.financial.roster_custo_mo import parse_roster_mo
from concilium.domain.services.financial.roster_custo_mo_substituicao import cobertura_funcao_suficiente

_ = _skills_pkg.run_equipes_e_alocacao  # lazy load puts the skill modules in sys.modules
_SKILL_MOD = sys.modules["_concilium_skillpkg_05_equipes_e_alocacao.skill"]
VECTOR = Path(__file__).resolve().parents[4] / "tests/reference_formalism/vectors/economic_roster_contract_v1.json"


def _cases(kind: str) -> list[dict]:
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


def _run_skill05(contrato: RecursoContrato, roster_raw: list[dict] | None) -> list[RecursoContrato]:
    canonical_in = type(
        "CanonicalStub",
        (),
        {
            "projeto": type("P", (), {"data_base_orcamento": None})(),
            "eap": [],
            "model_copy": lambda self, update=None: update,
        },
    )()
    with (
        patch.object(_SKILL_MOD, "_build_dimensionamento", return_value=[]),
        patch.object(_SKILL_MOD, "_resolve_planejamento_maps", return_value=({}, {})),
        patch.object(_SKILL_MOD, "_aplicar_reconciliacao_planejamento", return_value=None),
        patch.object(_SKILL_MOD, "_build_pool_setup", return_value=({}, {}, {})),
        patch.object(_SKILL_MOD, "_resolve_rcpsp_spec", return_value=({"algo": "cp_sat"}, False)),
        patch.object(_SKILL_MOD, "_processar_pool_contratos", return_value=([contrato], [])),
        patch.object(_SKILL_MOD, "enriquecer_composicao_por_tipo", return_value=None),
        patch.object(_SKILL_MOD, "_processar_instancias_recurso", return_value=([], [], None)),
        patch.object(_SKILL_MOD, "_build_requisitos_e_tipos", return_value=([], {})),
        patch.object(_SKILL_MOD, "_build_alocacoes_pool", return_value=([], {})),
    ):
        inputs = {"roster_mo": roster_raw} if roster_raw is not None else {}
        result = _SKILL_MOD.run_equipes_e_alocacao(canonical_in, inputs, {"insumos": []})
    return result.canonical["contratos_recurso"]


@pytest.mark.parametrize("case", _cases("contract"), ids=lambda c: c["case_id"])
def test_skill05_contract_ignores_the_roster(case: dict) -> None:
    contrato = RecursoContrato(**case["case"]["contract"])
    (out,) = _run_skill05(contrato, case["case"]["roster"])
    dumped = out.model_dump()
    assert {k: dumped[k] for k in case["expected"]} == case["expected"]


@pytest.mark.parametrize("case", _cases("coverage"), ids=lambda c: c["case_id"])
def test_coverage_criterion(case: dict) -> None:
    spec = case["case"]
    roster = parse_roster_mo(spec["roster"])
    assert cobertura_funcao_suficiente(roster, spec["funcao_id"], spec["needed"]) is case["expected"]
