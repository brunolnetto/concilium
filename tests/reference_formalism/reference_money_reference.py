"""Independent oracle for P23 N51 (#234): benchmark references without float money.

Written from the clause text only; stdlib only, nothing imported from ``concilium``.
"""

from __future__ import annotations

import copy
from typing import Any

VERSION = "formalism-reference-money/1"
TOTALS = ("custo_direto", "custo_indireto", "custo_total", "preco_venda")  # N51.1 / D7
RESULTADO_KEEP = frozenset({"benchmark_confronto_referencia", "makespan_weeks"})
INDIRETO_DROP = frozenset({"custo_fixo_mensal_total", "custo_fixo_total", "equipamentos_mensal_total",
                           "verbas_mensal_total"})
MAO_OBRA_DROP = frozenset({"salario_base", "custo_unitario"})
DETALHAMENTO_DROP = {"equipamentos": frozenset({"custo_km", "subtotal"}),
                     "pessoal": frozenset({"custo_por_pessoa", "subtotal"}),
                     "verbas": frozenset({"subtotal"})}
VERBA_ITEM_DROP = frozenset({"preco_unitario", "subtotal"})
PLANEJAMENTO_DROP = frozenset({"preco_unitario", "subtotal"})
GOLDEN_AUDIT_DROP = frozenset({"clarificacao_precos", "derivacao_numerica", "invariantes"})


class ReferenceMoneyError(ValueError):
    """Input outside the N51 contract."""


def _without(record: dict[str, Any], keys: frozenset[str]) -> dict[str, Any]:
    return {k: v for k, v in record.items() if k not in keys}


def strip(reference: dict[str, Any]) -> dict[str, Any]:
    """N51.1: the reference with every listed money path removed; everything else as it was."""
    if not isinstance(reference, dict):
        raise ReferenceMoneyError("a reference must be a JSON object")
    out = copy.deepcopy(reference)
    spec = out.get("spec")
    if isinstance(spec, dict):
        spec.pop("bdi", None)
        indiretos = []
        for ind in spec.get("indiretos") or []:
            ind = _without(ind, INDIRETO_DROP)
            if "mao_obra" in ind:
                ind["mao_obra"] = [_without(m, MAO_OBRA_DROP) for m in ind["mao_obra"]]
            det = ind.get("detalhamento")
            if isinstance(det, dict):
                for section, keys in DETALHAMENTO_DROP.items():
                    if isinstance(det.get(section), dict):
                        det[section] = _without(det[section], keys)
                verbas = det.get("verbas")
                if isinstance(verbas, dict) and "itens" in verbas:
                    verbas["itens"] = [_without(i, VERBA_ITEM_DROP) for i in verbas["itens"]]
            indiretos.append(ind)
        if "indiretos" in spec:
            spec["indiretos"] = indiretos
    if isinstance(out.get("resultado"), dict):
        out["resultado"] = {k: v for k, v in out["resultado"].items() if k in RESULTADO_KEEP}
    if isinstance(out.get("planejamento"), list):
        out["planejamento"] = [_without(p, PLANEJAMENTO_DROP) for p in out["planejamento"]]
    if isinstance(out.get("indiretos"), list):
        out["indiretos"] = [_without(i, frozenset({"custo_total"})) for i in out["indiretos"]]
    if isinstance(out.get("$golden_audit"), dict):
        out["$golden_audit"] = _without(out["$golden_audit"], GOLDEN_AUDIT_DROP)
    return out


def projection(reference: dict[str, Any]) -> dict[str, Any] | None:
    """N51.3: the four external totals, or no projection."""
    totals = (reference.get("resultado") or {}).get("benchmark_confronto_referencia")
    if not isinstance(totals, dict):
        return None
    return {k: totals.get(k) for k in TOTALS}


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def resultado_pairs(resultado: dict[str, Any] | None) -> list[list[Any]]:
    """N51.4: (field, reference value) for price and total cost; a missing value is None, never 0."""
    totals = (resultado or {}).get("benchmark_confronto_referencia")
    totals = totals if isinstance(totals, dict) else {}
    return [["venda", _number(totals.get("preco_venda"))], ["custo", _number(totals.get("custo_total"))]]


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "strip":
        return strip(case["reference"])
    if kind == "projection":
        return projection(case["reference"])
    if kind == "resultado_pairs":
        return resultado_pairs(case["resultado"])
    raise ReferenceMoneyError(f"unknown case kind {kind!r}")
