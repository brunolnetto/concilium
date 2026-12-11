"""Parity: resource types and pools against the N52 goldens (P23, #234)."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

import concilium.application.skills as _skills_pkg
from concilium.domain.models.canonical import RecursoPool, TipoRecurso
from concilium.presentation.mcp._context import _di_build_equip_resources, _di_build_func_resources

_ = _skills_pkg.run_catalogo_de_recursos  # lazy load puts the skill modules in sys.modules
_S03 = next(m for k, m in sys.modules.items() if k.startswith("_concilium_skillpkg_03") and k.endswith(".skill"))
VECTOR = Path(__file__).resolve().parents[4] / "tests/reference_formalism/vectors/economic_resource_type_money_v1.json"
MODELS = {"TipoRecurso": TipoRecurso, "RecursoPool": RecursoPool}


def _cases(kind: str) -> list[dict]:
    # Error cases are oracle-only input checks.
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


@pytest.mark.parametrize("case", _cases("read_record"), ids=lambda c: c["case_id"])
def test_old_record_reads_without_money(case: dict) -> None:
    model = MODELS[case["case"]["model"]]
    dumped = model.model_validate(case["case"]["persisted"]).model_dump(mode="json")
    assert {k: v for k, v in dumped.items() if k in case["expected"]} == case["expected"]
    assert not set(dumped) - set(case["expected"]) - set(model.model_fields), "unexpected field"
    assert set(case["case"]["persisted"]) - set(case["expected"]) <= set(case["case"]["persisted"]) - set(dumped)


@pytest.mark.parametrize("case", _cases("declared_type"), ids=lambda c: c["case_id"])
def test_skill03_declared_type(case: dict) -> None:
    priced = {"codigo": case["expected"]["id"], "descricao": "X", "preco_unitario": 999.0, "unidade": "h"}
    catalogo = {"insumos": [priced]}
    canonical = SimpleNamespace(
        tipos_recurso=[], recurso_pool=[],
        projeto=SimpleNamespace(id="p1", data_base_orcamento=date(2026, 1, 1)),
        model_copy=lambda update: SimpleNamespace(**update),
    )
    result = _S03.run_catalogo_de_recursos(canonical, {"tipos_recurso": [case["case"]["spec"]]}, catalogo)
    (tipo,) = result.canonical.tipos_recurso
    assert tipo.model_dump(mode="json") == case["expected"]


@pytest.mark.parametrize("case", _cases("mcp_types"), ids=lambda c: c["case_id"])
def test_mcp_derived_types(case: dict) -> None:
    spec = case["case"]
    tipos_e, pool_e = _di_build_equip_resources(spec["equip_max"], spec["insumos"])
    tipos_f, pool_f = _di_build_func_resources(spec["func_max"], spec["insumos"])
    assert {"tipos_recurso": tipos_e + tipos_f, "pool_inicial": pool_e + pool_f} == case["expected"]


def test_money_fields_and_resolver_are_gone() -> None:
    assert "custo_unitario_dia" not in TipoRecurso.model_fields
    assert "custo_aquisicao_total" not in RecursoPool.model_fields
    assert not hasattr(_S03, "_resolve_custo_unit_from_repo")


def test_legacy_pool_quarantine_still_reads_the_raw_value() -> None:
    base = {"id": "p", "tipo_id": "EQUIP-X", "projeto_id": "x", "quantidade_total": 1000, "quantidade_disponivel": 1000}
    assert RecursoPool.model_validate(base).proveniencia == "LEGACY_UNVERIFIED"
    assert RecursoPool.model_validate({**base, "custo_aquisicao_total": 0}).proveniencia == "LEGACY_UNVERIFIED"
    assert RecursoPool.model_validate({**base, "custo_aquisicao_total": 5.0}).proveniencia == "CONFIGURADO"
