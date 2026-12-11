"""Skill 05 — Equipes e Alocação (parte extraída de skill.py).

Instâncias de recurso e mapa de utilização (ADR-077).
"""

from __future__ import annotations

from typing import Any

from concilium.domain.models.canonical import (
    RecursoContrato,
    ValidacaoItem,
)

from ._resource_instance_build import (  # ty: ignore[import-not-found]
    _build_instancias_recurso,
)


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
    """ADR-077/085: mapa instancial de utilização (físico).

    #234: o custo instancial composicional (ADR-085), a partição causal (ADR-083) e o teto de
    benchmark saíram; o custo do pool é o exato (P23 N19).
    """
    instancias_recurso: list = []
    composicao_equipes_atividade: list = []
    resumo_utilizacao_contratos: list = []
    if not (contratos_recurso and rcpsp_spec):
        return instancias_recurso, composicao_equipes_atividade, resumo_utilizacao_contratos

    instancias_recurso, composicao_equipes_atividade, resumo_utilizacao_contratos = _build_instancias_recurso(
        contratos_recurso, rcpsp_spec, cron_lookup, validacoes
    )
    _validar_instancia_recurso_ok(instancias_recurso, resumo_utilizacao_contratos, validacoes)

    return instancias_recurso, composicao_equipes_atividade, resumo_utilizacao_contratos
