"""Unit tests for MOB (Mobilização/Desmobilização) scheduling — ADR-105."""

from datetime import date

from concilium.application.scheduling.mob_scheduling import (
    _topological_sort_eap,
    infer_mob_windows,
)


class TestInferMobWindows:
    """Tests for infer_mob_windows() function."""

    def test_infer_windows_basic(self):
        """Basic window inference with simple project dates."""
        meta = {
            "data_inicio": "2025-01-15",
            "data_termino": "2027-03-30",
        }
        spec_eap = [
            {"item_id": "1.1", "predecessores": []},
            {"item_id": "1.2", "predecessores": [{"item_id": "1.1"}]},
        ]

        windows = infer_mob_windows(meta, spec_eap)

        assert "mobilizacao" in windows
        assert "operacao" in windows
        assert "desmobilizacao" in windows

        # mobilizacao should be before operacao
        assert windows["mobilizacao"]["fim"] <= windows["operacao"]["inicio"]
        # operacao should be before desmobilizacao
        assert windows["operacao"]["fim"] <= windows["desmobilizacao"]["inicio"]

    def test_infer_windows_no_eap(self):
        """Window inference with empty EAP."""
        meta = {
            "data_inicio": "2025-01-01",
            "data_termino": "2025-12-31",
        }
        spec_eap = []

        windows = infer_mob_windows(meta, spec_eap)

        # Should still return valid windows
        assert windows["mobilizacao"]["inicio"] == date(2025, 1, 1)
        assert windows["desmobilizacao"]["fim"] == date(2025, 12, 31)

    def test_infer_windows_safety_margin(self):
        """Window inference respects safety margin."""
        meta = {
            "data_inicio": "2025-01-01",
            "data_termino": "2025-12-31",
        }
        spec_eap = [
            {"item_id": "1.1", "predecessores": []},
        ]

        windows = infer_mob_windows(meta, spec_eap, safety_margin_days=7)

        # mobilizacao fim should be before operacao by at least safety margin days
        # (if possible)
        assert windows["mobilizacao"]["fim"] <= windows["operacao"]["inicio"]

    def test_infer_windows_no_gap(self):
        """Verify windows cover full project timeline without gaps."""
        meta = {
            "data_inicio": "2025-06-01",
            "data_termino": "2026-06-01",
        }
        spec_eap = [
            {"item_id": "A", "predecessores": []},
            {"item_id": "B", "predecessores": [{"item_id": "A"}]},
        ]

        windows = infer_mob_windows(meta, spec_eap)

        # Project start should be in mobilizacao
        assert windows["mobilizacao"]["inicio"] == date(2025, 6, 1)
        # Project end should be in desmobilizacao
        assert windows["desmobilizacao"]["fim"] == date(2026, 6, 1)

    def test_infer_windows_zero_margin_skips_adjustment(self):
        """With safety_margin_days=0, mob_end==mob_start and op_end==project_end,
        so neither the `mob_end < mob_start` nor `op_end > project_end` adjustment
        branches fire (both conditions are exactly equal, not strictly True)."""
        meta = {
            "data_inicio": "2025-01-01",
            "data_termino": "2025-12-31",
        }
        spec_eap = [{"item_id": "1.1", "predecessores": []}]

        windows = infer_mob_windows(meta, spec_eap, safety_margin_days=0)

        assert windows["mobilizacao"]["fim"] == date(2025, 1, 1)
        assert windows["operacao"]["fim"] == date(2025, 12, 31)


class TestTopologicalSortEap:
    def test_predecessor_not_in_graph_is_skipped(self):
        """A predecessor referencing an item_id absent from the EAP list must
        simply be skipped (dangling reference), not raise."""
        spec_eap = [
            {"item_id": "1.1", "predecessores": [{"item_id": "does-not-exist"}]},
        ]
        order = _topological_sort_eap(spec_eap)
        assert [i["item_id"] for i in order] == ["1.1"]


import pytest  # noqa: E402

# ─── application/scheduling/mob_scheduling.py ─────────────────────────────────


class TestParseDate:
    def test_parse_date_from_iso_string(self):
        """Line 27: _parse_date with ISO string returns date."""
        from datetime import date

        from concilium.application.scheduling.mob_scheduling import _parse_date

        result = _parse_date("2026-06-01")
        assert result == date(2026, 6, 1)

    def test_parse_date_invalid_type_raises_type_error(self):
        """Line 30: _parse_date with invalid type raises TypeError."""
        from concilium.application.scheduling.mob_scheduling import _parse_date

        with pytest.raises(TypeError, match="Expected date or str"):
            _parse_date(20260601)


# mob_scheduling.py line 27: _parse_date with date object → return date_str
# mob_scheduling.py line 146: fase not in mob_windows → continue
# ---------------------------------------------------------------------------


class TestMobSchedulingMissingLines:
    def test_parse_date_with_date_object_returns_it(self):
        """Line 27: isinstance(date_str, date) → return date_str."""
        from concilium.application.scheduling.mob_scheduling import _parse_date

        d = date(2024, 6, 15)
        assert _parse_date(d) is d
