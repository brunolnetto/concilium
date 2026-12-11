from __future__ import annotations

from typing import Any

from concilium.application.scheduling.exact_financial_view import build_exact_financial_view


def deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def build_summary(canonical: Any) -> dict[str, Any]:
    """Run/version summary: the exact financial view (#222/#223).

    ``financeiro_exato`` is the one exact financial view
    (:mod:`concilium.application.scheduling.exact_financial_view`); the legacy
    float keys (``preco_venda_total``, ``custo_total``, ``resultado_bruto``,
    ``margem_pct``, ``status_margem``) no longer exist. The break-even counters
    (``pe_deficit_items``/``pe_alerta_items``) came from the legacy break-even
    analytic; ``ponto_equilibrio`` is now the exact per-item break-even (P23 N24,
    #257) with its gap decomposition and backtracking (N25/N26). The run's
    certificate is not copied here: it is re-fingerprinted on every read and
    lives at ``run["formalism_certificate"]``.
    """
    if canonical is None:
        return {}
    from concilium.application.scheduling.exact_break_even import build_exact_break_even

    return {
        "financeiro_exato": build_exact_financial_view(canonical),
        # #257 (P23 N24): ponto de equilíbrio por item exato, derivado sob demanda.
        "ponto_equilibrio": build_exact_break_even(canonical),
    }
