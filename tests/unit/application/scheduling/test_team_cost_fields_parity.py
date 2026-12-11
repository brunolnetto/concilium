"""Parity: the canonical models drop the N34.1 float team-cost fields on read (#234).

Each golden of economic_team_cost_fields_v1.json is read through the real model; the
dropped keys must be absent from the dump and every kept key must round-trip unchanged.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from concilium.domain.models.canonical import (
    CanonicalModel,
    Coordenadas,
    EquipamentoEquipeDireta,
    EquipeDireta,
    FuncaoEquipeDireta,
    Meta,
    Projeto,
    RegimeTrabalho,
)
from tests.reference_formalism.pool_contract_money_reference import DROPPED_KEYS
from tests.reference_formalism.team_money_reference import DROPPED as N49_DROPPED

VECTOR = (
    Path(__file__).resolve().parents[4]
    / "tests" / "reference_formalism" / "vectors" / "economic_team_cost_fields_v1.json"
)
# P23 N39.2 (#234): the causal partition model no longer exists; its N34.1 row is superseded.
SUPERSEDED = {"CustoParticionadoItem": "N39.2"}
# P23 N46.1 (#234): fields the N34 rows still expected and that left later.
# P23 N49.1 (#234): the team money the N34 rows still kept left with the teams' float money.
LATER_DROPPED = {
    "EquipeDireta": set(DROPPED_KEYS["team"]) | N49_DROPPED["EquipeDireta"],
    "FuncaoEquipeDireta": set(N49_DROPPED["FuncaoEquipeDireta"]),
    "EquipamentoEquipeDireta": set(N49_DROPPED["EquipamentoEquipeDireta"]),
}
MODELS = {
    "EquipeDireta": EquipeDireta,
    "FuncaoEquipeDireta": FuncaoEquipeDireta,
    "EquipamentoEquipeDireta": EquipamentoEquipeDireta,
    "CanonicalModel": CanonicalModel,
}


def _canonical_base() -> dict:
    """Required canonical sections, so a persisted canonical fragment can be validated."""
    return CanonicalModel(
        meta=Meta(gerado_em=datetime(2026, 1, 1, tzinfo=UTC), contexto_id="n34"),
        projeto=Projeto(
            id="p1", nome="proj", tipo_obra="terraplenagem", localizacao="x",
            coordenadas=Coordenadas(lat=-3.0, lng=-38.0),
            regime_trabalho=RegimeTrabalho(dias_semana=5, horas_dia=8),
            data_inicio=date(2026, 6, 1), data_termino=date(2026, 7, 31),
            snapshot_catalogo_id="s", snapshot_perfil_id="s",
        ),
    ).model_dump(mode="json", include={"meta", "projeto"})


def _goldens() -> list[dict]:
    return [c for c in json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"] if "expected" in c]


@pytest.mark.parametrize("case", _goldens(), ids=lambda c: c["case_id"])
def test_model_drops_removed_fields_and_keeps_the_rest(case: dict) -> None:
    spec = case["case"]
    if spec["model"] in SUPERSEDED:
        import concilium.domain.models.canonical as canonical_models

        assert not hasattr(canonical_models, spec["model"])
        return
    model = MODELS[spec["model"]]
    persisted = dict(spec["persisted"])
    if model is CanonicalModel:
        persisted = {**_canonical_base(), **persisted}
    dumped = model.model_validate(persisted).model_dump()
    dropped = set(spec["persisted"]) - set(case["expected"])
    assert not dropped & set(dumped)
    assert not dropped & set(model.model_fields)
    for key, value in case["expected"].items():
        if key in LATER_DROPPED.get(spec["model"], set()):
            assert key not in dumped and key not in model.model_fields
            continue
        assert dumped[key] == value
