"""Exact per-item catalog envelope C^cat_i, read from the persisted result (P23 N22, #255).

The envelope is persisted by the P21 pricing diagnostics; this reader checks it closes
exactly with the catalog benchmark and with its own fingerprint before returning any
number. Without the exact result, or with any incoherence, nothing is returned.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from fractions import Fraction
from typing import Any

from concilium.application.scheduling.exact_financial_view import AVALIADO, build_exact_financial_view

SCHEMA = "concilium.catalog-envelope.v1"
NOT_EVALUATED = "NOT_EVALUATED"


def _read(source: Any, key: str) -> Any:
    if isinstance(source, Mapping):
        return source.get(key)
    return getattr(source, key, None)


def _not_evaluated(reasons: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": reasons}


def _incoherent(detail: str) -> dict[str, Any]:
    return _not_evaluated([{
        "code": "ENVELOPE_INCOERENTE",
        "message": "O envelope de catálogo por item não fecha com o benchmark de catálogo (N22.2).",
        "detail": detail,
    }])


def _fingerprint(rows: list[tuple[str, Fraction, Fraction]], total: Fraction) -> str:
    payload = {
        "schema": SCHEMA,
        "activities": [{"id": item, "K": str(k), "V": str(v)} for item, k, v in rows],
        "total": str(total),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def read_catalog_envelope(canonical: Any) -> dict[str, Any]:
    """The exact per-item catalog envelope of ``canonical`` (model or JSON mapping), N22.2."""
    view = build_exact_financial_view(canonical)
    if view.get("status") != AVALIADO:
        return _not_evaluated([dict(r) for r in view.get("reasons") or []])
    resultado = _read(canonical, "resultado")
    envelope = _read(resultado, "catalog_envelope")
    if not isinstance(envelope, Mapping):
        return _not_evaluated([{
            "code": "ENVELOPE_AUSENTE",
            "message": "O resultado não persiste o envelope de catálogo por item (N22.1).",
            "detail": None,
        }])
    if envelope.get("schema") != SCHEMA:
        return _incoherent(f"schema {envelope.get('schema')!r}")
    items = envelope.get("itens")
    if not isinstance(items, list) or not items:
        return _incoherent("no items")
    try:
        rows: list[tuple[str, Fraction, Fraction]] = []
        seen: set[str] = set()
        for item in items:
            ident = item.get("item") if isinstance(item, Mapping) else None
            if not isinstance(ident, str) or not ident or ident in seen:
                return _incoherent(f"item id {ident!r} empty or repeated")
            seen.add(ident)
            k, v, t = (Fraction(str(item[f])) for f in ("contratual", "consumivel", "total"))
            if min(k, v) < 0:
                return _incoherent(f"{ident}: negative value")
            if k + v != t:
                return _incoherent(f"{ident}: contratual + consumivel != total")
            rows.append((ident, k, v))
        total = Fraction(str(envelope.get("total")))
        benchmark = Fraction(str(view.get("catalog_benchmark")))
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return _incoherent(f"malformed value: {exc}")
    if sum((k + v for _i, k, v in rows), Fraction(0)) != total:
        return _incoherent("sum of items != total")
    if total != benchmark:
        return _incoherent("total != catalog_benchmark")
    if envelope.get("fingerprint") != _fingerprint(rows, total):
        return _incoherent("fingerprint mismatch")
    return {
        "schema": SCHEMA,
        "status": AVALIADO,
        "fingerprint": envelope["fingerprint"],
        "total": str(total),
        "itens": [
            {"item": i, "contratual": str(k), "consumivel": str(v), "total": str(k + v)} for i, k, v in rows
        ],
    }
