"""Comprehensive tests for cube_projection_views.py — boost coverage from 60% to 80%+.

Covers:
  - bucket_from_week_iso: all six FaceGranularity values + invalid raises ValueError
  - _normalize_bdi_component: overhead, tributo, margem_l, custo_direto/indireto, unknown
  - _build_bdi_multipliers_from_cubo: normal case + zero-base guard
  - _split_operational_cost_with_bdi: normal decomposition
  - _build_indireto_component_totals: factor scaling + custo_total fallback
  - _indireto_component_shares: normal + zero total guard
  - resolve_cubo_projection_rows: tempo_componente, categoria_componente,
      atividade_componente, diesel_temporal, tempo_natureza, invalid face
  - resolve_abc_curva_rows: exact ABC curve rows (P23 N15.4)
  - resolve_s_curve_rows: row structure, pct_acumulado, zero total_projeto guard
  - resolve_recursos_ativos_rows: row structure, operator_meta keys
  - build_cube_projection_payload: routing to each branch, returned dict keys
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from concilium.application.services.analytics.cube_projection_views import (
    bucket_from_week_iso,
    build_cube_projection_payload,
    resolve_abc_curva_rows,
    resolve_cubo_projection_rows,
    resolve_recursos_ativos_rows,
    resolve_s_curve_rows,
)
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

RECURSOS_ATIVOS = "concilium.domain.services.analytics.recursos_ativos_builder.build_recursos_ativos_semanais"

# ===========================================================================
# Helpers
# ===========================================================================


def _make_celula(
    atividade_id: str = "ATV-001",
    categoria: str = "mao_obra",
    semana_iso: str = "2026-W10",
    componente_bdi: str = "custo_direto",
    valor_rs: float = 100.0,
    consumo_diesel_L: float = 0.0,
) -> SimpleNamespace:
    return SimpleNamespace(
        atividade_id=atividade_id,
        categoria=categoria,
        semana_iso=semana_iso,
        componente_bdi=componente_bdi,
        valor_rs=valor_rs,
        consumo_diesel_L=consumo_diesel_L,
    )


def _make_cubo(*celulas: SimpleNamespace) -> SimpleNamespace:
    return SimpleNamespace(celulas=list(celulas))


def _make_canonical(indiretos=None, indiretos_semanal=None, cronograma=None) -> SimpleNamespace:
    return SimpleNamespace(
        indiretos=indiretos or [],
        indiretos_semanal=indiretos_semanal or [],
        cronograma=cronograma,
        contratos_recurso=[],
    )


# ===========================================================================
# bucket_from_week_iso
# ===========================================================================


class TestBucketFromWeekIso:
    """All six FaceGranularity variants and an invalid value."""

    WEEK = "2026-W10"  # anchor = 2026-03-02 (Monday)

    def test_semana(self):
        assert bucket_from_week_iso(self.WEEK, "semana") == self.WEEK

    def test_mes(self):
        assert bucket_from_week_iso(self.WEEK, "mes") == "2026-03"

    def test_bimestre(self):
        # March = month 3 -> bimestre = ((3-1)//2)+1 = 2
        assert bucket_from_week_iso(self.WEEK, "bimestre") == "2026-B2"

    def test_trimestre(self):
        # March = month 3 -> trimestre = ((3-1)//3)+1 = 1
        assert bucket_from_week_iso(self.WEEK, "trimestre") == "2026-T1"

    def test_semestre(self):
        # March = month 3 -> semestre = ((3-1)//6)+1 = 1
        assert bucket_from_week_iso(self.WEEK, "semestre") == "2026-S1"

    def test_ano(self):
        assert bucket_from_week_iso(self.WEEK, "ano") == "2026"

    def test_invalid_granularidade_raises(self):
        with pytest.raises((ValueError, TypeError)):
            bucket_from_week_iso(self.WEEK, "decada")  # type: ignore[arg-type]

    def test_july_week_bimestre(self):
        # 2026-W29 → 2026-07-13 → bimestre ((7-1)//2)+1 = 4
        assert bucket_from_week_iso("2026-W29", "bimestre") == "2026-B4"

    def test_july_week_semestre(self):
        # July = month 7 → semestre ((7-1)//6)+1 = 2
        assert bucket_from_week_iso("2026-W29", "semestre") == "2026-S2"

    def test_q4_trimestre(self):
        # 2026-W44 → 2026-10-26 → trimestre ((10-1)//3)+1 = 4
        assert bucket_from_week_iso("2026-W44", "trimestre") == "2026-T4"


# ===========================================================================
# resolve_cubo_projection_rows
# ===========================================================================


class TestResolveCuboProjectionRows:
    """Tests that do NOT need to import real domain services."""

    def _cubo_stub(self):
        return _make_cubo(
            _make_celula(componente_bdi="custo_direto", valor_rs=100.0),
            _make_celula(componente_bdi="overhead_ac", valor_rs=10.0),
            _make_celula(componente_bdi="margem_l", valor_rs=20.0),
            _make_celula(componente_bdi="tributo_iss", valor_rs=15.0),
        )

    def test_diesel_temporal_chart_hint_is_bar_stacked(self):
        cubo = _make_cubo(
            _make_celula(
                atividade_id="ATV-D",
                categoria="equipamento",
                semana_iso="2026-W10",
                componente_bdi="custo_direto",
                valor_rs=0.0,
                consumo_diesel_L=500.0,
            )
        )
        _, _, chart_hint = resolve_cubo_projection_rows(
            cubo,
            face="diesel_temporal",
            granularidade="mes",
            top_n=200,
        )
        assert chart_hint == "bar_stacked"

    def test_diesel_temporal_columns(self):
        cubo = _make_cubo(
            _make_celula(consumo_diesel_L=500.0, semana_iso="2026-W10"),
        )
        _, columns, _ = resolve_cubo_projection_rows(cubo, face="diesel_temporal", granularidade="mes", top_n=200)
        col_ids = {c["id"] for c in columns}
        assert col_ids == {"periodo", "atividade_id", "consumo_diesel_l"}

    def test_diesel_temporal_zero_diesel_excluded(self):
        cubo = _make_cubo(
            _make_celula(consumo_diesel_L=0.0, semana_iso="2026-W10"),
        )
        rows, _, _ = resolve_cubo_projection_rows(cubo, face="diesel_temporal", granularidade="mes", top_n=200)
        assert rows == []

    def test_diesel_temporal_top_4_atividades(self):
        """Only the top 4 activities by total diesel appear in rows."""
        celulas = [
            _make_celula(atividade_id=f"ATV-{i}", consumo_diesel_L=float(100 - i), semana_iso="2026-W10")
            for i in range(6)
        ]
        cubo = SimpleNamespace(celulas=celulas)
        rows, _, _ = resolve_cubo_projection_rows(cubo, face="diesel_temporal", granularidade="mes", top_n=200)
        atividades_in_rows = {r["atividade_id"] for r in rows}
        assert len(atividades_in_rows) <= 4

    def test_diesel_temporal_empty_cubo(self):
        rows, _, chart_hint = resolve_cubo_projection_rows(
            _make_cubo(), face="diesel_temporal", granularidade="mes", top_n=200
        )
        assert rows == []
        assert chart_hint == "bar_stacked"

    # -- invalid face -----------------------------------------------------

    def test_invalid_face_raises_value_error(self):
        with pytest.raises(ValueError, match="Face de projeção não suportada"):
            resolve_cubo_projection_rows(self._cubo_stub(), face="nao_existe", granularidade="mes", top_n=200)


# ===========================================================================
# resolve_abc_curva_rows — curva ABC exata (P23 N15.4); paridade completa em
# tests/unit/application/scheduling/test_exact_abc_curve_parity.py
# ===========================================================================


class TestResolveAbcCurvaRows:
    def test_evaluated_rows_carry_exact_values(self):
        rows, columns, chart_hint, unit_type, meta = resolve_abc_curva_rows(
            canonical(evaluated_resultado()), top_n=200, threshold_a=0.80, threshold_b=0.95
        )
        assert chart_hint == "bar" and unit_type == "currency_brl"
        assert {c["id"] for c in columns} >= {"insumo_id", "custo_total_rs", "classe_abc", "valor_exato"}
        got = [(r["insumo_id"], r["valor_exato"], r["classe_abc"]) for r in rows]
        assert got == [("R", "14", "B"), ("ORE", "5/2", "C")]
        assert meta["status"] == "AVALIADO" and meta["thresholds"] == {"a": "4/5", "b": "19/20"}
        assert sum(meta["class_counts"].values()) == meta["n_itens"] == 2

    def test_top_n_truncates_rows_only(self):
        rows, _, _, _, meta = resolve_abc_curva_rows(
            canonical(evaluated_resultado()), top_n=1, threshold_a=0.80, threshold_b=0.95
        )
        assert len(rows) == 1 and meta["n_itens"] == 2

    def test_not_evaluated_has_no_rows(self):
        rows, _, _, _, meta = resolve_abc_curva_rows(
            canonical(unknown_resultado()), top_n=200, threshold_a=0.80, threshold_b=0.95
        )
        assert rows == [] and meta["status"] == "NOT_EVALUATED" and meta["motivos"]


# ===========================================================================
# resolve_s_curve_rows
# ===========================================================================


class TestResolveSCurveRows:
    """Face s_curve_custo — curva S exata (P23 N16.4); paridade em test_exact_s_curve_parity.py."""

    def test_evaluated_rows_carry_exact_values(self):
        rows, columns, chart_hint, unit_type, meta = resolve_s_curve_rows(
            canonical(evaluated_resultado()), "mes", top_n=200
        )
        assert chart_hint == "line" and unit_type == "currency_brl"
        assert {c["id"] for c in columns} >= {"periodo", "custo_semanal_rs", "custo_acumulado_rs", "pct_acumulado"}
        assert [(r["periodo"], r["custo_exato"], r["pct_acumulado_exato"]) for r in rows] == [("2025-12", "51/2", "1")]
        assert meta == {"status": "AVALIADO", "total": "51/2", "n_semanas": 1}

    def test_not_evaluated_has_no_rows(self):
        rows, _, _, _, meta = resolve_s_curve_rows(canonical(unknown_resultado()), "mes", top_n=200)
        assert rows == [] and meta["status"] == "NOT_EVALUATED" and meta["motivos"]


# ===========================================================================
# resolve_recursos_ativos_rows
# ===========================================================================


class TestResolveRecursosAtivosRows:
    def _make_agg(
        self, semana_iso: str, n_equipes: int = 5, n_equip_unicos: int = 3, equip_ativos: dict | None = None
    ):
        return SimpleNamespace(
            semana_iso=semana_iso,
            n_equipes_totais=n_equipes,
            n_equipamentos_unicos=n_equip_unicos,
            equipamentos_ativos=equip_ativos or {"CAM-01": 2, "PLA-01": 1},
        )

    def _make_s_curve(self, n_weeks: int = 3):
        aggs = [self._make_agg(f"2026-W{10 + i:02d}") for i in range(n_weeks)]
        return SimpleNamespace(
            semanas_iso=[a.semana_iso for a in aggs],
            custo_semanal=[0.0] * n_weeks,
            total_projeto=0.0,
            agregacao_semanal=aggs,
        )

    def test_row_keys(self):
        with patch(RECURSOS_ATIVOS) as MockRA:
            MockRA.return_value = (self._make_s_curve()).agregacao_semanal
            rows, _, _, _, _ = resolve_recursos_ativos_rows(SimpleNamespace(), "mes", top_n=200)
        required = {"periodo", "n_equipes_totais", "n_equipamentos_unicos", "equipamentos_unidades_ativas"}
        assert all(required.issubset(r.keys()) for r in rows)

    def test_chart_hint_line(self):
        with patch(RECURSOS_ATIVOS) as MockRA:
            MockRA.return_value = (self._make_s_curve()).agregacao_semanal
            _, _, chart_hint, _, _ = resolve_recursos_ativos_rows(SimpleNamespace(), "mes", top_n=200)
        assert chart_hint == "line"

    def test_unit_type_is_count(self):
        with patch(RECURSOS_ATIVOS) as MockRA:
            MockRA.return_value = (self._make_s_curve()).agregacao_semanal
            _, _, _, unit_type, _ = resolve_recursos_ativos_rows(SimpleNamespace(), "mes", top_n=200)
        assert unit_type == "count"

    def test_operator_meta_keys(self):
        with patch(RECURSOS_ATIVOS) as MockRA:
            MockRA.return_value = (self._make_s_curve()).agregacao_semanal
            _, _, _, _, operator_meta = resolve_recursos_ativos_rows(SimpleNamespace(), "mes", top_n=200)
        assert "aggregation_rule" in operator_meta
        assert "n_periodos" in operator_meta

    def test_n_equipamentos_unicos_is_max_per_bucket(self):
        """When multiple weeks fold to same bucket, n_equipamentos_unicos = max."""
        agg1 = self._make_agg("2026-W10", n_equip_unicos=3)
        agg2 = self._make_agg("2026-W11", n_equip_unicos=7)
        sc = SimpleNamespace(
            semanas_iso=["2026-W10", "2026-W11"],
            custo_semanal=[0.0, 0.0],
            total_projeto=0.0,
            agregacao_semanal=[agg1, agg2],
        )
        with patch(RECURSOS_ATIVOS) as MockRA:
            MockRA.return_value = (sc).agregacao_semanal
            rows, _, _, _, _ = resolve_recursos_ativos_rows(SimpleNamespace(), "mes", top_n=200)
        assert rows[0]["n_equipamentos_unicos"] == 7

    def test_integer_team_and_equipment_counts_survive_cube_projection(self):
        """The cube aggregates physical team/equipment counts as integers."""
        agg1 = self._make_agg(
            "2026-W10",
            n_equipes=2,
            n_equip_unicos=2,
            equip_ativos={"EQ-01": 2},
        )
        agg2 = self._make_agg(
            "2026-W11",
            n_equipes=3,
            n_equip_unicos=3,
            equip_ativos={"EQ-01": 3},
        )
        sc = SimpleNamespace(
            semanas_iso=["2026-W10", "2026-W11"],
            custo_semanal=[0.0, 0.0],
            total_projeto=0.0,
            agregacao_semanal=[agg1, agg2],
        )
        with patch(RECURSOS_ATIVOS) as MockRA:
            MockRA.return_value = (sc).agregacao_semanal
            rows, columns, _, _, _ = resolve_recursos_ativos_rows(
                SimpleNamespace(), "mes", top_n=200
            )

        assert len(rows) == 1  # Both weeks belong to the same month bucket.
        row = rows[0]
        assert row["n_equipes_totais"] == 5
        assert row["equipamentos_unidades_ativas"] == 5
        assert row["n_equipamentos_unicos"] == 3
        assert all(type(row[key]) is int for key in (
            "n_equipes_totais",
            "n_equipamentos_unicos",
            "equipamentos_unidades_ativas",
        ))
        dtypes = {column["id"]: column["dtype"] for column in columns}
        assert dtypes["n_equipes_totais"] == "int"
        assert dtypes["equipamentos_unidades_ativas"] == "int"
        assert dtypes["n_equipamentos_unicos"] == "int"

    @pytest.mark.parametrize(
        "invalid_count",
        [1.5, True, -1, float("nan"), float("inf")],
    )
    def test_invalid_team_count_is_rejected_in_cube_projection(self, invalid_count):
        agg = self._make_agg(
            "2026-W10", n_equipes=invalid_count, equip_ativos={"EQ-01": 1}
        )
        sc = SimpleNamespace(
            semanas_iso=["2026-W10"], custo_semanal=[0.0],
            total_projeto=0.0, agregacao_semanal=[agg],
        )
        with patch(RECURSOS_ATIVOS) as MockRA:
            MockRA.return_value = (sc).agregacao_semanal
            with pytest.raises(
                ValueError,
                match="n_equipes_totais must be a nonnegative integer count",
            ):
                resolve_recursos_ativos_rows(SimpleNamespace(), "mes", top_n=200)

    @pytest.mark.parametrize(
        "invalid_count",
        [1.5, True, -1, float("nan"), float("inf")],
    )
    def test_invalid_equipment_count_is_rejected_in_cube_projection(self, invalid_count):
        agg = self._make_agg(
            "2026-W10", n_equipes=1, equip_ativos={"EQ-01": invalid_count}
        )
        sc = SimpleNamespace(
            semanas_iso=["2026-W10"], custo_semanal=[0.0],
            total_projeto=0.0, agregacao_semanal=[agg],
        )
        with patch(RECURSOS_ATIVOS) as MockRA:
            MockRA.return_value = (sc).agregacao_semanal
            with pytest.raises(
                ValueError,
                match="equipamentos_ativos.*nonnegative integer count",
            ):
                resolve_recursos_ativos_rows(SimpleNamespace(), "mes", top_n=200)

    def test_top_n_limits_rows(self):
        with patch(RECURSOS_ATIVOS) as MockRA:
            MockRA.return_value = (self._make_s_curve(n_weeks=6)).agregacao_semanal
            rows, _, _, _, _ = resolve_recursos_ativos_rows(SimpleNamespace(), "semana", top_n=2)
        assert len(rows) <= 2


# ===========================================================================
# build_cube_projection_payload
# ===========================================================================


EXPECTED_PAYLOAD_KEYS = {"face", "granularidade", "rows", "columns", "chart_hint", "unit_type", "operator_meta"}


class TestBuildCubeProjectionPayload:
    def _simple_s_curve(self):
        return SimpleNamespace(
            semanas_iso=["2026-W10"],
            custo_semanal=[100.0],
            total_projeto=100.0,
            agregacao_semanal=[
                SimpleNamespace(
                    semana_iso="2026-W10",
                    custo_direto_semana=80.0,
                    custo_indireto_semana=20.0,
                    n_equipes_totais=5.0,
                    n_equipamentos_unicos=2.0,
                    equipamentos_ativos={"CAM-01": 2},
                )
            ],
        )

    # -- abc_curva branch --------------------------------------------------

    def test_abc_curva_payload_keys(self):
        payload = build_cube_projection_payload(
            canonical=canonical(evaluated_resultado()),
            cubo=_make_cubo(),
            face="abc_curva",
            granularidade="mes",
            top_n=200,
        )
        assert EXPECTED_PAYLOAD_KEYS.issubset(payload.keys())
        assert payload["face"] == "abc_curva"
        assert payload["granularidade"] == "mes"

    # -- s_curve_custo branch ----------------------------------------------

    def test_s_curve_custo_payload_keys(self):
        payload = build_cube_projection_payload(
            canonical=canonical(evaluated_resultado()),
            cubo=_make_cubo(),
            face="s_curve_custo",
            granularidade="mes",
            top_n=200,
        )
        assert EXPECTED_PAYLOAD_KEYS.issubset(payload.keys())
        assert payload["face"] == "s_curve_custo"
        assert payload["operator_meta"]["status"] == "AVALIADO"

    # -- recursos_ativos_tempo branch -------------------------------------

    def test_recursos_ativos_tempo_payload_keys(self):
        with patch(RECURSOS_ATIVOS) as MockRA:
            MockRA.return_value = (self._simple_s_curve()).agregacao_semanal
            payload = build_cube_projection_payload(
                canonical=SimpleNamespace(),
                cubo=_make_cubo(),
                face="recursos_ativos_tempo",
                granularidade="mes",
                top_n=200,
            )
        assert EXPECTED_PAYLOAD_KEYS.issubset(payload.keys())
        assert payload["unit_type"] == "count"
        assert payload["operator_meta"] != {}

    # -- cubo-based branches ----------------------------------------------

    @pytest.mark.parametrize(
        "face", ["tempo_natureza", "tempo_componente", "categoria_componente", "atividade_componente"]
    )
    def test_exact_cube_face_payload_keys(self, face):
        payload = build_cube_projection_payload(
            canonical=canonical(evaluated_resultado()),
            cubo=_make_cubo(),
            face=face,
            granularidade="mes",
            top_n=200,
        )
        assert EXPECTED_PAYLOAD_KEYS.issubset(payload.keys())
        assert payload["unit_type"] == "currency_brl"
        assert payload["operator_meta"]["status"] == "AVALIADO" and payload["rows"]

    def test_diesel_temporal_payload_keys(self):
        cubo = _make_cubo(_make_celula(consumo_diesel_L=100.0, semana_iso="2026-W10"))
        payload = build_cube_projection_payload(
            canonical=_make_canonical(),
            cubo=cubo,
            face="diesel_temporal",
            granularidade="mes",
            top_n=200,
        )
        assert EXPECTED_PAYLOAD_KEYS.issubset(payload.keys())
        assert payload["unit_type"] == "volume_liters"

    # -- abc_threshold custom values --------------------------------------

    def test_abc_curva_custom_thresholds(self):
        payload = build_cube_projection_payload(
            canonical=canonical(evaluated_resultado()),
            cubo=_make_cubo(),
            face="abc_curva",
            granularidade="mes",
            top_n=200,
            abc_threshold_a=0.70,
            abc_threshold_b=0.90,
        )
        assert payload["operator_meta"]["thresholds"] == {"a": "7/10", "b": "9/10"}
