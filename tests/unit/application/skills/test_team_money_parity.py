"""Parity: Skill 05 direct teams against the N49 goldens (P23, #234)."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

import concilium.application.skills as _skills_pkg
from concilium.domain.models.canonical import (
    EquipamentoEquipeDireta,
    EquipeDireta,
    FuncaoEquipeDireta,
    TipoRecurso,
)
from concilium.infrastructure.repositories.insumo import RepositorioInsumo
from tests.reference_formalism.team_money_reference import LEADTIME_CODE

_ = _skills_pkg.run_equipes_e_alocacao  # lazy load puts the skill modules in sys.modules
_H = sys.modules["_concilium_skillpkg_05_equipes_e_alocacao._skill_helpers"]
VECTOR = Path(__file__).resolve().parents[4] / "tests/reference_formalism/vectors/economic_team_money_v1.json"
MODELS = {
    "EquipeDireta": EquipeDireta,
    "FuncaoEquipeDireta": FuncaoEquipeDireta,
    "EquipamentoEquipeDireta": EquipamentoEquipeDireta,
}


def _cases(kind: str) -> list[dict]:
    # Error cases are oracle-only input checks.
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


@pytest.mark.parametrize("case", _cases("read_record"), ids=lambda c: c["case_id"])
def test_old_record_reads_without_money(case: dict) -> None:
    model = MODELS[case["case"]["model"]]
    dumped = model.model_validate(case["case"]["persisted"]).model_dump()
    dropped = set(case["case"]["persisted"]) - set(case["expected"])
    assert not dropped & set(dumped) and not dropped & set(model.model_fields)
    assert {k: dumped[k] for k in case["expected"]} == case["expected"]


def _run_item(spec: dict) -> tuple[EquipeDireta, list]:
    insumos = [{"codigo": f["id"], "descricao": f["descricao"], "preco_unitario": 9999.0}
               for f in spec["functions"] if f["in_catalog"]]
    insumos += [
        {"codigo": e["id"], "descricao": e["descricao"], "preco_unitario": 9999.0,
         "atributos_especificos": {"consumo_litros_hora": e["consumo_litros_hora"]} if e["consumo_litros_hora"] else {}}
        for e in spec["equipment"] if e["in_catalog"]
    ]
    ctx = _H._RepoCtx(RepositorioInsumo({"insumos": insumos}), None, None, None)
    comp = {
        "funcoes": [{"funcao_id": f["id"], "num_pessoas": f["coef"], "salario_base": 5000.0}
                    for f in spec["functions"]],
        "equipamentos": [{"equip_id": e["id"], "num_unidades": e["coef"], "custo_mobilizacao": 900.0}
                         for e in spec["equipment"]],
    }
    weeks = {f"2026-W{i + 1:02d}": SimpleNamespace(num_equipes=n) for i, n in enumerate(spec["weekly_fronts"])}
    item = SimpleNamespace(item_id="eap-1", cpu_id="CPU-1", leadtime_mob_semanas=spec["leadtime_mob_semanas"],
                           lag_demob_semanas=None)
    validacoes: list = []
    team = _H._dimensionar_item_equipe(
        item, {"codigo": "CPU-1", "descricao": "CPU"}, None, SimpleNamespace(distribuicao_semanal=weeks), comp,
        {"funcoes": {f["id"]: {"salario_base": 1.0} for f in spec["functions"]}}, ctx, 8.0, 5.0, validacoes,
    )
    return team, validacoes


@pytest.mark.parametrize("case", _cases("team"), ids=lambda c: c["case_id"])
def test_skill05_team_is_physical(case: dict) -> None:
    team, validacoes = _run_item(case["case"])
    expected = case["expected"]
    dumped = team.model_dump()
    for key in ("num_equipes_base", "permanencia_meses", "permanencia_efetiva_meses", "funcoes", "equipamentos"):
        assert dumped[key] == expected[key], key
    codes = [v.codigo for v in validacoes]
    missing = sorted(f"{v.codigo}:{v.mensagem.split(chr(39))[1]}" for v in validacoes
                     if v.codigo in ("VAL-EQUIP-FUNCAO", "VAL-EQUIP-EQUIP"))
    assert missing == expected["missing"]
    assert (LEADTIME_CODE in codes) is expected["leadtime_warning"]
    if expected["leadtime_warning"]:
        (msg,) = [v.mensagem for v in validacoes if v.codigo == LEADTIME_CODE]
        assert "0 semanas de pré-ativação" in msg and "R$" not in msg
    text = json.dumps(dumped)
    assert "9999" not in text and "5000" not in text and "900" not in text


@pytest.mark.parametrize("case", _cases("derived_type_cost"), ids=lambda c: c["case_id"])
def test_derived_resource_types_carry_no_cost(case: dict) -> None:
    team = EquipeDireta(
        item_id="eap-1",
        funcoes=[FuncaoEquipeDireta(funcao_id="MO-1", descricao="MO", num_pessoas=2)],
        equipamentos=[EquipamentoEquipeDireta(equip_id="EQ-1", descricao="EQ", num_unidades=1)],
    )
    canonical = SimpleNamespace(
        tipos_recurso=[], atividades=[SimpleNamespace(eap_item_id="eap-1", atividade_id="a1")],
        projeto=SimpleNamespace(data_inicio=date(2026, 1, 5)),
    )
    _, tipos = _H._build_requisitos_e_tipos([team], canonical, {}, [])
    assert set(tipos) == {"FUNC-MO-1", "EQUIP-EQ-1"}
    # N49.5 expected a null daily cost; N52 removed the field, so it is absent (still "no cost").
    for tipo in tipos.values():
        assert {"custo_unitario_dia": tipo.model_dump().get("custo_unitario_dia")} == case["expected"]
    assert "custo_unitario_dia" not in TipoRecurso.model_fields


def test_planning_reconciliation_is_gone() -> None:
    """N49.3: no ADR-107 reconciliation module or entry point."""
    assert "_concilium_skillpkg_05_equipes_e_alocacao._skill_helpers.planejamento" not in sys.modules
    assert not hasattr(_H, "_aplicar_reconciliacao_planejamento")
