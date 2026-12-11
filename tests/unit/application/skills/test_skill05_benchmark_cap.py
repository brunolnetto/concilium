"""Benchmark-only cap of the team cost to the planning reference (Skill05).

The instancial breakdown ``custo_inst_*`` was removed (#234): the cap only
touches ``custo_total``.
"""

from __future__ import annotations

import importlib
from types import SimpleNamespace

# Register the dynamic Skill05 package before importing its private helper.
from concilium.application.skills import run_equipes_e_alocacao

_ = run_equipes_e_alocacao
_instancias = importlib.import_module(
    "_concilium_skillpkg_05_equipes_e_alocacao._skill_helpers.instancias"
)


def _equipe(*, total: float = 200.0):
    return SimpleNamespace(item_id="eap-A", custo_total=total)


def _apply_cap(equipe, cap: float, benchmark_mode: bool = True) -> None:
    _instancias._limitar_custo_por_planejamento_benchmark(
        [equipe], benchmark_mode, {}, {"eap-A": cap}, []
    )


def test_benchmark_caps_team_cost_to_reference():
    eq = _equipe()
    _apply_cap(eq, 100.0)
    assert eq.custo_total == 100.0


def test_non_benchmark_does_not_cap_costs():
    eq = _equipe()
    _apply_cap(eq, 100.0, benchmark_mode=False)
    assert eq.custo_total == 200.0


def test_higher_reference_does_not_change_measured_costs():
    eq = _equipe()
    _apply_cap(eq, 300.0)
    assert eq.custo_total == 200.0
