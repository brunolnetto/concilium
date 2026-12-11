"""Tests for concilium.infrastructure.adapters.excel.cash_flow module."""

from __future__ import annotations

from unittest.mock import MagicMock

# ─── helpers for building minimal CanonicalModel ──────────────────────────────


def _make_minimal_canonical():
    """Build a CanonicalModel with only required fields populated."""
    from concilium.domain.models.canonical import CanonicalModel

    data = {
        "meta": {"gerado_em": "2026-01-01T00:00:00Z", "contexto_id": "ctx-test"},
        "projeto": {
            "id": "proj-test",
            "nome": "Test Project",
            "tipo_obra": "terraplenagem",
            "localizacao": "SP",
            "coordenadas": {"lat": -23.5, "lng": -46.6},
            "regime_trabalho": {"dias_semana": 6, "horas_dia": 8},
            "data_inicio": "2026-01-01",
            "data_termino": "2026-12-31",
            "snapshot_catalogo_id": "cat-v1",
            "snapshot_perfil_id": "perf-v1",
        },
    }
    return CanonicalModel.model_validate(data)


# ─── helpers: _next_month ─────────────────────────────────────────────────────


class TestNextMonth:
    def test_next_month_mid_year(self):
        from concilium.infrastructure.adapters.excel.cash_flow import _next_month

        assert _next_month((2026, 6)) == (2026, 7)

    def test_next_month_december_wraps_to_january(self):
        from concilium.infrastructure.adapters.excel.cash_flow import _next_month

        assert _next_month((2026, 12)) == (2027, 1)

    def test_next_month_january(self):
        from concilium.infrastructure.adapters.excel.cash_flow import _next_month

        assert _next_month((2025, 1)) == (2025, 2)


# ─── _cash_flow ───────────────────────────────────────────────────────────────


# ─── _monthly_qty_by_item ─────────────────────────────────────────────────────


class TestMonthlyQtyByItem:
    def test_returns_empty_without_cronograma(self):
        from concilium.infrastructure.adapters.excel.cash_flow import _monthly_qty_by_item

        canonical = _make_minimal_canonical()  # cronograma=None
        result = _monthly_qty_by_item(canonical, [(2026, 1)])
        assert result == {}

    def test_aggregates_by_activity_and_month(self):
        from concilium.infrastructure.adapters.excel.cash_flow import _monthly_qty_by_item

        dist1 = MagicMock()
        dist1.qtd_executada = 10.0
        dist2 = MagicMock()
        dist2.qtd_executada = 5.0

        act = MagicMock()
        act.activity_id = "ACT-1"
        # 2026-W02 and 2026-W03 both map to January 2026; W06 maps to February 2026
        act.distribuicao_semanal = {
            "2026-W02": dist1,  # January 2026
            "2026-W03": dist2,  # January 2026
        }

        canonical = MagicMock()
        canonical.cronograma = MagicMock()
        canonical.cronograma.scheduled_activities = [act]

        months = [(2026, 1), (2026, 2)]
        result = _monthly_qty_by_item(canonical, months)
        assert "ACT-1" in result
        assert result["ACT-1"][(2026, 1)] == 15.0
        assert result["ACT-1"][(2026, 2)] == 0.0

    def test_skips_weeks_not_in_project_months(self):
        from concilium.infrastructure.adapters.excel.cash_flow import _monthly_qty_by_item

        dist = MagicMock()
        dist.qtd_executada = 7.0

        act = MagicMock()
        act.activity_id = "ACT-2"
        # 2026-W50 maps to December 2026
        act.distribuicao_semanal = {"2026-W50": dist}

        canonical = MagicMock()
        canonical.cronograma = MagicMock()
        canonical.cronograma.scheduled_activities = [act]

        months = [(2026, 1)]  # December not in months
        result = _monthly_qty_by_item(canonical, months)
        assert result["ACT-2"][(2026, 1)] == 0.0
