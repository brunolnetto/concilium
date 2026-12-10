"""Naive timestamps are read as UTC, so they compare with datetime.now(UTC)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest

from concilium.domain.datetimes import as_utc, parse_utc


def test_naive_iso_is_read_as_utc() -> None:
    assert parse_utc("2026-12-10T10:00:00") == datetime(2026, 12, 10, 10, tzinfo=UTC)


def test_z_suffix_and_offsets_are_converted_to_utc() -> None:
    assert parse_utc("2026-12-10T10:00:00Z") == datetime(2026, 12, 10, 10, tzinfo=UTC)
    assert parse_utc("2026-12-10T07:00:00-03:00") == datetime(2026, 12, 10, 10, tzinfo=UTC)
    assert parse_utc("2026-12-10T07:00:00-03:00").tzinfo is UTC


def test_result_compares_with_aware_now() -> None:
    assert datetime.now(UTC) - parse_utc("2000-01-01T00:00:00") > timedelta(days=1)


def test_as_utc_keeps_the_instant() -> None:
    aware = datetime(2026, 1, 1, 12, tzinfo=timezone(timedelta(hours=2)))
    assert as_utc(aware) == aware and as_utc(aware).tzinfo is UTC
    assert as_utc(datetime(2026, 1, 1, 12)).tzinfo is UTC


def test_invalid_text_raises_value_error() -> None:
    with pytest.raises(ValueError):
        parse_utc("ontem")


def test_tool_invocation_duration_mixes_naive_and_aware_timestamps() -> None:
    """Mixing a naive and an aware timestamp used to raise TypeError (not caught)."""
    from concilium.infrastructure.observability.cubo_tool_invocations import _duration_ms

    assert _duration_ms("2026-12-10T10:00:00", "2026-12-10T10:00:01.5Z") == 1500
    assert _duration_ms("2026-12-10T10:00:00Z", "lixo") == 0
