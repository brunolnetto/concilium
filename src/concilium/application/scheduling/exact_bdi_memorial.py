"""Exact BDI memorial, derived on demand from the exact result (P23 N14, #233).

The memorial explains the exact price: the declared layer rates of each cost
category, the BDI they produce by the TCU formula (Acórdão 2622/2013) and the
ledger amounts recorded by the P21 adapter. It is never persisted: every reader
derives it from ``resultado.markup_layers`` and ``resultado.pricing_gates``, so it
cannot go stale. It shows no number unless the exact result is evaluated and the
recorded amounts reproduce the price.
"""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from typing import Any

from concilium.application.scheduling.exact_financial_view import (
    AVALIADO,
    CATEGORIES,
    build_exact_financial_view,
    display_float,
)

SCHEMA = "concilium.exact-bdi-memorial.v1"
EVALUATED = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"

# memorial key -> pricing_gates key (copied verbatim, never re-evaluated: N14.3)
_GATE_KEYS = {
    "regulatorio": "regulatory_status",
    "bdi_regulatorio": "regulatory_bdi_rate",
    "piso_regulatorio": "regulatory_bdi_floor",
    "lucro": "profitability_status",
    "participacao_lucro_no_preco": "profit_layer_share",
    "margem_minima_lucro": "minimum_profit_margin",
}
# memorial key -> markup_layers amount key
_AMOUNTS = (
    ("custo", "cost"),
    ("overhead", "overhead"),
    ("lucro", "profit"),
    ("tributos_valor", "tax_total"),
    ("preco", "price"),
)


class _Incoherent(ValueError):
    pass


def _map(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _read(source: Any, key: str) -> Any:
    if isinstance(source, Mapping):
        return source.get(key)
    return getattr(source, key, None)


def _not_evaluated(reasons: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": reasons}


def _reason(code: str, message: str, detail: str | None = None) -> dict[str, Any]:
    return {"code": code, "message": message, "detail": detail}


def _beta(rates: Mapping[str, Any]) -> tuple[Fraction, dict[str, Fraction]]:
    ac, rsg, df, profit = (Fraction(str(rates[key])) for key in ("ac", "rsg", "df", "l"))
    taxes = {str(name): Fraction(str(rate)) for name, rate in _map(rates.get("taxes")).items()}
    tax_total = sum(taxes.values(), Fraction(0))
    if tax_total >= 1:
        raise _Incoherent("tributos sobre o preço >= 100%")
    return (1 + ac + rsg) * (1 + df) * (1 + profit) / (1 - tax_total) - 1, taxes


def _category_row(category: str, rates: Mapping[str, Any], values: Mapping[str, Any], floor: Any) -> dict[str, Any]:
    beta, taxes = _beta(rates)
    amounts = {mine: Fraction(str(values[theirs])) for mine, theirs in _AMOUNTS}
    if amounts["preco"] != amounts["custo"] + amounts["overhead"] + amounts["lucro"] + amounts["tributos_valor"]:
        raise _Incoherent(f"{category}: preco != custo + overhead + lucro + tributos")
    if amounts["preco"] != amounts["custo"] * (1 + beta):
        raise _Incoherent(f"{category}: preco != custo * (1 + bdi)")
    piso = Fraction(str(floor)) if floor is not None else None
    return {
        "categoria": category,
        "ac": str(Fraction(str(rates["ac"]))),
        "rsg": str(Fraction(str(rates["rsg"]))),
        "df": str(Fraction(str(rates["df"]))),
        "l": str(Fraction(str(rates["l"]))),
        "tributos": {name: str(rate) for name, rate in sorted(taxes.items())},
        "tributos_total": str(sum(taxes.values(), Fraction(0))),
        "bdi": str(beta),
        "piso": None if piso is None else str(piso),
        "abaixo_do_piso": piso is not None and beta < piso,
        **{mine: str(amount) for mine, amount in amounts.items()},
    }


def _memorial_from_layers(layers: Mapping[str, Any], gates: Mapping[str, Any]) -> dict[str, Any]:
    rates_all, values_all = _map(layers.get("rates")), _map(layers.get("by_category"))
    if any(c not in rates_all or c not in values_all for c in CATEGORIES):
        return _not_evaluated([
            _reason(
                "CAMADAS_AUSENTES",
                "O resultado exato não registra as camadas de markup de todas as categorias (N14.1).",
            )
        ])
    floors = _map(layers.get("bdi_floor_by_category"))
    try:
        rows = [
            _category_row(c, _map(rates_all[c]), _map(values_all[c]), floors.get(c)) for c in CATEGORIES
        ]
        sums = {mine: sum((Fraction(row[mine]) for row in rows), Fraction(0)) for mine, _ in _AMOUNTS}
        total_in = _map(layers.get("total"))
        for mine, theirs in _AMOUNTS:
            if total_in.get(theirs) is None or Fraction(str(total_in[theirs])) != sums[mine]:
                raise _Incoherent(f"total.{mine} != soma das categorias")
    except (_Incoherent, KeyError, ValueError, ZeroDivisionError) as exc:
        return _not_evaluated([
            _reason(
                "MEMORIAL_INCOERENTE",
                "Os valores registrados não reproduzem o preço pelas camadas declaradas (N14.2).",
                str(exc),
            )
        ])
    total: dict[str, Any] = {mine: str(amount) for mine, amount in sums.items()}
    total["bdi"] = str(sums["preco"] / sums["custo"] - 1) if sums["custo"] > 0 else None
    return {
        "schema": SCHEMA,
        "status": EVALUATED,
        "formula": layers.get("formula"),
        "categorias": rows,
        "total": total,
        "gates": {mine: gates.get(theirs) for mine, theirs in _GATE_KEYS.items()},
    }


def build_exact_bdi_memorial(canonical: Any) -> dict[str, Any]:
    """The exact BDI memorial of ``canonical`` (model or JSON mapping), N14."""
    view = build_exact_financial_view(canonical)
    if view.get("status") != AVALIADO:
        return _not_evaluated([dict(r) for r in view.get("reasons") or []])
    resultado = _read(canonical, "resultado")
    return _memorial_from_layers(_map(_read(resultado, "markup_layers")), _map(_read(resultado, "pricing_gates")))


def display(value: Any) -> float | None:
    """Display approximation of one memorial rational (presentation edge only)."""
    return display_float(value)


__all__ = ["SCHEMA", "build_exact_bdi_memorial", "display"]
