"""Skill 05 — Equipes e Alocação (Consolidado).

Consolida:
1. Dimensionamento de Equipes
2. Derivação de Requisitos
3. Alocação de Recursos
4. Validação de Compartilhamento

Objetivo: Reduzir fragmentação e garantir consistência atômica entre dimensionamento e alocação.
"""

from __future__ import annotations

from typing import Any

from concilium.application.scheduling.rcpsp_precedence import parse_rcpsp_precedence
from concilium.application.skills.base import SkillResult
from concilium.domain.models.canonical import (
    CanonicalModel,
    ConflitoPico,
    RecursoContrato,
    ValidacaoItem,
)
from concilium.infrastructure.repositories.insumo import RepositorioInsumo

# --- Utils de Dimensionamento (da Skill 05) ---
# Import helper modules for test compatibility
from . import _skill_helpers  # ty: ignore[import-not-found]
from ._skill_helpers import (  # ty: ignore[import-not-found]
    _build_alocacoes_pool,
    _build_dimensionamento,
    _build_pool_setup,
    _build_requisitos_e_tipos,
    _processar_instancias_recurso,
    _processar_pool_contratos,
    _RepoCtx,
    _resolve_rcpsp_spec,
    enriquecer_composicao_por_tipo,
)
from ._skill_helpers._custo_exato_p16 import (  # ty: ignore[import-not-found]
    resumo_alinhado_a_testemunha_p16,  # noqa: F401  (re-exported for the instance builder and tests)
)

_mod_instancias = _skill_helpers.instancias
_mod_pool = _skill_helpers.pool

_mod_a = None  # No longer used in new structure, kept for compatibility
_mod_b = None  # No longer used in new structure, kept for compatibility
_mod_pre = None  # No longer used in new structure, kept for compatibility


def run_equipes_e_alocacao(
    canonical_in: CanonicalModel,
    inputs: dict[str, Any],
    catalogo: dict[str, Any],
) -> SkillResult:
    """Consolida dimensionamento, requisitos e alocação de equipes diretas."""
    validacoes: list[ValidacaoItem] = []
    repo = RepositorioInsumo(catalogo)
    data_base = canonical_in.projeto.data_base_orcamento
    overrides = inputs.get("insumos_override") if isinstance(inputs.get("insumos_override"), dict) else None
    jurisdicao_id = inputs.get("jurisdicao_id")
    ctx = _RepoCtx(repo, jurisdicao_id, overrides, data_base)

    equipes = _build_dimensionamento(canonical_in, inputs, catalogo, ctx, validacoes)

    # #234 (P23 N49): a reconciliação ADR-107 (custo_total ← planejamento) saiu com o dinheiro das equipes.

    cron_lookup, cpu_lookup, prod_lookup = _build_pool_setup(canonical_in, catalogo)

    # ADR-071/073: Pool Contract Model + Perpetuation Chains
    contratos_recurso: list[RecursoContrato] = []
    cadeias_perpetuacao: list = []
    rcpsp_spec, rcpsp_derivado = _resolve_rcpsp_spec(inputs, canonical_in, catalogo, validacoes)
    if rcpsp_spec:
        try:
            parse_rcpsp_precedence(rcpsp_spec.get("precedence"))
        except ValueError as exc:
            # Never build pool contracts on a DAG different from the declared one.
            validacoes.append(ValidacaoItem(codigo="VAL-RCPSP-PRECEDENCE", status="ERRO", mensagem=str(exc)))
            rcpsp_spec = None
    if rcpsp_spec:
        contratos_recurso, cadeias_perpetuacao = _processar_pool_contratos(
            equipes,
            rcpsp_spec,
            rcpsp_derivado,
            cron_lookup,
            validacoes,
        )
        # ADR-159: popula composicao_funcoes_mo/composicao_equipamentos_eq (ADR-156/157)
        # em cada RecursoContrato — puramente descritivo, não altera nenhum custo.
        enriquecer_composicao_por_tipo(contratos_recurso, canonical_in.eap, cron_lookup, cpu_lookup, prod_lookup)

    # ADR-077: mapa instancial de utilização — executado quando há pool contracts
    instancias_recurso, composicao_equipes_atividade, resumo_utilizacao_contratos = _processar_instancias_recurso(
        contratos_recurso,
        rcpsp_spec,
        cron_lookup,
        validacoes,
    )

    requisitos, tipos = _build_requisitos_e_tipos(equipes, canonical_in, cron_lookup, validacoes)
    alocacoes, pool_dict = _build_alocacoes_pool(requisitos, canonical_in, tipos)
    conflitos: list[ConflitoPico] = []
    validacoes.append(
        ValidacaoItem(
            codigo="VAL-EQP-ALOC",
            status="OK",
            mensagem=f"Equipes ({len(equipes)}) e Alocações ({len(alocacoes)}) processadas.",
        )
    )
    novo = canonical_in.model_copy(
        update={
            "equipes_diretas": equipes,
            "contratos_recurso": contratos_recurso,
            "cadeias_perpetuacao": cadeias_perpetuacao,
            "instancias_recurso": instancias_recurso,
            "composicao_equipes_atividade": composicao_equipes_atividade,
            "resumo_utilizacao_contratos": resumo_utilizacao_contratos,
            "tipos_recurso": list(tipos.values()),
            "recurso_pool": list(pool_dict.values()),
            "requisitos": requisitos,
            "alocacoes": alocacoes,
            "conflitos_pico": conflitos,
        }
    )
    return SkillResult(novo, validacoes)
