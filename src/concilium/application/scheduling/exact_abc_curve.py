"""Exact ABC curve, derived on demand from the exact P20 postings (P23 N15, #230).

Each item is one direct-cost input — the pair (category, source) of the P20 postings
recorded in ``resultado.p20_financial_reconciliation`` — valued by the exact sum of
its postings. Items are ranked by value and classified by their exact cumulative
share of the direct cost. The curve is never persisted and shows no number unless
the exact result is evaluated and the items add up to the recorded direct cost.
"""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from typing import Any

from concilium.application.scheduling.exact_financial_view import AVALIADO, build_exact_financial_view

SCHEMA = "concilium.exact-abc-curve.v1"
EVALUATED = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
DIRECT_CATEGORIES = ("MO", "EQ", "MAT", "COMB")
DEFAULT_THRESHOLD_A = Fraction(4, 5)
DEFAULT_THRESHOLD_B = Fraction(19, 20)


def _map(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _read(source: Any, key: str) -> Any:
    if isinstance(source, Mapping):
        return source.get(key)
    return getattr(source, key, None)


def _reason(code: str, message: str, detail: str | None = None) -> dict[str, Any]:
    return {"code": code, "message": message, "detail": detail}


def _not_evaluated(reasons: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": reasons}


def abc_thresholds(a: Any = None, b: Any = None) -> tuple[Fraction, Fraction]:
    """N15.3: thresholds ``0 < a < b <= 1``, exact from their decimal text (``0.8`` -> 4/5)."""
    ta = DEFAULT_THRESHOLD_A if a is None else Fraction(str(a))
    tb = DEFAULT_THRESHOLD_B if b is None else Fraction(str(b))
    if not (0 < ta < tb <= 1):
        raise ValueError(f"limiares ABC inválidos: exige 0 < a < b <= 1 (a={a}, b={b})")
    return ta, tb


def _items(postings: list[Any]) -> tuple[dict[tuple[str, str], Fraction], dict[tuple[str, str], set[str]]]:
    values: dict[tuple[str, str], Fraction] = {}
    natures: dict[tuple[str, str], set[str]] = {}
    for posting in postings:
        p = _map(posting)
        if p.get("category") not in DIRECT_CATEGORIES:
            continue
        key = (str(p["category"]), str(p["source"]))
        values[key] = values.get(key, Fraction(0)) + Fraction(str(p["amount"]))
        natures.setdefault(key, set()).add(str(p["nature"]))
    return values, natures


def build_exact_abc_curve(
    canonical: Any,
    *,
    threshold_a: Any = None,
    threshold_b: Any = None,
    top_n: int | None = None,
) -> dict[str, Any]:
    """The exact ABC curve of ``canonical`` (model or JSON mapping), N15."""
    a, b = abc_thresholds(threshold_a, threshold_b)
    view = build_exact_financial_view(canonical)
    if view.get("status") != AVALIADO:
        return _not_evaluated([dict(r) for r in view.get("reasons") or []])
    resultado = _read(canonical, "resultado")
    postings = _map(_read(resultado, "p20_financial_reconciliation")).get("postings")
    if not isinstance(postings, list):
        return _not_evaluated([
            _reason("LANCAMENTOS_AUSENTES", "O resultado exato não registra os lançamentos do P20 (N15.1).")
        ])
    try:
        values, natures = _items(postings)
    except (KeyError, ValueError, ZeroDivisionError) as exc:
        return _not_evaluated([_reason("ABC_INCOERENTE", "Lançamento do P20 ilegível (N15.2).", str(exc))])
    total = sum(values.values(), Fraction(0))
    direct_cost = _map(_read(resultado, "pricing_diagnostics")).get("direct_cost")
    if direct_cost is None or total != Fraction(str(direct_cost)):
        return _not_evaluated([
            _reason(
                "ABC_INCOERENTE",
                "A soma dos lançamentos diretos não é o custo direto registrado (N15.2).",
                f"{total} != {direct_cost}",
            )
        ])
    if total == 0:
        return _not_evaluated([_reason("CUSTO_DIRETO_ZERO", "Custo direto zero: não há curva ABC (N15.1).")])
    ordered = sorted((k for k, v in values.items() if v != 0), key=lambda k: (-values[k], k))
    items: list[dict[str, Any]] = []
    cumulative = Fraction(0)
    for position, key in enumerate(ordered, start=1):
        share = values[key] / total
        cumulative += share
        items.append({
            "posicao": position,
            "categoria": key[0],
            "source": key[1],
            "naturezas": sorted(natures[key]),
            "valor": str(values[key]),
            "participacao": str(share),
            "acumulada": str(cumulative),
            "classe": "A" if cumulative <= a else ("B" if cumulative <= b else "C"),
        })
    classes = {
        c: {
            "n": sum(1 for i in items if i["classe"] == c),
            "valor": str(sum((Fraction(i["valor"]) for i in items if i["classe"] == c), Fraction(0))),
        }
        for c in ("A", "B", "C")
    }
    return {
        "schema": SCHEMA,
        "status": EVALUATED,
        "limiares": {"a": str(a), "b": str(b)},
        "total_direto": str(total),
        "n_itens": len(items),
        "itens": items if top_n is None else items[:top_n],
        "classes": classes,
    }


__all__ = ["SCHEMA", "abc_thresholds", "build_exact_abc_curve"]
