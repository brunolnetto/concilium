"""Parity: Skill 05 chains and instance lifecycle without a P16 tariff against N40 (P23, #234)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[4]
VECTOR = ROOT / "tests/reference_formalism/vectors/economic_p16_no_tariff_v1.json"
HELPERS = ROOT / "src/concilium/application/skills/manifests/05-equipes-e-alocacao/_skill_helpers/__init__.py"


def _helpers():
    name = "_n40_skill05_helpers"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, HELPERS, submodule_search_locations=[str(HELPERS.parent)])
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


def _cases(kind: str) -> list[dict]:
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


def _week(j: int) -> str:
    return f"S{j:03d}"


@pytest.mark.parametrize("case", _cases("chains"), ids=lambda c: c["case_id"])
def test_chains_without_tariff(case: dict) -> None:
    items = [
        {
            "item_id": it["id"], "required": 1, "start_idx": it["start"], "end_idx": it["end"],
            "active_weeks": [_week(w) for w in range(it["start"], it["end"])],
            "machine_weeks": it["end"] - it["start"],
            "semana_inicio": _week(it["start"]), "semana_fim": _week(it["end"] - 1),
        }
        for it in case["case"]["items"]
    ]
    validacoes: list = []
    # Legacy float costs that the removed rules would have used to keep every gap idle.
    chains = _helpers()._build_perpetuation_chains(
        tipo_id="ESC", items=items, custo_mob_unit=1e9, custo_demob_unit=1e9, custo_standby_unit=0.0,
        delta_max=99, gap_max=9999, validacoes=validacoes,
    )
    assert [c.item_ids for c in chains] == case["expected"]["chains"]
    warnings = [v for v in validacoes if v.codigo == "VAL-POOL-SEM-TARIFA-P16"]
    assert len(warnings) == (1 if case["expected"]["warning"] else 0)
    assert not [v for v in validacoes if v.codigo == "VAL-POOL-MOB-ZERO"]


@pytest.mark.parametrize("case", _cases("lifecycle"), ids=lambda c: c["case_id"])
def test_instance_lifecycle_without_tariff(case: dict) -> None:
    h = _helpers()
    spec = case["case"]
    mobilizacao: dict = {}
    sm_mob, sm_demob, semanas_off, desmob, idle_segs = h._compute_instancia_lifecycle(
        1,
        {1: {_week(w): "A" for w in spec["active"]}},
        SimpleNamespace(semana_fim=_week(spec["contract_end"])),
        h._week_idx(_week(spec["contract_start"])),
        h._week_idx(_week(spec["contract_end"])),
        mobilizacao,
        regra_p16=None,
    )
    expected = case["expected"]
    assert (h._week_idx(sm_mob) if sm_mob else None) == expected["mob"]
    assert (h._week_idx(sm_demob) if sm_demob else None) == expected["demob"]
    assert semanas_off == expected["off"]
    assert desmob is expected["early_demob"]
    assert len(idle_segs) == expected["idle_segments"]
    assert mobilizacao == ({1: sm_mob} if expected["mob"] is not None else {})
