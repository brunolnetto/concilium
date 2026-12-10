"""Skill 07 — Diagnóstico de Criticidade (Consolidado).

Consolida:
1. Criticidade de Prazo (antiga 08) — física: duração do projeto e caminho crítico.
2. Criticidade de Custo e Recursos (antiga 09) — sobre o custo exato por atividade
   (P23 N20/N21, #228); nenhum custo de equipe legado é lido. Sem custo exato, a
   criticidade de custo é ``NOT_EVALUATED`` com os motivos, sem classe alguma.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from concilium.application.skills.base import SkillResult
from concilium.domain.models.canonical import (
    CanonicalModel,
    CostCriticalityResult,
    CriticidadeProfile,
    DimensaoCriticidade,
    ValidacaoItem,
)


def _periodo_to_ordinal(p):
    if "W" in p:
        y, w = p.split("-W")
        return int(y) * 53 + int(w)
    y, m = p.split("-")
    return int(y) * 12 + int(m)


def _build_timings(scheduled_activities: list) -> dict:
    timings: dict = {}
    for sa in scheduled_activities:
        meses = sorted([p for p, d in sa.distribuicao_semanal.items() if d.qtd_executada > 0])
        if meses:
            start_m = _periodo_to_ordinal(meses[0])
            end_m = _periodo_to_ordinal(meses[-1])
            timings[sa.activity_id] = {
                "start": meses[0],
                "end": meses[-1],
                "start_m": start_m,
                "end_m": end_m,
                "duration": end_m - start_m + 1,
            }
    return timings


def _analyze_schedule_timings(scheduled_activities: list) -> tuple:
    timings = _build_timings(scheduled_activities)
    proj_end_m = max((t["end_m"] for t in timings.values()), default=0)
    proj_start_m = min((t["start_m"] for t in timings.values()), default=0)
    proj_dur = proj_end_m - proj_start_m + 1 if timings else 1
    critical_set = {aid for aid, t in timings.items() if t["end_m"] == proj_end_m}
    return timings, proj_end_m, proj_start_m, proj_dur, critical_set


def _build_atvs_crit_recurso(alocacoes: list) -> set:
    return {a.atividade_id for a in alocacoes if a.criticidade_recurso == "CONSTRANGIDO"}


def _dimensao(d: dict[str, Any]) -> DimensaoCriticidade:
    return DimensaoCriticidade(
        valor_raw=float(Fraction(d["valor"])),
        rank=int(d["rank"]),
        percentil=round(float(Fraction(d["percentil"])), 4),
        valor_exato=d["valor"],
    )


def _build_cost_criticality_report(
    canonical_in: CanonicalModel, timings: dict, proj_dur: int
) -> CostCriticalityResult:
    """Criticidade de custo exata (P23 N21, #228).

    Custo = participação exata da atividade no custo por atividade (N20); duração e
    recurso são físicos. Sem a visão exata, ``NOT_EVALUATED`` sem classe alguma.
    """
    from concilium.application.scheduling.exact_activity_cost import build_exact_activity_costs
    from concilium.application.scheduling.exact_cost_criticality import build_exact_cost_criticality

    exact = build_exact_cost_criticality(
        build_exact_activity_costs(canonical_in),
        {aid: int(t["duration"]) for aid, t in timings.items()},
        proj_dur if timings else 0,
        _build_atvs_crit_recurso(canonical_in.alocacoes),
    )
    if exact["status"] != "AVALIADO":
        return CostCriticalityResult(
            schema_exato=exact["schema"], status="NOT_EVALUATED", motivos=exact["motivos"], criterio_primario="custo"
        )
    profiles = [
        CriticidadeProfile(
            atividade_id=row["atividade"],
            custo=_dimensao(row["custo"]),
            duracao=_dimensao(row["duracao"]),
            recurso=_dimensao(row["recurso"]),
            escore_exato=row["escore"],
            pareto_frontier=row["pareto_frontier"],
            rank_lexicografico=row["rank_lexicografico"],
            classe=row["classe"],
            interpretacao="Análise consolidada (custo exato, P23 N21)",
        )
        for row in exact["atividades"]
    ]
    return CostCriticalityResult(
        atividades=profiles,
        n_pareto_frontier=exact["n_pareto_frontier"],
        n_atividades=exact["n_atividades"],
        criterio_primario="custo",
        schema_exato=exact["schema"],
        status="AVALIADO",
    )


def _validate_diag_preconditions(canonical_in: CanonicalModel, validacoes: list[ValidacaoItem]) -> SkillResult | None:
    """Retorna SkillResult de erro se não há cronograma, senão None."""
    if not canonical_in.cronograma:
        validacoes.append(ValidacaoItem(codigo="VAL-DIAG-PRE", status="ERRO", mensagem="Cronograma necessário."))
        return SkillResult(canonical_in, validacoes)
    return None


def run_diagnostico_criticidade(
    canonical_in: CanonicalModel,
    inputs: dict[str, Any],
) -> SkillResult:
    validacoes: list[ValidacaoItem] = []

    early_result = _validate_diag_preconditions(canonical_in, validacoes)
    if early_result is not None:
        return early_result

    assert canonical_in.cronograma is not None  # garantido por _validate_diag_preconditions
    timings, proj_end_m, proj_start_m, proj_dur, critical_set = _analyze_schedule_timings(
        canonical_in.cronograma.scheduled_activities
    )

    if not timings:
        validacoes.append(ValidacaoItem(codigo="VAL-DIAG-01", status="AVISO", mensagem="Sem execução no cronograma"))

    report = _build_cost_criticality_report(canonical_in, timings, proj_dur)
    if report.status != "AVALIADO":
        motivos = "; ".join(str(m.get("message") or m.get("code")) for m in report.motivos) or "motivo não registrado"
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-CC-NAO-AVALIADO",
                status="AVISO",
                mensagem=f"Criticidade de custo não avaliada sem o custo exato por atividade (P23 N21): {motivos}.",
            )
        )

    novo = canonical_in.model_copy(
        update={
            "cost_criticality_report": report,
            "criticality_report": {"project_duration_meses": proj_dur, "critical_path": list(critical_set)},
        }
    )
    validacoes.append(
        ValidacaoItem(codigo="VAL-DIAG-OK", status="OK", mensagem="Diagnóstico de criticidade concluído.")
    )
    return SkillResult(novo, validacoes)
