"""Tests for infrastructure/adapters/excel/sheets/graficos.py."""

from __future__ import annotations

from types import SimpleNamespace

from openpyxl import Workbook

from concilium.infrastructure.adapters.excel.sheets import graficos as gmod

# ---------------------------------------------------------------------------
# Graficos sheet
# ---------------------------------------------------------------------------


def _canonical_for_graficos():
    dist = {
        "2026-W10": SimpleNamespace(num_equipes=2),
        "2026-W11": SimpleNamespace(num_equipes=1),
    }
    act = SimpleNamespace(activity_id="A1", distribuicao_semanal=dist)
    cronograma = SimpleNamespace(scheduled_activities=[act])
    equipe = SimpleNamespace(
        item_id="A1",
        equipamentos=[SimpleNamespace(num_unidades=2)],
        funcoes=[SimpleNamespace(num_pessoas=3)],
    )
    return SimpleNamespace(cronograma=cronograma, equipes_diretas=[equipe])













def test_graficos_edge_branches_and_campanha_paths(monkeypatch):
    wb_zero = Workbook()
    analise_zero = SimpleNamespace(
        n_campanhas=0,
        economia_total=0.0,
        custo_standby_total=0.0,
        economia_liquida=0.0,
        campanhas=[],
        alertas_custo_duplicado=[],
    )
    canonical_zero = SimpleNamespace(
        equipes_diretas=[SimpleNamespace(equipamentos=[SimpleNamespace(equip_id="EQ-1")])],
        analise_campanhas=analise_zero,
    )
    gmod.render_campanha_frota(wb_zero, canonical_zero)
    assert "CAMPANHA.FROTA" in wb_zero.sheetnames

    wb_full = Workbook()
    camp = SimpleNamespace(
        instancia_id="INST-1",
        tipo_id="EQ-1",
        semana_entrada="2026-W10",
        semana_saida="2026-W12",
        semanas_ativas=2,
        semanas_standby=1,
        custo_mob=100.0,
        custo_demob=90.0,
        custo_standby_total=30.0,
        custo_campanha=220.0,
        economia_vs_dismissal=15.0,
        atividades=["A1", "A2"],
    )
    analise_full = SimpleNamespace(
        n_campanhas=1,
        economia_total=15.0,
        custo_standby_total=30.0,
        economia_liquida=15.0,
        campanhas=[camp],
        alertas_custo_duplicado=["alerta-1"],
    )
    canonical_full = SimpleNamespace(equipes_diretas=[], analise_campanhas=analise_full)
    gmod.render_campanha_frota(wb_full, canonical_full)
    assert "CAMPANHA.FROTA" in wb_full.sheetnames
