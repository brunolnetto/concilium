"""Datetimes com fuso explícito.

Timestamps gravados sem fuso (ISO sem offset) são tratados como UTC — o mesmo
fuso de ``datetime.now(UTC)`` usado na gravação. Assim, comparar ou subtrair um
timestamp lido de um JSON antigo de um ``datetime.now(UTC)`` nunca lança
``TypeError`` (naive × aware).
"""

from __future__ import annotations

from datetime import UTC, datetime


def as_utc(value: datetime) -> datetime:
    """``value`` com fuso: um datetime sem fuso é lido como UTC; com fuso, convertido para UTC."""
    if value.tzinfo is None:
        return datetime(
            value.year, value.month, value.day, value.hour, value.minute, value.second, value.microsecond, tzinfo=UTC
        )
    return value.astimezone(UTC)


def parse_utc(text: str) -> datetime:
    """ISO-8601 (aceita sufixo ``Z``) como datetime em UTC. Levanta ``ValueError`` se inválido."""
    return as_utc(datetime.fromisoformat(text.replace("Z", "+00:00")))
