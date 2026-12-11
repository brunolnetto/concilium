"""Parity: the real-roster cube projection against the N48 goldens (P23, #234)."""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from concilium.application.services.analytics.cubo_roster_real_projection import (
    cubo_roster_real_projection_contract,
    resolve_cubo_roster_real_projection,
)
from concilium.domain.models.canonical import AtivoEquipamentoReal, MembroEquipeReal
from tests.reference_formalism.roster_cube_reference import FACES, REASON_CODE, REMOVED_MODULES

VECTOR = Path(__file__).resolve().parents[4] / "tests/reference_formalism/vectors/economic_roster_cube_v1.json"


def _cases() -> list[dict]:
    # Error cases are oracle-only input checks.
    return [c for c in json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"] if "expected" in c]


def _roster() -> tuple[list, list]:
    """A roster with declared money: none of it may reach the projection (N48.1)."""
    mo = [MembroEquipeReal(individuo_id="mo-001", funcao_id="MO-ARMADOR", salario_base_mensal=3000.0,
                           data_admissao=date(2026, 1, 1))]
    eq = [AtivoEquipamentoReal(ativo_id="eq-001", equip_id="EQ-ESCAVADEIRA", custo_locacao_mensal_real=12000.0,
                               data_contrato_inicio=date(2026, 1, 1))]
    return mo, eq


@pytest.mark.parametrize("case", _cases(), ids=lambda c: c["case_id"])
def test_projection_matches_oracle(case: dict) -> None:
    canonical = SimpleNamespace(projeto=SimpleNamespace(data_inicio=date(2026, 1, 1), data_termino=date(2026, 3, 31)))
    mo, eq = _roster()
    proj = resolve_cubo_roster_real_projection(canonical, mo, eq, {"insumos": []}, **case["case"])
    got = {k: proj[k] for k in ("face", "granularidade", "status", "rows", "columns", "totais", "filtros_aplicados")}
    got["reason_codes"] = [m["code"] for m in proj["motivos"]]
    assert got == case["expected"]
    assert proj["operator_meta"]["status"] == "NOT_EVALUATED"
    assert "3000" not in json.dumps(proj) and "12000" not in json.dumps(proj)


def test_contract_and_removed_code() -> None:
    contract = cubo_roster_real_projection_contract()
    assert set(contract["faces"]) == set(FACES)
    assert contract["status"] == "NOT_EVALUATED"
    assert [m["code"] for m in contract["motivos"]] == [REASON_CODE]
    for module in REMOVED_MODULES:
        assert importlib.util.find_spec(module) is None, module
