"""Skill 06 (_precificacao) — registro físico do planejamento (P23 N53, #234).

Grava, por item da EAP, só o registro físico: item, CPU, quantitativo, a produtividade
catalogada ρ_i e a praticabilidade β_i. O preço unitário de catálogo em ponto flutuante
(material, diesel, mão de obra, equipamentos, subtotal sem BDI) saiu: o custo de catálogo
por item é só o envelope exato do P21 (N22). A resolução de preço de insumo, de diesel e
de encargos saiu junto, e o BDI em float já tinha saído em #234 (P23 N44).
"""

from __future__ import annotations

from typing import Any

from concilium.application.skills.base import SkillResult
from concilium.domain.models.canonical import CanonicalModel, Planejamento, ValidacaoItem

from ._skill_helpers import (  # ty: ignore[import-not-found]
    _build_lookups,
    _build_sched_por_item,
    _process_eap_item,
)


def run_precificacao_unitaria(
    canonical_in: CanonicalModel,
    inputs: dict[str, Any],
    catalogo: dict[str, Any],
    perfil: dict[str, Any],
    catalog_session: object | None = None,  # ADR-100; sem uso desde N53
) -> SkillResult:
    """Popula a seção física `planejamento` do canônico."""
    validacoes: list[ValidacaoItem] = []

    if not canonical_in.eap:
        validacoes.append(ValidacaoItem(codigo="VAL-PLAN-PRECONDICAO", status="ERRO", mensagem="EAP vazia"))
        return SkillResult(canonical_in, validacoes)

    cpu_lookup, prod_lookup = _build_lookups(catalogo)
    overrides = inputs.get("planejamento_item_overrides", {})
    # ADR-172: cronograma já construído (06 depende de 05, que depende de 04).
    sched_por_item = _build_sched_por_item(canonical_in)

    plan_out: list[Planejamento] = []
    erros_eap: list[str] = []
    for item in canonical_in.eap:
        _process_eap_item(item, cpu_lookup, prod_lookup, overrides, plan_out, erros_eap, validacoes, sched_por_item)

    if erros_eap:
        validacoes.append(
            ValidacaoItem(codigo="VAL-EAP-01", status="ERRO", mensagem=f"CPUs não encontradas: {', '.join(erros_eap)}")
        )

    novo = canonical_in.model_copy(update={"planejamento": plan_out})
    return SkillResult(novo, validacoes)
