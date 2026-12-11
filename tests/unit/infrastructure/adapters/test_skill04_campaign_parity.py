"""Parity: CAMPANHA.FROTA and the canonical against the N47 goldens (P23, #234)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from openpyxl import Workbook

import concilium.application.skills as _skills_pkg
from concilium.domain.models.canonical import CanonicalModel, InstanciaRecurso
from concilium.infrastructure.adapters.excel.sheets.graficos import render_campanha_frota
from tests.reference_formalism.skill04_campaign_reference import (
    DROPPED_CANONICAL_KEY,
    REMOVED_CODE,
    REMOVED_NAMES,
)
from tests.unit.application.scheduling.test_team_cost_fields_parity import _canonical_base

VECTOR = Path(__file__).resolve().parents[4] / "tests/reference_formalism/vectors/economic_skill04_campaign_v1.json"


def _cases(kind: str) -> list[dict]:
    # Error cases are oracle-only input checks.
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


def _sheet_rows(ws) -> list[list]:
    return [[c.value for c in row] for row in ws.iter_rows()]


@pytest.mark.parametrize("case", _cases("sheet"), ids=lambda c: c["case_id"])
def test_campanha_frota_lists_the_pool_instances(case: dict) -> None:
    instancias = [InstanciaRecurso(**i) for i in case["case"]["instances"]]
    canonical = SimpleNamespace(
        instancias_recurso=instancias,
        # A leftover legacy analysis must be ignored (N47.3).
        analise_campanhas=SimpleNamespace(n_campanhas=9, campanhas=[], alertas_custo_duplicado=[REMOVED_CODE]),
    )
    wb = Workbook()
    render_campanha_frota(wb, canonical)
    rows = _sheet_rows(wb["CAMPANHA.FROTA"])
    expected = case["expected"]
    headers = [r for r in rows if r and r[0] == "Instancia"]
    if not expected["available"]:
        assert headers == []
        assert any("Sem instâncias de recurso" in str(r[0]) for r in rows if r and r[0])
        return
    (header,) = headers
    start = rows.index(header) + 1
    assert [v for v in header if v not in (None, "")] == expected["header"]
    assert rows[start:] == expected["rows"]
    cells = [v for r in rows for v in r]
    assert not any(isinstance(v, str) and (REMOVED_CODE in v or "R$" in v) for v in cells)


@pytest.mark.parametrize("case", _cases("read"), ids=lambda c: c["case_id"])
def test_old_canonical_reads_without_campaigns(case: dict) -> None:
    canonical = CanonicalModel.model_validate({**_canonical_base(), **case["case"]["persisted"]})
    dumped = canonical.model_dump()
    assert DROPPED_CANONICAL_KEY not in dumped and DROPPED_CANONICAL_KEY not in CanonicalModel.model_fields
    assert {k: dumped[k] for k in case["expected"]} == case["expected"]


def test_skill04_builds_only_intervals_and_the_builder_is_gone() -> None:
    """N47.1: Skill 04 emits no VAL-CAMP-01 and the ADR-059 campaign code no longer exists."""
    _ = _skills_pkg.run_cronograma  # lazy load puts the skill modules in sys.modules
    helpers = sys.modules["_concilium_skillpkg_04_cronograma._skill_helpers._assembly"]
    assert not hasattr(helpers, "_build_intervalos_and_campanhas")
    assert helpers._build_intervalos([]) == []
    for module in (
        "concilium.domain.services.campaign.campanha_equipamento_builder",
        "concilium.domain.models.campaign.campanha_equipamento",
    ):
        assert importlib.util.find_spec(module) is None, module
    import concilium.domain.models.canonical as canonical_models

    assert not any(hasattr(canonical_models, name) for name in REMOVED_NAMES)
