"""Testes ADR-162 Fase 3 (D4) — permanência/custo de 1 frente robustos a rampa.

Cobre `_sum_1frente_cost`/`_calc_custo_cron` e `_resolve_permanencia_e_custo_total_ajustados`
(skill 05, `_dimensionamento_itens.py`/`_dimensionamento_orquestracao.py`):

  - a versão anterior (ADR-091) dividia o agregado multi-frente (`team_weeks`/`custo_total`)
    por um único `num_equipes_paralelas` constante — exato só quando o número de frentes é
    constante em todas as semanas ativas (`team_weeks/max_n == ativos`)
  - com rampa (num_equipes variando semana a semana), essa divisão SEMPRE subestima ou empata
    com a permanência real (`team_weeks/max_n <= ativos`, nunca `>`, pela definição de `max_n`)
  - a correção soma a taxa semanal de 1 frente de referência semana a semana
    (`_sum_1frente_cost`), sem depender de nenhum `num_equipes_paralelas` — robusta a
    qualquer forma de rampa (mobilização parcial, lesão climática, etc.)
  - verificado numericamente contra o benchmark AGIS: agrega ~+6,55% no custo_direto
    (`test_cost_decomposition_adr104.py::test_agis_custo_direto_matches_reference`),
    puxado majoritariamente por eap-1_6 (team_weeks=72, ativos=25, max_n=4 —
    72/4=18 semanas estimadas vs. 25 reais, ~28% de subestimação antes da correção)
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from unittest.mock import MagicMock

_MANIFESTS = Path(__file__).resolve().parents[4] / "src" / "concilium" / "application" / "skills" / "manifests"


def _load_mod(skill_dir: str, mod_name: str):
    key = f"_adr162_d4_test_{skill_dir}_{mod_name}"
    if key in sys.modules:
        return sys.modules[key]
    path = _MANIFESTS / skill_dir / f"{mod_name}.py"
    if not path.exists():
        path = _MANIFESTS / skill_dir / mod_name / "__init__.py"
    spec = importlib.util.spec_from_file_location(key, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[key] = mod
    spec.loader.exec_module(mod)
    return mod


def _h05():
    return _load_mod("05-equipes-e-alocacao", "_skill_helpers")


def _make_cron(seq: list[int], assigned_resources: dict | None = None):
    periodos = {}
    for i, n in enumerate(seq):
        d = MagicMock()
        d.num_equipes = n
        d.eficiencia = 1.0
        periodos[f"2026-W{i + 1:02d}"] = d
    cron = MagicMock()
    cron.distribuicao_semanal = periodos
    cron.assigned_resources = assigned_resources or {}
    return cron


