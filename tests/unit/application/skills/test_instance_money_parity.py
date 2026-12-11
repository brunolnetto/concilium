"""Parity: Skill 05 instance money and causal partition against the N39 goldens (P23, #234)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from concilium.domain.models.canonical import InstanciaRecurso, RecursoContrato

ROOT = Path(__file__).resolve().parents[4]
VECTOR = ROOT / "tests/reference_formalism/vectors/economic_instance_money_v1.json"
HELPERS = ROOT / "src/concilium/application/skills/manifests/05-equipes-e-alocacao/_skill_helpers/__init__.py"


def _helpers():
    name = "_n39_skill05_helpers"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, HELPERS, submodule_search_locations=[str(HELPERS.parent)])
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


def _cases(kind: str) -> list[dict]:
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


def _read(model, case: dict) -> None:
    persisted = case["case"]["persisted"]
    dumped = model.model_validate(persisted).model_dump()
    dropped = set(persisted) - set(case["expected"])
    assert not dropped & set(dumped) and not dropped & set(model.model_fields)
    for key, value in case["expected"].items():
        assert dumped[key] == value


@pytest.mark.parametrize("case", _cases("read_instance"), ids=lambda c: c["case_id"])
def test_instance_reads_without_money(case: dict) -> None:
    _read(InstanciaRecurso, case)  # N39.1


@pytest.mark.parametrize("case", _cases("read_contract"), ids=lambda c: c["case_id"])
def test_contract_reads_without_partition(case: dict) -> None:
    _read(RecursoContrato, case)  # N39.2
    import concilium.domain.models.canonical as canonical_models

    assert not hasattr(canonical_models, "CustoParticionadoItem")


@pytest.mark.parametrize("case", _cases("assignment"), ids=lambda c: c["case_id"])
def test_assignment_matches_production(case: dict) -> None:
    """N39.3: production fills each contract's shares and accumulates them over the contracts."""
    h = _helpers()
    por_contrato = []
    for contract in case["case"]["contracts"]:
        atribuicao: dict = {}
        mw_list = [(item, mw, {}) for item, mw in contract["machine_weeks"].items()]
        h._fill_atribuicao(atribuicao, mw_list, contract["custo_total"], contract["tipo_id"])
        por_contrato.append((contract["tipo_id"], atribuicao))
    total = h._accumulate_atribuicao_total(por_contrato)
    assert {item: [custo, tipo] for item, (custo, tipo, _frac) in total.items()} == case["expected"]


def test_removed_producers_are_gone() -> None:
    """N39.1/N39.5: the instance cost engine, the partition and the P17-B audit no longer exist."""
    h = _helpers()
    for name in ("particionar_contrato", "_aplicar_custo_instancial", "_enrich_particao_overhead"):
        assert not hasattr(h, name), name
    for module in (
        "concilium.domain.services.financial.equipe_custo_engine",
        "concilium.application.scheduling.instance_accounting_audit",
    ):
        assert importlib.util.find_spec(module) is None, module
