"""Skill 06 (_precificacao) — processamento físico de um item da EAP (P23 N53)."""

from __future__ import annotations

from typing import Any

from ._cpu_fallback import _resolve_cpu_com_fallback, _validar_producao_id_ref  # ty: ignore[import-not-found]
from ._planejamento_entry import (  # ty: ignore[import-not-found]
    _avisar_override_de_preco_ignorado,
    _build_planejamento_entry,
    _resolve_beta_praticabilidade,
    _resolve_produtividade_catalogo,
)


def _process_eap_item(
    item: Any,
    cpu_lookup: dict,
    prod_lookup: dict,
    planejamento_item_overrides: Any,
    plan_out: list,
    erros_eap: list,
    validacoes: list,
    sched_por_item: dict | None = None,
) -> None:
    """N53.2: o item entra se a CPU resolve e a produção referenciada existe; nada de preço decide."""
    _avisar_override_de_preco_ignorado(
        item.item_id,
        planejamento_item_overrides.get(item.item_id) if isinstance(planejamento_item_overrides, dict) else None,
        validacoes,
    )
    cpu = _resolve_cpu_com_fallback(item, cpu_lookup, validacoes, erros_eap)
    if cpu is None or not _validar_producao_id_ref(cpu, prod_lookup, validacoes):
        return
    rho = _resolve_produtividade_catalogo(cpu, prod_lookup, validacoes)
    # ADR-172: β_i só corrige uma produtividade resolvida.
    beta = _resolve_beta_praticabilidade(item.item_id, sched_por_item) if rho > 0 else 1.0
    plan_out.append(_build_planejamento_entry(item, rho, beta))
