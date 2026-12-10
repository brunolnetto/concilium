"""Independent oracle for reading the persisted per-item catalog envelope (P23 N22, #255).

Input case: ``{exato: {status, motivos}, catalog_benchmark, envelope}`` where
``envelope`` is the persisted ``catalog_envelope`` (or null). Stdlib only, written from
the N22 text, not from the production reader. Exact rationals; never GO.
"""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction as F
from typing import Any

VERSION = "formalism-catalog-envelope-items/1"
SCHEMA = "concilium.catalog-envelope.v1"


def _ne(code: str, message: str, detail: Any = None) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": [
        {"code": code, "message": message, "detail": detail}
    ]}


def _bad(detail: str) -> dict[str, Any]:
    return _ne("ENVELOPE_INCOERENTE",
               "O envelope de catálogo por item não fecha com o benchmark de catálogo (N22.2).", detail)


def digest(items: list[dict[str, Any]], total: str) -> str:
    """SHA-256 of the canonical JSON of {schema, activities: [{id, K, V}], total} (N22.1)."""
    doc = {"schema": SCHEMA, "total": total,
           "activities": [{"id": i["item"], "K": i["contratual"], "V": i["consumivel"]} for i in items]}
    return hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    exato = case["exato"]
    if exato["status"] != "AVALIADO":
        return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": exato["motivos"]}
    env = case["envelope"]
    if env is None:
        return _ne("ENVELOPE_AUSENTE", "O resultado não persiste o envelope de catálogo por item (N22.1).")
    if env.get("schema") != SCHEMA:
        return _bad(f"schema {env.get('schema')!r}")
    items = env.get("itens") or []
    if not items:
        return _bad("no items")
    ids = [i["item"] for i in items]
    for ident in ids:
        if not ident or ids.count(ident) > 1:
            return _bad(f"item id {ident!r} empty or repeated")
    for i in items:
        k, v, t = F(i["contratual"]), F(i["consumivel"]), F(i["total"])
        if k < 0 or v < 0:
            return _bad(f"{i['item']}: negative value")
        if k + v != t:
            return _bad(f"{i['item']}: contratual + consumivel != total")
    total = F(env["total"])
    if sum(F(i["total"]) for i in items) != total:
        return _bad("sum of items != total")
    if total != F(case["catalog_benchmark"]):
        return _bad("total != catalog_benchmark")
    norm = [{"item": i["item"], "contratual": str(F(i["contratual"])), "consumivel": str(F(i["consumivel"]))}
            for i in items]
    if env.get("fingerprint") != digest(norm, str(total)):
        return _bad("fingerprint mismatch")
    return {"schema": SCHEMA, "status": "AVALIADO", "fingerprint": env["fingerprint"], "total": str(total),
            "itens": [{"item": i["item"], "contratual": str(F(i["contratual"])),
                       "consumivel": str(F(i["consumivel"])), "total": str(F(i["total"]))} for i in items]}
