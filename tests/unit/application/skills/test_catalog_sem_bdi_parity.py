"""N13 (#223 slice C): production matches the independent oracle and its golden vector."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from concilium.domain.models.canonical import CanonicalModel, Planejamento, SubtotalCatalogo
from tests.reference_formalism.catalog_sem_bdi_reference import (
    CATEGORIES,
    DROPPED_CANONICAL_KEYS,
    DROPPED_PLANEJAMENTO_KEYS,
    apply_override,
    catalog_item,
)
from tests.reference_formalism.indirect_stage_reference import DROPPED_CANONICAL_KEYS as N43_DROPPED_CANONICAL_KEYS

ROOT = Path(__file__).resolve().parents[4]
VECTORS = json.loads(
    (ROOT / "tests/reference_formalism/vectors/economic_catalog_sem_bdi_v1.json").read_text(encoding="utf-8")
)["vectors"]
HELPERS = importlib.import_module(
    "concilium.application.skills.manifests.06-resultado-financeiro._precificacao._skill_helpers"
)


def _cases(kind: str) -> list[dict]:
    return [c for c in VECTORS if c["case"]["kind"] == kind and "expected" in c]


def _approx(tree: dict) -> dict:
    return {k: (_approx(v) if isinstance(v, dict) else pytest.approx(float(v), abs=1e-9)) for k, v in tree.items()}


def _item(q: str) -> SimpleNamespace:
    return SimpleNamespace(item_id="eap-01", cpu_id="CPU-1", quantitativo=float(q))


@pytest.mark.parametrize("case", _cases("catalog_item"), ids=lambda c: c["case_id"])
def test_planejamento_entry_matches_oracle(case: dict) -> None:
    c = case["case"]
    preco_cat = {cat: float(c["preco_unitario"].get(cat, "0")) for cat in CATEGORIES}
    entry = HELPERS._build_planejamento_entry(_item(c["quantitativo"]), preco_cat)
    dumped = entry.model_dump()
    got = {"preco_unitario": dumped["preco_unitario"], "subtotal": dumped["subtotal"]}
    assert got == _approx(case["expected"])
    assert case["expected"] == catalog_item(c["preco_unitario"], c["quantitativo"])
    assert not DROPPED_PLANEJAMENTO_KEYS & set(dumped)
    assert set(dumped["subtotal"]) == {"sem_bdi"}


@pytest.mark.parametrize("case", _cases("read_planejamento"), ids=lambda c: c["case_id"])
def test_persisted_planejamento_read_without_with_bdi_keys(case: dict) -> None:
    dumped = Planejamento.model_validate(case["case"]["persisted"]).model_dump()
    expected = case["expected"]
    assert not DROPPED_PLANEJAMENTO_KEYS & set(dumped)
    assert set(dumped["subtotal"]) == set(expected["subtotal"]) == {"sem_bdi"}
    assert dumped["subtotal"]["sem_bdi"] == expected["subtotal"]["sem_bdi"]
    assert dumped["preco_unitario"] == expected["preco_unitario"]


def test_model_has_no_with_bdi_field() -> None:
    assert not DROPPED_PLANEJAMENTO_KEYS & set(Planejamento.model_fields)
    assert set(SubtotalCatalogo.model_fields) == {"sem_bdi"}
    assert not DROPPED_CANONICAL_KEYS & set(CanonicalModel.model_fields)


@pytest.mark.parametrize("case", _cases("read_canonical_keys"), ids=lambda c: c["case_id"])
def test_persisted_canonical_read_without_indiretos_com_bdi(case: dict) -> None:
    raw = json.loads((ROOT / "tests/samples/01-terraplenagem-feliz.json").read_text(encoding="utf-8"))
    raw["indiretos_com_bdi"] = [{"categoria": "ADM", "custo_sem_bdi": 1.0, "bdi_aplicado": 0.2, "custo_com_bdi": 1.2}]
    dumped = CanonicalModel.model_validate(raw).model_dump()
    kept = [k for k in case["case"]["keys"] if k in dumped]
    # N43.1 extends N13.1: indiretos/indiretos_semanal are ignored on read too.
    assert kept == [k for k in case["expected"] if k not in N43_DROPPED_CANONICAL_KEYS]


@pytest.mark.parametrize("case", _cases("apply_override"), ids=lambda c: c["case_id"])
def test_override_matches_oracle(case: dict) -> None:
    c = case["case"]
    item = _item("1")
    validacoes: list = []
    HELPERS._recusar_override_com_bdi(item.item_id, c["override"], validacoes)
    early = HELPERS._try_early_override(item, {item.item_id: c["override"]}, validacoes)
    if early is not None:
        pu = {cat: getattr(early.preco_unitario, cat) for cat in CATEGORIES}
    else:
        pu = {cat: float(c["catalog_pu"].get(cat, "0")) for cat in CATEGORIES}
    got = {"preco_unitario": pu, "validacoes": [{"codigo": v.codigo, "status": v.status} for v in validacoes]}
    expected = case["expected"]
    assert expected == apply_override(c["catalog_pu"], c["override"])
    assert got["validacoes"] == expected["validacoes"]
    assert got["preco_unitario"] == _approx(expected["preco_unitario"])
