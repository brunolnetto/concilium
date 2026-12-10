"""bucket_from_week_iso — período de uma semana ISO pela segunda-feira (P23 N16.4).

#232: os auxiliares legados de BDI, pool e indiretos foram removidos com as faces
monetárias legadas; as faces vêm do cubo exato (P23 N18).
"""

from __future__ import annotations

import pytest

from concilium.application.services.analytics.cube_projection_views import bucket_from_week_iso


class TestBucketFromWeekIso:
    def test_semana_granularidade_returns_as_is(self):
        assert bucket_from_week_iso("2026-W23", "semana") == "2026-W23"

    def test_mes_granularidade(self):
        # 2026-W23: Mon of W23 is 2026-06-01 (June)
        result = bucket_from_week_iso("2026-W23", "mes")
        assert result == "2026-06"

    def test_bimestre_granularidade(self):
        # June -> bimestre 3 ((6-1)//2+1=3)
        result = bucket_from_week_iso("2026-W23", "bimestre")
        assert result == "2026-B3"

    def test_trimestre_granularidade(self):
        # June -> trimestre 2 ((6-1)//3+1=2)
        result = bucket_from_week_iso("2026-W23", "trimestre")
        assert result == "2026-T2"

    def test_semestre_granularidade(self):
        # June -> semestre 1 ((6-1)//6+1=1)
        result = bucket_from_week_iso("2026-W23", "semestre")
        assert result == "2026-S1"

    def test_ano_granularidade(self):
        result = bucket_from_week_iso("2026-W23", "ano")
        assert result == "2026"

    def test_invalid_granularidade_raises(self):
        with pytest.raises(ValueError, match="Granularidade inválida"):
            bucket_from_week_iso("2026-W23", "decada")  # type: ignore[arg-type]

    def test_week_1_january(self):
        # 2026-W01 Monday is 2025-12-29 (ISO week 1 of 2026 starts in Dec 2025)
        result = bucket_from_week_iso("2026-W01", "mes")
        assert result == "2025-12"

    def test_week_52_december(self):
        # 2025-W52: typically December 2025
        result = bucket_from_week_iso("2025-W52", "mes")
        assert result == "2025-12"

    def test_second_semester(self):
        # September -> semestre 2
        result = bucket_from_week_iso("2026-W40", "semestre")
        assert result == "2026-S2"

    def test_q4_trimestre(self):
        # November -> trimestre 4
        result = bucket_from_week_iso("2026-W45", "trimestre")
        assert result == "2026-T4"


# ---------------------------------------------------------------------------
# _mob_eventos_por_periodo (lines 214-219) — tested indirectly via public interface
# but also via the function if importable
# ---------------------------------------------------------------------------
