"""ADR-106 F5 — constantes de janela de mobilização/desmobilização.

#234: o LifecycleEngine (custo em float das janelas) saiu; ficam as constantes de domínio.
"""

from __future__ import annotations


def _constants():
    from concilium.domain.constants import DEFAULT_LAG_DEMOB_SEMANAS, DEFAULT_LEADTIME_MOB_SEMANAS

    return DEFAULT_LEADTIME_MOB_SEMANAS, DEFAULT_LAG_DEMOB_SEMANAS


# ---------------------------------------------------------------------------
# Constantes padrão (ADR-106 F5)
# ---------------------------------------------------------------------------


class TestConstantesPadrao:
    def test_constantes_existem(self):
        lead, lag = _constants()
        assert lead is not None
        assert lag is not None

    def test_leadtime_default_e_2(self):
        lead, _ = _constants()
        assert lead == 2

    def test_lag_default_e_1(self):
        _, lag = _constants()
        assert lag == 1
