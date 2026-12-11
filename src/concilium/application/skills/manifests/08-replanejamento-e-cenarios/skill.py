"""Skill 08 — Replanejamento e Cenários, guiada pelos gates P21 exatos (#221).

Decisão do proprietário (2026-12-10): a skill decide só pelos estados dos gates P21
da visão financeira exata (`build_exact_financial_view`):

* visão ``NAO_AVALIADO``      → replanejamento ``NAO_AVALIADO``, com os motivos da visão;
* gates ``PASS``              → replanejamento ``NAO_NECESSARIO``;
* gates ``FAIL``              → replanejamento ``NECESSARIO``, com os motivos dos gates;
* gates ``UNKNOWN``/ausentes  → replanejamento ``NAO_AVALIADO``, com os motivos dos gates.

O motor legado (caminho guloso até VERDE, multiplicadores fixos de sugestão,
alavancas medidas contra a venda legada) foi desligado: ele só existia em termos
de faixas de margem e de ``(P − C)/P``. As alavancas exatas (P23 N31, #263) são
avaliadas sob demanda, fora do pipeline (cada candidato reexecuta 04 → 06): a seção
``sugestoes`` só aponta para a rota ``alavancas-exatas``, sem número;
``replan_suggestions`` e ``plan_space_result`` são limpos para não sobreviverem
valores de uma execução legada. A skill nunca lê
``venda``, ``custo``, ``margem_pct``, ``status_margem`` nem
``resultado_reconciliado``.

A skill sempre roda; o resultado vai para a seção ``replan_exato``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from concilium.application.scheduling.exact_financial_view import (
    AVALIADO,
    build_exact_financial_view,
    reason_lines,
)
from concilium.application.skills.base import SkillResult
from concilium.domain.models.canonical import CanonicalModel, ValidacaoItem

SCHEMA = "concilium.replan-exato.v1"
NECESSARIO = "NECESSARIO"
NAO_NECESSARIO = "NAO_NECESSARIO"
NAO_AVALIADO = "NAO_AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
SOB_DEMANDA = "SOB_DEMANDA"


def decide_replan(view: Mapping[str, Any]) -> dict[str, Any]:
    """Decisão de replanejamento a partir de uma visão financeira exata — função pura."""
    engine = {
        "status": SOB_DEMANDA,
        "reason": (
            "Alavancas exatas avaliadas sob demanda (P23 N31): cada candidato reexecuta as skills 04 → 06 "
            "fora do pipeline; consulte a rota alavancas-exatas."
        ),
        "consulta": "alavancas-exatas",
    }
    if view.get("status") != AVALIADO:
        return {
            "schema": SCHEMA,
            "replanejamento": NAO_AVALIADO,
            "financeiro_exato": view.get("status"),
            "gates": None,
            "motivos": reason_lines(view),
            "sugestoes": engine,
        }
    gates = view.get("gates") or {}
    status = gates.get("status")
    decision = {"PASS": NAO_NECESSARIO, "FAIL": NECESSARIO}.get(status, NAO_AVALIADO)
    motivos = list(gates.get("reasons") or [])
    if decision == NAO_AVALIADO and not motivos:
        motivos = [f"Estado dos gates P21 não conclusivo: {status!r}."]
    return {
        "schema": SCHEMA,
        "replanejamento": decision,
        "financeiro_exato": AVALIADO,
        "gates": {key: gates.get(key) for key in ("status", "regulatory_status", "profitability_status")},
        "profit_layer_share": view.get("profit_layer_share"),
        "minimum_profit_margin": view.get("minimum_profit_margin"),
        "motivos": motivos,
        "sugestoes": engine,
    }


def _validacao(decisao: Mapping[str, Any]) -> ValidacaoItem:
    estado = decisao["replanejamento"]
    if estado == NAO_NECESSARIO:
        return ValidacaoItem(
            codigo="VAL-REPLAN-EXATO", status="OK", mensagem="Gates P21 PASS: replanejamento não necessário."
        )
    detalhe = "; ".join(decisao["motivos"]) or "sem motivo registrado"
    if estado == NECESSARIO:
        gates = decisao["gates"] or {}
        return ValidacaoItem(
            codigo="VAL-REPLAN-EXATO",
            status="AVISO",
            mensagem=(
                "Gates P21 FAIL — replanejamento necessário "
                f"(rentabilidade={gates.get('profitability_status')}, "
                f"piso regulatório={gates.get('regulatory_status')}): {detalhe}"
            ),
        )
    return ValidacaoItem(
        codigo="VAL-REPLAN-EXATO",
        status="AVISO",
        mensagem=f"Replanejamento NAO_AVALIADO — financeiro exato sem decisão: {detalhe}",
    )


def run_replanejamento_e_cenarios(
    canonical_in: CanonicalModel,
    inputs: dict[str, Any],
    perfil: dict[str, Any] | None = None,
) -> SkillResult:
    """Decide se o plano precisa de replanejamento pelos gates P21 exatos."""
    del inputs, perfil  # metas de margem e faixas do perfil não decidem mais nada aqui
    decisao = decide_replan(build_exact_financial_view(canonical_in))
    canonical = canonical_in.model_copy(
        update={"replan_exato": decisao, "replan_suggestions": None, "plan_space_result": None}
    )
    return SkillResult(canonical, [_validacao(decisao)])
