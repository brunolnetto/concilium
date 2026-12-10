"""Independent oracle: the exact ABC curve (N15, #230).

Written from the N15 text of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production
code. Stdlib only; exact rationals as canonical strings.
"""

from __future__ import annotations

from fractions import Fraction as F
from typing import Any

VERSION = "formalism-abc-curve/1"
SCHEMA = "concilium.exact-abc-curve.v1"
DIRECT = ("MO", "EQ", "MAT", "COMB")
DEFAULT_A, DEFAULT_B = F(4, 5), F(19, 20)


class AbcError(ValueError):
    """Input outside the N15 contract."""


def _not_evaluated(reasons: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": reasons}


def thresholds(raw: dict[str, Any] | None) -> tuple[F, F]:
    """N15.3: limiares a < b em (0, 1], exatos a partir do texto decimal."""
    a = F(str(raw["a"])) if raw and raw.get("a") is not None else DEFAULT_A
    b = F(str(raw["b"])) if raw and raw.get("b") is not None else DEFAULT_B
    if not (0 < a < b <= 1):
        raise AbcError("invalid thresholds")
    return a, b


def curve(
    financeiro: dict[str, Any],
    postings: Any,
    direct_cost: Any,
    limiares: dict[str, Any] | None = None,
    top_n: int | None = None,
) -> dict[str, Any]:
    a, b = thresholds(limiares)
    if financeiro.get("status") != "AVALIADO":
        return _not_evaluated(list(financeiro.get("motivos") or []))
    if not isinstance(postings, list):
        return _not_evaluated([{"code": "LANCAMENTOS_AUSENTES", "detail": None}])
    values: dict[tuple[str, str], F] = {}
    natures: dict[tuple[str, str], set[str]] = {}
    for p in postings:
        if p["category"] not in DIRECT:
            continue
        key = (p["category"], p["source"])
        values[key] = values.get(key, F(0)) + F(p["amount"])
        natures.setdefault(key, set()).add(p["nature"])
    total = sum(values.values(), F(0))
    if total != F(str(direct_cost)):
        return _not_evaluated([{"code": "ABC_INCOERENTE", "detail": f"{total} != {direct_cost}"}])
    if total == 0:
        return _not_evaluated([{"code": "CUSTO_DIRETO_ZERO", "detail": None}])
    ordered = sorted((k for k, v in values.items() if v != 0), key=lambda k: (-values[k], k))
    items: list[dict[str, Any]] = []
    cumulative = F(0)
    for position, key in enumerate(ordered, start=1):
        share = values[key] / total
        cumulative += share
        klass = "A" if cumulative <= a else ("B" if cumulative <= b else "C")
        items.append({
            "posicao": position,
            "categoria": key[0],
            "source": key[1],
            "naturezas": sorted(natures[key]),
            "valor": str(values[key]),
            "participacao": str(share),
            "acumulada": str(cumulative),
            "classe": klass,
        })
    classes = {
        c: {
            "n": sum(1 for i in items if i["classe"] == c),
            "valor": str(sum((F(i["valor"]) for i in items if i["classe"] == c), F(0))),
        }
        for c in ("A", "B", "C")
    }
    return {
        "schema": SCHEMA,
        "status": "AVALIADO",
        "limiares": {"a": str(a), "b": str(b)},
        "total_direto": str(total),
        "n_itens": len(items),
        "itens": items if top_n is None else items[:top_n],
        "classes": classes,
    }


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    return curve(
        case["financeiro"],
        case.get("postings"),
        case.get("direct_cost"),
        case.get("limiares"),
        case.get("top_n"),
    )
