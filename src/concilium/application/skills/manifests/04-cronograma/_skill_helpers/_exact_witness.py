"""Testemunha exata da taxa por frente do cronograma (P23 N25.1, #258).

O cronograma calcula em ponto flutuante, mas a taxa física horária por frente F(1) que
ele usa é sempre um decimal declarado: a ``producao_horaria`` do catálogo (taxa por frente
assumida) ou a derivação do grafo de elementos arredondada a 6 casas (ADR-130). Esse
decimal é a testemunha exata. Com grafo de fluxo, F(1) é uma razão de fluxos máximos
calculada em float, e sem testemunha exata; com produtividade de fallback, não há taxa
declarada. Nos dois casos a testemunha é nula, nunca uma estimativa.
"""

from __future__ import annotations

from fractions import Fraction
from math import isfinite
from typing import Any


def _decimal(value: object) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not isfinite(value) or value <= 0:
        return None
    return str(Fraction(str(value)))


def per_front_rate_witness(cpu: dict[str, Any] | None, producao_lookup: dict[str, dict]) -> str | None:
    """Exact per-front hourly rate F(1) the schedule used for this CPU, or ``None``."""
    from ._calendario import _resolve_productivity  # ty: ignore[import-not-found]

    if not isinstance(cpu, dict):
        return None
    prod_item = producao_lookup.get(str(cpu.get("producao_id_ref") or ""))
    graph = (prod_item or {}).get("grafo_sinergia")
    if graph:
        if isinstance(graph, dict) and graph.get("arestas_fluxo"):
            return None  # GRAFO_FLUXO: F(m) é razão de fluxos em float (sem testemunha exata)
        from concilium.domain.services.sinergia_equipe import (
            construir_producao_catalogo_para_sinergia,
            derivar_producao_horaria,
        )

        typed = construir_producao_catalogo_para_sinergia(prod_item or {})
        if typed is None or typed.grafo_sinergia is None:
            return None
        derived = derivar_producao_horaria(typed.grafo_sinergia, typed.composicao_padrao_equipe)
        return _decimal(derived.producao_horaria_derivada)
    rate, is_fallback = _resolve_productivity(cpu, producao_lookup, [])
    return None if is_fallback else _decimal(rate)


def attach_per_front_rate_witness(
    canonical_in: Any, activities: list, cpu_lookup: dict[str, dict], producao_lookup: dict[str, dict]
) -> list:
    """Copies of the scheduled activities with ``produtividade_por_frente_exata`` set."""
    cpu_by_item = {item.item_id: cpu_lookup.get(item.cpu_id) for item in canonical_in.eap or []}
    out = []
    for sa in activities:
        witness = per_front_rate_witness(cpu_by_item.get(sa.activity_id), producao_lookup)
        out.append(sa.model_copy(update={"produtividade_por_frente_exata": witness}))
    return out
