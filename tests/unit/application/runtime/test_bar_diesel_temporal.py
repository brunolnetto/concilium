from __future__ import annotations

from datetime import date

from concilium.application.runtime.deliverables.visualizations.cube.bar_diesel_temporal import (
    _week_months_contribution,
    _week_of_month_index,
)


def test_week_of_month_index_keeps_wom5():
    assert _week_of_month_index(date(2026, 3, 1)) == 1
    assert _week_of_month_index(date(2026, 3, 7)) == 1
    assert _week_of_month_index(date(2026, 3, 8)) == 2
    assert _week_of_month_index(date(2026, 3, 28)) == 4
    assert _week_of_month_index(date(2026, 3, 29)) == 5
    assert _week_of_month_index(date(2026, 3, 31)) == 5


def test_week_months_contribution_preserves_total_and_wom5_when_crossing_month_end():
    portions = _week_months_contribution("2026-W14", 70.0)

    assert round(sum(portions.values()), 6) == 70.0
    assert ("2026-03", 5) in portions
    assert portions[("2026-03", 5)] > 0.0


from types import SimpleNamespace  # noqa: E402

# diesel_fisico.litros_diesel_por_semana: the physical liters behind bar_diesel_temporal (#234)
# ---------------------------------------------------------------------------


class TestDieselFallbackMissingLines:
    def _fn(self):
        from concilium.domain.services.analytics.diesel_fisico import litros_diesel_por_semana

        return litros_diesel_por_semana

    def test_horas_semana_zero_returns_empty(self):
        """Line 20: horas_semana <= 0 → return {}."""
        fallback = self._fn()
        regime = SimpleNamespace(horas_dia=0, dias_semana=0)
        projeto = SimpleNamespace(regime_trabalho=regime)
        sa = SimpleNamespace(activity_id="A1", distribuicao_semanal={})
        cron = SimpleNamespace(scheduled_activities=[sa])
        canonical = SimpleNamespace(
            cronograma=cron,
            equipes_diretas=[SimpleNamespace(item_id="A1", equipamentos=[])],
            projeto=projeto,
        )
        assert fallback(canonical) == {}

    def test_sa_activity_id_not_in_equipes_skipped(self):
        """Line 27: sa.activity_id not in equipes by_item → continue."""
        fallback = self._fn()
        regime = SimpleNamespace(horas_dia=8, dias_semana=5)
        projeto = SimpleNamespace(regime_trabalho=regime)
        sa = SimpleNamespace(activity_id="B1", distribuicao_semanal={})  # "B1" not in equipes
        cron = SimpleNamespace(scheduled_activities=[sa])
        equipe = SimpleNamespace(item_id="A1", equipamentos=[])
        canonical = SimpleNamespace(cronograma=cron, equipes_diretas=[equipe], projeto=projeto)
        result = fallback(canonical)
        assert result == {}

    def test_num_equipes_zero_skipped(self):
        """Line 31: n_eq <= 0 → continue."""
        fallback = self._fn()
        regime = SimpleNamespace(horas_dia=8, dias_semana=5)
        projeto = SimpleNamespace(regime_trabalho=regime)
        dist = SimpleNamespace(num_equipes=0, eficiencia=1.0)
        sa = SimpleNamespace(activity_id="A1", distribuicao_semanal={"2024-W10": dist})
        cron = SimpleNamespace(scheduled_activities=[sa])
        equipe = SimpleNamespace(item_id="A1", equipamentos=[])
        canonical = SimpleNamespace(cronograma=cron, equipes_diretas=[equipe], projeto=projeto)
        assert fallback(canonical) == {}

    def test_consumo_litros_hora_zero_skipped(self):
        """Line 36: consumo_lh <= 0 → continue."""
        fallback = self._fn()
        regime = SimpleNamespace(horas_dia=8, dias_semana=5)
        projeto = SimpleNamespace(regime_trabalho=regime)
        dist = SimpleNamespace(num_equipes=2, eficiencia=1.0)
        equip = SimpleNamespace(consumo_litros_hora=0.0, num_unidades=1)
        sa = SimpleNamespace(activity_id="A1", distribuicao_semanal={"2024-W10": dist})
        cron = SimpleNamespace(scheduled_activities=[sa])
        equipe = SimpleNamespace(item_id="A1", equipamentos=[equip])
        canonical = SimpleNamespace(cronograma=cron, equipes_diretas=[equipe], projeto=projeto)
        assert fallback(canonical) == {}

    def test_liters_by_hand(self):
        """(4 L/h × 2 un + 1 L/h × 1 un) × 8 h × 5 d × 2 equipes × 0.5 = 360 L."""
        regime = SimpleNamespace(horas_dia=8, dias_semana=5)
        dist = SimpleNamespace(num_equipes=2, eficiencia=0.5)
        equips = [
            SimpleNamespace(consumo_litros_hora=4.0, num_unidades=2),
            SimpleNamespace(consumo_litros_hora=1.0, num_unidades=1),
        ]
        sa = SimpleNamespace(activity_id="A1", distribuicao_semanal={"2024-W10": dist})
        canonical = SimpleNamespace(
            cronograma=SimpleNamespace(scheduled_activities=[sa]),
            equipes_diretas=[SimpleNamespace(item_id="A1", equipamentos=equips)],
            projeto=SimpleNamespace(regime_trabalho=regime),
        )
        assert self._fn()(canonical) == {"2024-W10": 360.0}


# ---------------------------------------------------------------------------

