"""Skill 06 (_consolidacao) — Consolidação Financeira exata (#223).

O resultado do projeto é só a evidência exata do P21 (preço, custos, camadas de
markup e gates sobre o ledger P20), aplicada a um ``Resultado`` novo — sem venda,
custo, margem ou semáforo em ponto flutuante.

As análises que dependiam do builder financeiro legado (ponto de equilíbrio,
ponte N1→N4, diagnóstico/backtracking de PE, curva ABC, curva S, cubo analítico,
memorial de BDI) não são calculadas: ficam em ``analises_nao_avaliadas`` com a
issue de reconstrução W4 (#225–#233).

Continuam: a tabela de BDI efetiva e os custos por atividade (``custos_atividades``),
diagnóstico interno que a reconciliação P17 compara com o K exato do P16.
"""

from __future__ import annotations

from typing import Any

from concilium.application.scheduling.exact_financial_document import analise_nao_avaliada
from concilium.application.scheduling.pricing_report_adapter import apply_pricing_report_evidence
from concilium.application.scheduling.skill06_realized_consumer import (
    build_skill06_realized_preview,
)
from concilium.application.skills.base import SkillResult
from concilium.domain.models.canonical import (
    CanonicalModel,
    Resultado,
    ValidacaoItem,
)

from ._skill_helpers import _bdi_resolucao as _mod_b  # ty: ignore[import-not-found]
from ._skill_helpers import _build_custos_atividades  # ty: ignore[import-not-found]

# Análises legadas não avaliadas até a reconstrução exata (campo → chave em ANALISES_W4).
_ANALISES_LEGADAS: dict[str, str] = {
    "ponto_equilibrio": "ponto_equilibrio",
    "bridge_analysis": "ponte_n1_n4",
    "diagnostico_pe": "diagnostico_pe",
    "backtracking_pe": "diagnostico_pe",
    "curva_abc_insumo": "curva_abc",
    "s_curve": "curva_s",
    "cubo_analitico": "cubo_analitico",
    "memorial_calculo_bdi": "memorial_bdi",
}


def _p11_preview(canonical_in: CanonicalModel, inputs: dict[str, Any], validacoes: list) -> tuple[bool, Any]:
    """P11-C is strictly opt-in and fail-closed. Returns (ok, preview)."""
    p11_keys = (
        "p11_financial_reconciliation",
        "p11_scopes_by_activity",
        "p11_bdi_by_category",
        "p11_independent_variable_unit_rate",
    )
    if not any(key in inputs for key in p11_keys):
        return True, None
    if not all(key in inputs for key in p11_keys[:3]):
        validacoes.append(ValidacaoItem(
            codigo="VAL-P11-PROVENANCE", status="ERRO",
            mensagem="P11 preview requires a complete P20 source, Q and BDI mapping.",
        ))
        return False, None
    try:
        return True, build_skill06_realized_preview(
            canonical_in,
            reconciliation=inputs["p11_financial_reconciliation"],
            scopes_by_activity=inputs["p11_scopes_by_activity"],
            bdi_by_category=inputs["p11_bdi_by_category"],
            independent_variable_unit_rate=inputs.get("p11_independent_variable_unit_rate"),
        )
    except (ValueError, TypeError, KeyError) as exc:
        validacoes.append(ValidacaoItem(
            codigo="VAL-P11-PROVENANCE", status="ERRO",
            mensagem=f"P11 preview evidence failed: {exc}",
        ))
        return False, None


def run_consolidacao_financeira(
    canonical_in: CanonicalModel,
    inputs: dict[str, Any],
    perfil: dict[str, Any],
) -> SkillResult:
    validacoes: list[ValidacaoItem] = []

    if not canonical_in.equipes_diretas or not canonical_in.planejamento:
        validacoes.append(
            ValidacaoItem(codigo="VAL-CONSOL-PRE", status="ERRO", mensagem="Equipes e Planejamento necessários.")
        )
        return SkillResult(canonical_in, validacoes)

    ok, preview = _p11_preview(canonical_in, inputs, validacoes)
    if not ok:
        return SkillResult(canonical_in, validacoes)

    frac_locacao = _mod_b._frac_locacao_equipamentos(canonical_in)
    bdi_rates, bdi_tabela, _fonte, _regime, _override = _mod_b._resolve_bdi_full(inputs, validacoes, frac_locacao)
    custos_atividades = _build_custos_atividades(canonical_in, bdi_rates)

    # #223: P21 sobre um Resultado novo — fora do builder legado.
    res = Resultado(metricas_realizadas_p11=preview)
    apply_pricing_report_evidence(res, inputs, validacoes)

    update: dict[str, Any] = {
        "resultado": res,
        "custos_atividades": custos_atividades,
        # Persiste a tabela BDI efetiva (taxas declaradas; não é preço).
        "tabela_bdi_efetiva": bdi_tabela,
        "analises_nao_avaliadas": {campo: analise_nao_avaliada(chave) for campo, chave in _ANALISES_LEGADAS.items()},
    }
    for campo in _ANALISES_LEGADAS:
        update[campo] = [] if campo == "ponto_equilibrio" else None
    novo = canonical_in.model_copy(update=update)
    validacoes.append(
        ValidacaoItem(
            codigo="VAL-CONSOL-OK",
            status="OK",
            mensagem=(
                f"Consolidação concluída. Financeiro exato: {res.financeiro_exato}"
                + (f" ({res.motivo_nao_avaliado})" if res.motivo_nao_avaliado else "")
                + ". Análises legadas não avaliadas até a reconstrução W4."
            ),
        )
    )
    return SkillResult(novo, validacoes)
