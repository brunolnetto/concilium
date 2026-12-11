"""Parity: Skill 05 instance money and causal partition against the N39 goldens (P23, #234)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from concilium.domain.models.canonical import InstanciaRecurso, RecursoContrato
from tests.reference_formalism.pool_contract_money_reference import DROPPED_CONTRACT_KEYS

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


def _read(model, case: dict, later_dropped: tuple[str, ...] = ()) -> None:
    persisted = case["case"]["persisted"]
    dumped = model.model_validate(persisted).model_dump()
    dropped = set(persisted) - set(case["expected"])
    assert not dropped & set(dumped) and not dropped & set(model.model_fields)
    for key, value in case["expected"].items():
        if key in later_dropped:
            assert key not in dumped
            continue
        assert dumped[key] == value


@pytest.mark.parametrize("case", _cases("read_instance"), ids=lambda c: c["case_id"])
def test_instance_reads_without_money(case: dict) -> None:
    _read(InstanciaRecurso, case)  # N39.1


@pytest.mark.parametrize("case", _cases("read_contract"), ids=lambda c: c["case_id"])
def test_contract_reads_without_partition(case: dict) -> None:
    _read(RecursoContrato, case, DROPPED_CONTRACT_KEYS)  # N39.2; the float money left later (N46.1)
    import concilium.domain.models.canonical as canonical_models

    assert not hasattr(canonical_models, "CustoParticionadoItem")


# N39.3 (assignment by machine-weeks) was superseded by N46.3: the pool no longer rewrites
# team money, and the producers are gone (see test_pool_contract_money_parity). The
# assignment cases stay oracle-only in the N39 vector.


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
