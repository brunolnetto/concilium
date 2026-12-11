"""Parity: result-workbook sheets against the N38 goldens (P23, #234).

The canonical carries distinctive legacy money values on every team, function and equipment
money field; none of them may reach a cell, and each header must be the N38.1 header.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from openpyxl import Workbook

from concilium.infrastructure.adapters.excel import (
    render_diretos,
    render_equipe,
    render_memorial_catalogo,
    render_memorial_equipamentos,
    render_memorial_mao_obra,
)
from tests.support.cubo_canonical import _make_canonical

VECTOR = Path(__file__).resolve().parents[4] / "tests/reference_formalism/vectors/economic_legacy_money_sheets_v1.json"
LEGACY = {
    "team": {"custo_mao_obra_mensal": 111111.11, "custo_equipamentos_mensal": 222222.22,
             "custo_combustivel_total_mensal": 333333.33, "custo_material_mensal": 444444.44,
             "custo_fixo_mensal": 555555.55, "custo_total": 666666.66},
    "funcao": {"custo_mensal_unitario": 777777.77},
    "equip": {"custo_mensal": 888888.88, "custo_combustivel_mensal": 999999.99, "custo_locacao_mensal": 123456.78,
              "custo_manutencao_mensal": 234567.89},
}
LEGACY_VALUES = [v for group in LEGACY.values() for v in group.values()]


def _vector() -> dict[str, dict]:
    return {c["case_id"]: c for c in json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]}


def _canonical():
    canonical = _make_canonical(n_atividades=2, with_schedule=True)
    equipes = []
    for eq in canonical.equipes_diretas:
        funcoes = [f.model_copy(update=LEGACY["funcao"]) for f in eq.funcoes]
        equips = [e.model_copy(update={**LEGACY["equip"], "consumo_litros_hora": 22.5}) for e in eq.equipamentos]
        equipes.append(eq.model_copy(update={**LEGACY["team"], "funcoes": funcoes, "equipamentos": equips}))
    camp = SimpleNamespace(instancia_id="EQ-01", tipo_id="EQ", semana_entrada="2026-W19", semana_saida="2026-W23",
                           semanas_ativas=3, semanas_standby=1, atividades=["eap-01"], custo_mob=LEGACY_VALUES[0],
                           custo_demob=LEGACY_VALUES[1], custo_standby_total=LEGACY_VALUES[2],
                           custo_campanha=LEGACY_VALUES[3], economia_vs_dismissal=LEGACY_VALUES[4])
    analise = SimpleNamespace(n_campanhas=1, campanhas=[camp], economia_total=LEGACY_VALUES[5],
                              custo_standby_total=LEGACY_VALUES[6], economia_liquida=LEGACY_VALUES[7],
                              alertas_custo_duplicado=["VAL-CAMP-01 legado"])
    canonical = canonical.model_copy(update={"equipes_diretas": equipes})
    object.__setattr__(canonical, "analise_campanhas", analise)
    return canonical


def _render(fn, title: str):
    wb = Workbook()
    result = fn(wb, _canonical())
    return wb, wb[title], result


def _rows(ws) -> list[list]:
    return [[c.value for c in row] for row in ws.iter_rows()]


def _header(ws, first: str, nth: int = 0) -> list:
    found = [r for r in _rows(ws) if r and r[0] == first]
    return [v for v in found[nth] if v not in (None, "")]


SHEETS = [
    (render_equipe, "EQUIPE.DIRETO", "Item ID", 0, "columns_equipe_direto"),
    (render_diretos, "DIRETOS.DET", "Tipo", 0, "columns_diretos_det"),
    (render_memorial_mao_obra, "MEMORIAL.MAO_OBRA", "Funcao ID", 0, "columns_memorial_mao_obra"),
    (render_memorial_equipamentos, "MEMORIAL.EQUIPAMENTOS", "Equip ID", 0, "columns_memorial_equipamentos"),
    (render_memorial_catalogo, "MEMORIAL.CATALOGO", "Item ID", 1, "columns_memorial_catalogo_s2"),
    (render_memorial_catalogo, "MEMORIAL.CATALOGO", "Item ID", 2, "columns_memorial_catalogo_s3"),
    # columns_campanha_frota: superseded by N47 (the sheet lists the pool instances); see
    # test_skill04_campaign_parity.
]


@pytest.mark.parametrize(("fn", "title", "first", "nth", "case_id"), SHEETS, ids=[s[4] for s in SHEETS])
def test_sheet_header_and_no_legacy_money(fn, title, first, nth, case_id) -> None:
    _wb, ws, _ = _render(fn, title)
    assert _header(ws, first, nth) == _vector()[case_id]["expected"]
    cells = [v for row in _rows(ws) for v in row]
    assert [v for v in LEGACY_VALUES if v in cells] == []  # N38.4
    assert not any(isinstance(v, str) and "VAL-CAMP-01" in v for v in cells)  # N38.3


def test_catalog_section_1_has_no_fixed_monthly_cost_column() -> None:
    _wb, ws, _ = _render(render_memorial_catalogo, "MEMORIAL.CATALOGO")
    assert "Custo Fixo/Mês" not in _header(ws, "Item ID", 0)


def test_diretos_fuel_row_and_no_total_direto() -> None:
    wb, ws, result = _render(render_diretos, "DIRETOS.DET")
    labels = [r[2] for r in _rows(ws) if r and r[0] == "COMBUSTÍVEL"]
    expected = _vector()["fuel_row_from_consumption"]["expected"]
    assert labels and all(label == expected["label"] for label in labels)
    assert result is None and "TOTAL_DIRETO" not in wb.defined_names
    assert not any(r and isinstance(r[0], str) and r[0].startswith(("Subtotal", "TOTAL")) for r in _rows(ws))


def test_equipe_direto_has_no_subtotals() -> None:
    _wb, ws, _ = _render(render_equipe, "EQUIPE.DIRETO")
    assert not any(r and isinstance(r[0], str) and r[0].startswith(("Subtotal", "TOTAL")) for r in _rows(ws))
