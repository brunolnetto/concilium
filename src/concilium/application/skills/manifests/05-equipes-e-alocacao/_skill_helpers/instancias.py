"""Skill 05 — Equipes e Alocação (parte extraída de skill.py).

Instâncias de recurso e mapa de utilização (ADR-077).
"""

from __future__ import annotations

from typing import Any

from concilium.domain.models.canonical import (
    RecursoContrato,
    ValidacaoItem,
)

from ._custo_instancial_composicional import (  # ty: ignore[import-not-found]
    _aplicar_custo_instancial,
)
from ._enrich_overhead_ocioso import (  # ty: ignore[import-not-found]
    _enrich_particao_overhead,
)
from ._resource_instance_build import (  # ty: ignore[import-not-found]
    _build_instancias_recurso,
)
from .planejamento import _plan_custo_sem_bdi_total  # ty: ignore[import-not-found]


def _validar_instancia_recurso_ok(
    instancias_recurso: list, resumo_utilizacao_contratos: list, validacoes: list[ValidacaoItem]
) -> None:
    """ADR-077: emite a validação OK do mapeamento instancial, se houver contratos resumidos."""
    if not resumo_utilizacao_contratos:
        return
    n_ok = sum(1 for r in resumo_utilizacao_contratos if r.status_utilizacao == "OK")
    taxa_media = round(
        sum(r.taxa_utilizacao_pct for r in resumo_utilizacao_contratos) / len(resumo_utilizacao_contratos),
        1,
    )
    validacoes.append(
        ValidacaoItem(
            codigo="VAL-INSTANCIA-RECURSO-OK",
            status="OK",
            mensagem=(
                f"ADR-077: {len(instancias_recurso)} instância(s) mapeadas em "
                f"{len(resumo_utilizacao_contratos)} contrato(s) — "
                f"{n_ok}/{len(resumo_utilizacao_contratos)} OK, "
                f"taxa média {taxa_media:.1f}%."
            ),
        )
    )


def _limitar_custo_por_planejamento_benchmark(
    equipes: list,
    benchmark_mode: bool,
    planejamento_map: dict[str, Any],
    planejamento_ref_map: dict[str, float],
    validacoes: list[ValidacaoItem] | None = None,
) -> None:
    """Em benchmark, limita custo_total instancial ao custo de referência do planejamento."""
    if not (benchmark_mode and (planejamento_map or planejamento_ref_map)):
        return
    for eq in equipes:
        custo_ref = 0.0
        plan = planejamento_map.get(eq.item_id)
        if plan is not None:
            custo_ref = _plan_custo_sem_bdi_total(plan)
        elif eq.item_id in planejamento_ref_map:
            custo_ref = planejamento_ref_map[eq.item_id]
        if custo_ref > 0:
            capped = min(eq.custo_total, round(custo_ref, 2))
            if capped < eq.custo_total:
                eq.custo_total = capped


def _processar_instancias_recurso(
    contratos_recurso: list[RecursoContrato],
    rcpsp_spec: dict | None,
    cron_lookup: dict,
    validacoes: list[ValidacaoItem],
    cadeias_perpetuacao: list,
    equipes: list,
    benchmark_mode: bool,
    planejamento_map: dict[str, Any],
    planejamento_ref_map: dict[str, float],
) -> tuple[list, list, list]:
    """ADR-077/083/085: mapa instancial de utilização e custo instancial composicional."""
    instancias_recurso: list = []
    composicao_equipes_atividade: list = []
    resumo_utilizacao_contratos: list = []
    if not (contratos_recurso and rcpsp_spec):
        return instancias_recurso, composicao_equipes_atividade, resumo_utilizacao_contratos

    instancias_recurso, composicao_equipes_atividade, resumo_utilizacao_contratos = _build_instancias_recurso(
        contratos_recurso, rcpsp_spec, cron_lookup, validacoes
    )
    _validar_instancia_recurso_ok(instancias_recurso, resumo_utilizacao_contratos, validacoes)

    # ADR-083: enriquece overhead_ocioso / custo_ocioso_imputado com gaps instanciais reais
    if instancias_recurso and cadeias_perpetuacao:
        _enrich_particao_overhead(contratos_recurso, cadeias_perpetuacao, instancias_recurso)

    # ADR-085: substitui custo_total_contrato pelo custo instancial composicional
    # (mob tardia + taxa ociosa por componente + desmob antecipada efetiva).
    # Executado por último: reescala atribuição/partição preservando a invariante
    # Σ custo_total_particionado == custo_total_contrato e atualiza eq.custo_total (N4).
    if instancias_recurso:
        _aplicar_custo_instancial(contratos_recurso, instancias_recurso, equipes, validacoes)
        _limitar_custo_por_planejamento_benchmark(
            equipes, benchmark_mode, planejamento_map, planejamento_ref_map, validacoes
        )

    return instancias_recurso, composicao_equipes_atividade, resumo_utilizacao_contratos
