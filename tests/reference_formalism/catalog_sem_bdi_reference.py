"""Independent oracle: catalog prices only without BDI (N13, #223 slice C).

Written from the N13 tables of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production
code. Stdlib only; decimal strings in, decimal strings out.
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal
from typing import Any

VERSION = "formalism-catalog-sem-bdi/1"

CATEGORIES = ("material", "diesel", "mao_obra", "equipamentos")

# N13.1: keys that do not exist and are dropped when a persisted canonical is read.
DROPPED_PLANEJAMENTO_KEYS = frozenset({"bdi", "preco_unitario_com_bdi"})
DROPPED_SUBTOTAL_KEYS = frozenset({"com_bdi"})
DROPPED_CANONICAL_KEYS = frozenset({"indiretos_com_bdi"})

OVR_OK = "VAL-PLAN-OVR-ITEM"
OVR_COM_BDI_REFUSED = "VAL-PLAN-OVR-COM-BDI-RECUSADO"


class CatalogError(ValueError):
    """Input outside the N13 contract."""


def _q(value: Decimal, places: int) -> str:
    return str(value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN))


def _pu(raw: dict[str, Any]) -> dict[str, Decimal]:
    unknown = set(raw) - set(CATEGORIES)
    if unknown:
        raise CatalogError(f"unknown category: {sorted(unknown)}")
    return {c: Decimal(str(raw.get(c, "0"))) for c in CATEGORIES}


def catalog_item(pu_raw: dict[str, Any], quantitativo: Any) -> dict[str, Any]:
    """N13.1: the catalog price fields of one item (and nothing "with BDI")."""
    q = Decimal(str(quantitativo))
    if q < 0:
        raise CatalogError("negative quantity")
    pu = _pu(pu_raw)
    total = sum(pu.values(), Decimal(0))
    return {
        "preco_unitario": {**{c: _q(pu[c], 4) for c in CATEGORIES}, "total": _q(total, 4)},
        "subtotal": {"sem_bdi": {**{c: _q(pu[c] * q, 2) for c in CATEGORIES}, "total": _q(total * q, 2)}},
    }


def read_planejamento(persisted: dict[str, Any]) -> dict[str, Any]:
    """N13.1: a persisted planejamento item is read without any "with BDI" key."""
    out = {k: v for k, v in persisted.items() if k not in DROPPED_PLANEJAMENTO_KEYS}
    if isinstance(out.get("subtotal"), dict):
        out["subtotal"] = {k: v for k, v in out["subtotal"].items() if k not in DROPPED_SUBTOTAL_KEYS}
    return out


def read_canonical_keys(keys: list[str]) -> list[str]:
    """N13.1: top-level canonical keys kept on read."""
    return [k for k in keys if k not in DROPPED_CANONICAL_KEYS]


def apply_override(catalog_pu: dict[str, Any], item_override: dict[str, Any]) -> dict[str, Any]:
    """N13.2: effective unit price and validations for one item override."""
    validations: list[dict[str, str]] = []
    if "preco_unitario_com_bdi" in item_override:
        validations.append({"codigo": OVR_COM_BDI_REFUSED, "status": "ERRO"})
    pu = _pu(catalog_pu)
    raw = item_override.get("preco_unitario")
    if isinstance(raw, dict) and any(Decimal(str(v or 0)) != 0 for v in raw.values()):
        pu = _pu(raw)
        validations.append({"codigo": OVR_OK, "status": "INFO"})
    return {"preco_unitario": {c: _q(pu[c], 4) for c in CATEGORIES}, "validacoes": validations}


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "catalog_item":
        return catalog_item(case["preco_unitario"], case["quantitativo"])
    if kind == "read_planejamento":
        return read_planejamento(case["persisted"])
    if kind == "read_canonical_keys":
        return read_canonical_keys(case["keys"])
    if kind == "apply_override":
        return apply_override(case["catalog_pu"], case["override"])
    raise CatalogError(f"unknown case kind: {kind}")
