"""Parity: Skill 05 pool contract against the N46 goldens (P23, #234) — no float money."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

import pytest

import concilium.application.skills as _skills_pkg
from concilium.application.benchmarks.algorithm_comparison import AlgorithmComparisonEntry
from concilium.domain.models.canonical import (
    CadeiaPerpetuacao,
    EquipeDireta,
    RecursoContrato,
    ResumoUtilizacaoContrato,
)
from tests.reference_formalism.pool_contract_money_reference import DROPPED_KEYS
from tests.reference_formalism.team_money_reference import DROPPED as N49_DROPPED

_ = _skills_pkg.run_equipes_e_alocacao  # lazy load puts the skill modules in sys.modules
_HELPERS = sys.modules["_concilium_skillpkg_05_equipes_e_alocacao._skill_helpers"]
_POOL = "_concilium_skillpkg_05_equipes_e_alocacao._skill_helpers.pool"
VECTOR = Path(__file__).resolve().parents[4] / "tests/reference_formalism/vectors/economic_pool_contract_money_v1.json"
MODELS = {
    "contract": RecursoContrato,
    "chain": CadeiaPerpetuacao,
    "summary": ResumoUtilizacaoContrato,
    "team": EquipeDireta,
}


def _cases(kind: str) -> list[dict]:
    # Error cases are oracle-only input checks.
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


def _week(i: int) -> str:
    return f"2026-W{i:02d}"


@pytest.mark.parametrize("case", _cases("read"), ids=lambda c: c["case_id"])
def test_old_objects_read_without_the_money(case: dict) -> None:
    model = MODELS[case["case"]["model"]]
    dumped = model.model_validate(case["case"]["persisted"]).model_dump()
    dropped = DROPPED_KEYS[case["case"]["model"]]
    assert not set(dropped) & set(model.model_fields) and not set(dropped) & set(dumped)
    # P23 N49.1 (#234): the team money these rows still kept left later.
    later = N49_DROPPED.get(model.__name__, frozenset())
    expected = {k: v for k, v in case["expected"].items() if k not in later}
    assert not later & set(dumped)
    assert {k: dumped[k] for k in expected} == expected


@pytest.mark.parametrize("case", _cases("contract"), ids=lambda c: c["case_id"])
def test_contract_is_physical(case: dict) -> None:
    items = case["case"]["items"]
    rcpsp_spec = {
        "resource_pool": {"T": case["case"]["capacity"]},
        "activities": [{"item_id": it["id"], "required_resources": {"T": it["required"]}} for it in items],
        # Float rates that the removed code would have read: ignored (N46.2).
        "resource_costs": {"T": {"custo_mob_unit": 1e9, "custo_demob_unit": 1e9, "custo_idle_semanal_unit": 1.0}},
    }
    sched = {
        it["id"]: NS(
            activity_id=it["id"],
            distribuicao_semanal={_week(w): NS(num_equipes=1) for w in range(it["start"], it["end"])},
        )
        for it in items
    }
    equipes = [NS(item_id=it["id"]) for it in items]
    contratos, cadeias = _HELPERS._build_contratos_recurso(equipes, rcpsp_spec, sched, [])
    (contrato,) = contratos
    dumped = contrato.model_dump()
    expected = dict(case["expected"])
    expected["demanda_fisica_semanal"] = {_week(int(w)): d for w, d in expected["demanda_fisica_semanal"].items()}
    assert {k: dumped[k] for k in expected} == expected
    assert len(cadeias) == expected["n_cadeias"]
    assert not set(DROPPED_KEYS["contract"]) & set(dumped)
    assert all("custo_standby" not in c.model_dump() for c in cadeias)


@pytest.mark.parametrize("case", _cases("team"), ids=lambda c: c["case_id"])
def test_pool_leaves_team_money_untouched(case: dict) -> None:
    money = case["case"]["team_money"]
    eq = EquipeDireta(equipe_id="eq-A", item_id="A", cpu_id="CPU-1", **money)
    contrato = RecursoContrato(
        contrato_id="contrato-t", tipo_id="T", quantidade_contratada=1,
        semana_inicio=_week(1), semana_fim=_week(2), semanas_contrato=2, items_cobertos=["A"],
    )
    validacoes: list = []
    with patch(f"{_POOL}._build_contratos_recurso", return_value=([contrato], [])):
        _HELPERS._processar_pool_contratos([eq], {"activities": [], "resource_pool": {}}, False, {}, validacoes)
    # P23 N49.1 (#234): the team no longer carries that money at all (superseding N46.3's "untouched").
    assert not set(money) & set(EquipeDireta.model_fields)
    ok = [v for v in validacoes if v.codigo == "VAL-POOL-CONTRATO-OK"]
    assert ok and all("R$" not in v.mensagem for v in ok)  # N46.4


def test_standby_warning_has_no_money() -> None:
    """N46.4: VAL-SLOT-STANDBY-ALTO reports weeks and rates, not R$."""
    contrato = MagicMock(contrato_id="contrato-t", semanas_contrato=10)
    validacoes: list = []
    _HELPERS._build_resumo_e_validacoes("T", contrato, 1, {1: 1}, {1: 9}, validacoes)
    (aviso,) = [v for v in validacoes if v.codigo == "VAL-SLOT-STANDBY-ALTO"]
    assert "R$" not in aviso.mensagem


def test_removed_producers_are_gone() -> None:
    """N46.1-N46.4: the float rate, assignment and gap producers and the benchmark mob cost are gone."""
    for name in (
        "_compute_custo_unit_fracs",
        "_compute_fracs_locacao_manut",
        "_fill_atribuicao",
        "_accumulate_atribuicao_total",
        "_resolve_gap_max_e_idle_efetivo",
        "_gap_max_economico",
        "_custo_mob_demob_unit_composicao",
        "_atualizar_custo_via_atribuicao",
        "_eq_custo_total_agregado",
    ):
        assert not hasattr(_HELPERS, name), name
    assert "mob_cost" not in AlgorithmComparisonEntry.__dataclass_fields__
