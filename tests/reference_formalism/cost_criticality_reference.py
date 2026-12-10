"""Independent oracle: the exact cost criticality (N21, #228).

Written from the N21 text of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production
code. Stdlib only; exact rationals as canonical strings.
"""

from __future__ import annotations

from fractions import Fraction as F
from typing import Any

VERSION = "formalism-cost-criticality/1"
SCHEMA = "concilium.exact-cost-criticality.v1"
WEIGHTS = {"custo": F(5, 9), "duracao": F(5, 18), "recurso": F(1, 6)}


def _ceil_div(a: int, b: int) -> int:
    return -(-a // b)


def _dimension(values: list[F]) -> list[dict[str, Any]]:
    n = len(values)
    ascending = sorted(values)
    order = sorted(range(n), key=lambda i: (-values[i], i))
    rank = {idx: pos + 1 for pos, idx in enumerate(order)}
    return [
        {"valor": str(v), "rank": rank[i], "percentil": str(F(ascending.index(v), max(n - 1, 1)))}
        for i, v in enumerate(values)
    ]


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    view = case["custo"]
    if view["status"] != "AVALIADO":
        return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": list(view.get("motivos") or [])}
    acts = sorted(view["atividades"], key=lambda a: a["atividade"])
    ids = [a["atividade"] for a in acts]
    total_periods = case["D"]
    dims = {
        "custo": [F(a["participacao"]) for a in acts],
        "duracao": [F(case["timings"].get(i, 0), total_periods) if total_periods else F(0) for i in ids],
        "recurso": [F(1) if i in case["constrangidas"] else F(0) for i in ids],
    }
    scores = [sum(WEIGHTS[d] * dims[d][k] for d in WEIGHTS) for k in range(len(ids))]
    n = len(ids)
    lex = sorted(range(n), key=lambda k: (-scores[k], ids[k]))
    lex_rank = {k: pos + 1 for pos, k in enumerate(lex)}
    per_dim = {d: _dimension(v) for d, v in dims.items()}
    rows = []
    for k, aid in enumerate(ids):
        r = lex_rank[k]
        classe = ("A+" if r <= _ceil_div(n, 5) else "A" if r <= _ceil_div(2 * n, 5)
                  else "B" if r <= _ceil_div(7 * n, 10) else "C")
        rows.append({
            "atividade": aid,
            **{d: per_dim[d][k] for d in WEIGHTS},
            "escore": str(scores[k]),
            "rank_lexicografico": r,
            "classe": classe,
            "pareto_frontier": r <= _ceil_div(n, 5),
        })
    return {
        "schema": SCHEMA,
        "status": "AVALIADO",
        "n_atividades": n,
        "n_pareto_frontier": sum(1 for row in rows if row["pareto_frontier"]),
        "atividades": rows,
    }
