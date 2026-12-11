"""ADR-137 D1 — Aviso quando o pool decide perpetuação com custo mob/demob zerado.

TDD: testes escritos antes da implementação.

Contexto: _build_perpetuation_chains cai (propositalmente) para o heurístico
baseado em tempo (gap <= delta_max) quando custo_mob_unit + custo_demob_unit == 0
(ex: rcpsp_spec derivado automaticamente do canônico nunca popula esses campos —
ver ADR-137 P1). Esse fallback é intencional, mas até agora não deixava rastro
algum na lista de validações — o usuário não tinha como saber que a decisão de
perpetuação estava sendo tomada sem qualquer base de custo real.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent

_HELPERS_A = _ROOT / "src/concilium/application/skills/manifests/05-equipes-e-alocacao/_skill_helpers/__init__.py"

sys.path.insert(0, str(_ROOT / "src"))


def _load_helpers_a() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_skill_helpers_a", _HELPERS_A)
    assert spec and spec.loader, f"Não encontrou {_HELPERS_A}"
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_skill_helpers_a"] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _weeks(start: int, end: int) -> list[str]:
    return [f"2026-W{w:02d}" for w in range(start, end + 1)]


def _items(starts_ends: list[tuple[int, int]], required: int = 1) -> list[dict]:
    result = []
    for i, (s, e) in enumerate(starts_ends):
        result.append(
            {
                "item_id": f"act-{i + 1}",
                "required": required,
                "active_weeks": _weeks(s, e),
                "machine_weeks": (e - s + 1) * required,
                "start_idx": s,
                "end_idx": e + 1,
                "semana_inicio": f"2026-W{s:02d}",
                "semana_fim": f"2026-W{e:02d}",
            }
        )
    return result


class TestValPoolSemTarifaP16:
    """P23 N40 (#234): the ADR-137 time heuristic is gone; without a declared P16 tariff no gap
    is kept idle, and the type with gaps gets VAL-POOL-SEM-TARIFA-P16 instead of VAL-POOL-MOB-ZERO."""

    def _run(self, items, **kwargs):
        mod = _load_helpers_a()
        validacoes: list = []
        chains = mod._build_perpetuation_chains(tipo_id="ESC", items=items, validacoes=validacoes, **kwargs)
        return chains, validacoes

    def test_sem_tarifa_com_gap_emite_aviso(self):
        chains, validacoes = self._run(_items([(1, 4), (6, 9)]), custo_mob_unit=80_000.0, custo_demob_unit=40_000.0)
        assert len(chains) == 2
        aviso = [v for v in validacoes if v.codigo == "VAL-POOL-SEM-TARIFA-P16"]
        assert len(aviso) == 1 and aviso[0].status == "AVISO" and "ESC" in aviso[0].mensagem
        assert not [v for v in validacoes if v.codigo == "VAL-POOL-MOB-ZERO"]

    def test_um_unico_trecho_nao_emite_aviso(self):
        _chains, validacoes = self._run(_items([(1, 4), (3, 9)]))  # overlap: one run, no gap
        assert validacoes == []

    def test_com_tarifa_nao_emite_aviso(self):
        _chains, validacoes = self._run(_items([(1, 4), (6, 9)]), regra_p16=lambda gap: True)
        assert validacoes == []
