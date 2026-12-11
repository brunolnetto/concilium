"""Parity: Skill05 keeps a unit idle by the declared P16 tariff (P23 N35, #234).

Each golden of economic_p16_idle_rule_v1.json is checked against the production rule, the
perpetuation chains and the per-instance lifecycle. The legacy float rates passed alongside
deliberately disagree with the tariff, so only the tariff can produce the expected decision.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

from concilium.application.scheduling.p16_idle_rule import regra_ociosidade

ROOT = Path(__file__).resolve().parents[4]
VECTOR = ROOT / "tests" / "reference_formalism" / "vectors" / "economic_p16_idle_rule_v1.json"
HELPERS = ROOT / "src/concilium/application/skills/manifests/05-equipes-e-alocacao/_skill_helpers/__init__.py"


def _helpers() -> ModuleType:
    name = "_n35_parity_skill05_helpers"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HELPERS, submodule_search_locations=[str(HELPERS.parent)])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _vectors() -> list[dict]:
    return json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]


def _goldens() -> list[dict]:
    return [c for c in _vectors() if "expected" in c]


def _week(j: int) -> str:
    return f"2026-W{j:02d}"


@pytest.mark.parametrize("case", _goldens(), ids=lambda c: c["case_id"])
def test_rule_matches_the_oracle(case: dict) -> None:
    spec = case["case"]
    assert regra_ociosidade(spec["tariff"])(spec["gap"]) is case["expected"]["keep"]


@pytest.mark.parametrize("case", [c for c in _vectors() if "expected_error" in c], ids=lambda c: c["case_id"])
def test_rule_rejects_what_the_oracle_rejects(case: dict) -> None:
    spec = case["case"]
    with pytest.raises(ValueError):
        regra_ociosidade(spec["tariff"])(spec["gap"])


@pytest.mark.parametrize("case", _goldens(), ids=lambda c: c["case_id"])
def test_perpetuation_chain_follows_the_tariff(case: dict) -> None:
    spec = case["case"]
    gap = spec["gap"]
    first, second = 1, 1 + gap + 1
    items = [
        {
            "item_id": item, "required": 1, "start_idx": j, "end_idx": j + 1,
            "semana_inicio": _week(j), "semana_fim": _week(j),
            "active_weeks": [_week(j)], "machine_weeks": 1,
        }
        for item, j in (("A", first), ("B", second))
    ]
    keep = case["expected"]["keep"]
    chains = _helpers()._build_perpetuation_chains(
        tipo_id="T",
        items=items,
        # Legacy float inputs chosen to decide the opposite of the tariff.
        custo_mob_unit=0.0 if keep else 1e12,
        custo_demob_unit=0.0,
        custo_standby_unit=1e12 if keep else 0.0,
        delta_max=0 if keep else 99,
        gap_max=0 if keep else 99,
        week_demand={_week(first): 1, _week(second): 1},
        regra_p16=regra_ociosidade(spec["tariff"]),
    )
    assert len(chains) == (1 if keep else 2)


@pytest.mark.parametrize("case", _goldens(), ids=lambda c: c["case_id"])
def test_instance_lifecycle_follows_the_tariff(case: dict) -> None:
    spec = case["case"]
    gap = spec["gap"]
    first, second = 1, 1 + gap + 1
    keep = case["expected"]["keep"]
    helpers = _helpers()
    idle_w, semanas_off, _desmob, idle_segs = helpers._compute_instancia_idle_gaps(
        [_week(first), _week(second)],
        helpers._week_idx(_week(first)),
        helpers._week_idx(_week(second)),
        # Legacy float inputs chosen to decide the opposite of the tariff.
        1e12 if keep else 0.0,
        1e12 if keep else 0.0,
        0.0 if keep else 1e12,
        0.0,
        regra_p16=regra_ociosidade(spec["tariff"]),
    )
    assert idle_w == (gap if keep else 0)
    assert semanas_off == (0 if keep else gap)
    assert len(idle_segs) == (1 if keep else 0)
