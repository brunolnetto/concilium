"""Exact EF vectors for campaign tests (#221 slice 2b).

The campaign EF space is decided by the exact financial view: P21 gates, the exact
profit-layer share and price, and the exact cost/catalog ratio. Tests describe a
scenario by those numbers; ``share=None`` builds a vector that was not evaluated.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from concilium.domain.models.campaign.campaign import VetorEspacoEF


def _q(value: Any) -> Fraction:
    return value if isinstance(value, Fraction) else Fraction(str(value))


def exact_ef(
    share: Any = "57/424",
    *,
    price: Any = "159/5",
    gates: str | None = "PASS",
    ratio: Any = "19/20",
    fidelidade: bool | None = None,
    **extra: Any,
) -> VetorEspacoEF:
    """Evaluated exact EF vector; ``share=None`` → NAO_AVALIADO with a reason and no numbers."""
    if share is None:
        return VetorEspacoEF(
            motivos=["Visão financeira exata não avaliada (teste)."], fidelidade_gates=fidelidade, **extra
        )
    share_q, price_q = _q(share), _q(price)
    ratio_q = _q(ratio) if ratio is not None else None
    return VetorEspacoEF(
        financeiro_exato="AVALIADO",
        gates_p21=gates,
        motivos=[] if gates == "PASS" else [f"gates {gates}"],
        exato={
            "price": str(price_q),
            "profit_layer_share": str(share_q),
            "cost_ratio_vs_catalog": str(ratio_q) if ratio_q is not None else None,
        },
        preco_venda=float(price_q),
        profit_layer_share=float(share_q),
        cost_ratio_vs_catalog=float(ratio_q) if ratio_q is not None else None,
        fidelidade_gates=fidelidade,
        **extra,
    )
