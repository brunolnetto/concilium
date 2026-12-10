"""Independent oracle: the exact BDI memorial (N14, #233).

Written from the N14 tables of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production
code. Stdlib only; exact rationals as canonical strings.
"""

from __future__ import annotations

from fractions import Fraction as F
from typing import Any

VERSION = "formalism-bdi-memorial/1"
SCHEMA = "concilium.exact-bdi-memorial.v1"
CATEGORIES = ("MO", "EQ", "MAT", "COMB", "IND")
GATE_KEYS = {
    "regulatorio": "regulatory_status",
    "bdi_regulatorio": "regulatory_bdi_rate",
    "piso_regulatorio": "regulatory_bdi_floor",
    "lucro": "profitability_status",
    "participacao_lucro_no_preco": "profit_layer_share",
    "margem_minima_lucro": "minimum_profit_margin",
}
AMOUNTS = (("custo", "cost"), ("overhead", "overhead"), ("lucro", "profit"), ("tributos_valor", "tax_total"),
           ("preco", "price"))


def _s(value: F) -> str:
    return str(value)


def _not_evaluated(reasons: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": reasons}


def _incoherent(detail: str) -> dict[str, Any]:
    return _not_evaluated([{"code": "MEMORIAL_INCOERENTE", "detail": detail}])


def memorial(financeiro: dict[str, Any], layers: Any, gates: dict[str, Any]) -> dict[str, Any]:
    """N14.1-N14.3 for one exact result.

    ``financeiro`` is ``{"status": "AVALIADO"}`` or ``{"status": "NAO_AVALIADO", "motivos": [...]}``.
    """
    if financeiro.get("status") != "AVALIADO":
        return _not_evaluated(list(financeiro.get("motivos") or []))
    rates_all = (layers or {}).get("rates") if isinstance(layers, dict) else None
    values_all = (layers or {}).get("by_category") if isinstance(layers, dict) else None
    if not isinstance(rates_all, dict) or not isinstance(values_all, dict) or any(
        c not in rates_all or c not in values_all for c in CATEGORIES
    ):
        return _not_evaluated([{"code": "CAMADAS_AUSENTES", "detail": None}])
    floors = layers.get("bdi_floor_by_category") or {}
    rows: list[dict[str, Any]] = []
    sums = {mine: F(0) for mine, _ in AMOUNTS}
    for c in CATEGORIES:
        r, v = rates_all[c], values_all[c]
        ac, rsg, df, lucro = F(r["ac"]), F(r["rsg"]), F(r["df"]), F(r["l"])
        taxes = {name: F(rate) for name, rate in (r.get("taxes") or {}).items()}
        t = sum(taxes.values(), F(0))
        beta = (1 + ac + rsg) * (1 + df) * (1 + lucro) / (1 - t) - 1
        amounts = {mine: F(v[theirs]) for mine, theirs in AMOUNTS}
        if amounts["preco"] != amounts["custo"] + amounts["overhead"] + amounts["lucro"] + amounts["tributos_valor"]:
            return _incoherent(f"{c}: preco != custo + overhead + lucro + tributos")
        if amounts["preco"] != amounts["custo"] * (1 + beta):
            return _incoherent(f"{c}: preco != custo * (1 + bdi)")
        floor = F(floors[c]) if floors.get(c) is not None else None
        rows.append({
            "categoria": c,
            "ac": _s(ac), "rsg": _s(rsg), "df": _s(df), "l": _s(lucro),
            "tributos": {name: _s(rate) for name, rate in sorted(taxes.items())},
            "tributos_total": _s(t),
            "bdi": _s(beta),
            "piso": None if floor is None else _s(floor),
            "abaixo_do_piso": floor is not None and beta < floor,
            **{mine: _s(amount) for mine, amount in amounts.items()},
        })
        for mine in sums:
            sums[mine] += amounts[mine]
    total_in = layers.get("total") or {}
    for mine, theirs in AMOUNTS:
        if theirs not in total_in or F(total_in[theirs]) != sums[mine]:
            return _incoherent(f"total.{mine} != soma das categorias")
    total = {mine: _s(amount) for mine, amount in sums.items()}
    total["bdi"] = _s(sums["preco"] / sums["custo"] - 1) if sums["custo"] > 0 else None
    return {
        "schema": SCHEMA,
        "status": "AVALIADO",
        "formula": layers.get("formula"),
        "categorias": rows,
        "total": total,
        "gates": {mine: gates.get(theirs) for mine, theirs in GATE_KEYS.items()},
    }


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    return memorial(case["financeiro"], case.get("markup_layers"), case.get("pricing_gates") or {})
