"""Skill 04 — Cronograma Unificado (Semanal com Agregação Mensal).

Dual-mode scheduling:
  Mode 1: MANUAL_ALLOCATION — Planejador fornece num_equipes_por_item
          Usa lógica Skill 04 (cálculo de produção)

  Mode 2: AUTO_SCHEDULE — Otimização automática (DAG + recursos + prazo)
          Fallback chain: heurísticas -> relax -> MILP

Saída unificada: Cronograma com scheduled_activities (semanal) + distribuicao_mensal (mensal)

DEPRECATION NOTICE (ADR-105):
  spec.rcpsp_spec is deprecated in favor of automatic MOB window inference.
  Use infer_mob_windows() with meta.data_inicio/termino + spec.eap.predecessores.
  Target removal: v4.0. Migration guide: docs/engineering/ADR-105-migration.md
"""

from __future__ import annotations

from typing import Any

from concilium.application.scheduling.exact_rcpsp_derivation import derive_exact_rcpsp_spec
from concilium.application.skills.base import SkillResult
from concilium.domain.models.canonical import CanonicalModel, ValidacaoItem
from concilium.domain.models.formalism_certificate import fingerprint_source

from ._skill_helpers import _assembly as _mod_assembly  # ty: ignore[import-not-found]  # noqa: F401 — test compat
from ._skill_helpers import _calendario as _mod_calendario  # ty: ignore[import-not-found]
from ._skill_helpers import _custos as _mod_custos  # ty: ignore[import-not-found]
from ._skill_helpers import _scheduling as _mod_scheduling  # ty: ignore[import-not-found]
from ._skill_helpers import _spec as _mod_spec  # ty: ignore[import-not-found]
from ._skill_helpers import _validacao as _mod_validacao  # ty: ignore[import-not-found]
from ._skill_helpers._assembly import (  # ty: ignore[import-not-found]
    _build_cronograma_out,
    _build_intervalos_and_campanhas,
    _build_scheduled_activities,
    _determine_mode_and_distribuicao,
    _expand_mobilizacao_policies,
    _extract_praticabilidade,
    _run_cronograma_build_context,
    _run_cronograma_infer_mob_schedule,
    _run_cronograma_validate_num_equipes_formato,
)
from ._skill_helpers._estoque_consumivel import (  # ty: ignore[import-not-found]
    build_estoque_consumivel_canonical,
)
from ._skill_helpers._exact_witness import attach_per_front_rate_witness  # ty: ignore[import-not-found]
from ._skill_helpers._p14_productivity import (  # ty: ignore[import-not-found]
    _invalidate_derived_costs,
    _invalidate_rejected_schedule,
    _preflight_physical_productivity,
)
from ._skill_helpers._p15_resolver import resolve_skill04_physical_schedule  # ty: ignore[import-not-found]
from ._skill_helpers._scheduling import (  # ty: ignore[import-not-found]
    _check_pool_violations,
)
from ._skill_helpers._validacao import (  # ty: ignore[import-not-found]
    _aggregate_to_monthly,
    _validate_preconditions,
)

# Re-exports abaixo são consumidos apenas por testes de cobertura que acessam
# funções internas dos helpers via este módulo (não usadas por run_cronograma).
_build_fator_calendario_semanal = _mod_calendario._build_fator_calendario_semanal
_compute_productive_weeks = _mod_calendario._compute_productive_weeks
_compute_ramp_profile = _mod_calendario._compute_ramp_profile
_event_occurs_on_day = _mod_calendario._event_occurs_on_day
_extract_activities = _mod_calendario._extract_activities
_extract_dag = _mod_calendario._extract_dag
_extract_edge_thresholds_from_eap = _mod_calendario._extract_edge_thresholds_from_eap
_mean_praticabilidade = _mod_calendario._mean_praticabilidade
_resolve_productivity = _mod_calendario._resolve_productivity
_week_to_month = _mod_calendario._week_to_month
_build_cpu_lookup = _mod_custos._build_cpu_lookup
_build_dist_cell = _mod_custos._build_dist_cell
_build_insumos_lookup = _mod_custos._build_insumos_lookup
_build_producao_lookup = _mod_custos._build_producao_lookup
_custo_hora_equipe = _mod_custos._custo_hora_equipe
_enrich_producao_canonico = _mod_custos._enrich_producao_canonico
_iso_week_key = _mod_custos._iso_week_key
_lookup_eficiencia = _mod_custos._lookup_eficiencia
_semanas_entre = _mod_custos._semanas_entre
_week_offset = _mod_custos._week_offset
_check_wmp_desmob = _mod_scheduling._check_wmp_desmob
_check_wmp_pool = _mod_scheduling._check_wmp_pool
_convert_schedule_to_distribuicao = _mod_scheduling._convert_schedule_to_distribuicao
_cpv_build_usage = _mod_scheduling._cpv_build_usage
_cpv_process_violations = _mod_scheduling._cpv_process_violations
_process_single_wmp_policy = _mod_scheduling._process_single_wmp_policy
_run_auto_schedule_fallback_chain = _mod_scheduling._run_auto_schedule_fallback_chain
_enrich_spec_resources_from_catalog = _mod_spec._enrich_spec_resources_from_catalog
_extract_activities_from_spec = _mod_spec._extract_activities_from_spec
_extract_pool_from_spec = _mod_spec._extract_pool_from_spec
_find_item_by_id = _mod_validacao._find_item_by_id
_infer_teams_from_resources = _mod_validacao._infer_teams_from_resources
_rasfc_extract_inputs = _mod_validacao._rasfc_extract_inputs
_rasfc_run_heuristics = _mod_validacao._rasfc_run_heuristics


def run_cronograma(
    canonical_in: CanonicalModel,
    inputs: dict[str, Any],
    catalogo: dict[str, Any] | None = None,
    **_kwargs: Any,
) -> SkillResult:
    """Gera cronograma semanal unificado com agregacao mensal. Modo: manual ou automatico."""
    validacoes: list[ValidacaoItem] = []
    p15_physical_resolution: dict[str, Any] | None = None
    catalogo = catalogo or {}

    certification_intent = inputs.get("certification_intent", "PREVIEW")
    if certification_intent not in ("PREVIEW", "CERTIFIED"):
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-CRON-CERT-INTENT",
                status="ERRO",
                mensagem="certification_intent deve ser PREVIEW ou CERTIFIED; sem inferência de GO.",
            )
        )
        return SkillResult(_invalidate_rejected_schedule(canonical_in), validacoes)

    if not _validate_preconditions(canonical_in, validacoes):
        return SkillResult(_invalidate_rejected_schedule(canonical_in), validacoes)

    # Validate caller-supplied weekly team counts before catalog or solver work.
    # Invalid manual input must not be masked by an unrelated productivity
    # preflight failure, and no physical schedule may be materialized from it.
    num_equipes_por_item = inputs.get("num_equipes_por_item")
    if not _run_cronograma_validate_num_equipes_formato(num_equipes_por_item, validacoes):
        return SkillResult(_invalidate_rejected_schedule(canonical_in), validacoes)

    # Validate raw catalog rates before typed graph construction / solver setup.
    cpu_preflight = _build_cpu_lookup(catalogo)
    production_preflight = _build_producao_lookup(catalogo)
    invalid_productivity, unverified_productivity = _preflight_physical_productivity(
        canonical_in, cpu_preflight, production_preflight,
        certified=certification_intent == "CERTIFIED",
        validacoes=validacoes,
    )
    if invalid_productivity or (certification_intent == "CERTIFIED" and unverified_productivity):
        return SkillResult(_invalidate_rejected_schedule(canonical_in), validacoes)
    if unverified_productivity and not any(v.codigo == "VAL-CRON-PROD-PREVIEW" for v in validacoes):
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-CRON-PROD-PREVIEW",
                status="AVISO",
                mensagem="PREVIEW: produtividade sem proveniência física versionada; cronograma não é certificado.",
            )
        )

    (
        regime,
        semanas_obra,
        cpu_lookup,
        producao_lookup,
        insumos_lookup,
        fator_calendario_semanal,
        calendario_operacional,
    ) = _run_cronograma_build_context(canonical_in, inputs, catalogo, validacoes)
    prat_semanal, prat_mensal = _extract_praticabilidade(canonical_in)

    wmp_curves: list = []
    mobilizacao_policies = inputs.get("mobilizacao_policies")
    if mobilizacao_policies and isinstance(mobilizacao_policies, dict):
        num_equipes_por_item, wmp_curves = _expand_mobilizacao_policies(
            canonical_in,
            mobilizacao_policies,
            num_equipes_por_item,
            semanas_obra,
            cpu_lookup,
            producao_lookup,
            regime,
            prat_semanal,
            validacoes,
            calendario_semanal=fator_calendario_semanal,
        )

    # #206: with no caller-supplied rcpsp_spec and no manual team counts, the
    # per-resource spec is derived from the project's own data (standard team per
    # front, nominal duration, configured pool) instead of scheduling activities
    # with no resource witness. Nothing is inferred: the reasons are reported and
    # the run stays on its previous (non-certifiable) path when data is missing.
    if not isinstance(inputs.get("rcpsp_spec"), dict) and not num_equipes_por_item:
        derived_spec, derivation_gaps = derive_exact_rcpsp_spec(canonical_in, catalogo)
        if derived_spec is not None:
            inputs = {**inputs, "rcpsp_spec": derived_spec}
            validacoes.append(
                ValidacaoItem(
                    codigo="VAL-RCPSP-DERIVADO",
                    status="INFO",
                    mensagem=(
                        "rcpsp_spec derivado dos dados do projeto: equipe padrão por frente, "
                        f"duração nominal e pool configurado ({len(derived_spec['activities'])} atividades)."
                    ),
                )
            )
        else:
            validacoes.append(
                ValidacaoItem(
                    codigo="VAL-RCPSP-NAO-DERIVAVEL",
                    status="INFO",
                    mensagem="rcpsp_spec não derivável dos dados do projeto: " + "; ".join(derivation_gaps[:6]),
                )
            )

    (
        mode,
        distribuicao_por_item,
        schedule_candidates,
        schedule_selected,
        failed,
        replenishable_resources,
        fallback_item_ids,
    ) = _determine_mode_and_distribuicao(
        canonical_in,
        inputs,
        num_equipes_por_item,
        semanas_obra,
        cpu_lookup,
        producao_lookup,
        regime,
        prat_semanal,
        prat_mensal,
        fator_calendario_semanal,
        catalogo,
        validacoes,
        insumos_lookup,
        certified_scope_extension=certification_intent == "CERTIFIED",
    )
    missing_productivity_evidence = unverified_productivity or bool(fallback_item_ids) or any(
        v.codigo in ("VAL-PROD-04", "VAL-PROD-04-PROD-LEGACY")
        for v in validacoes
    )
    if certification_intent == "CERTIFIED" and missing_productivity_evidence:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-CRON-PROD-CERT",
                status="ERRO",
                mensagem=(
                    "NOGO: produtividade física sem origem validada. "
                    "P=1000 e campos legados são apenas PREVIEW; "
                    f"itens afetados={sorted(fallback_item_ids)}."
                ),
            )
        )
        return SkillResult(_invalidate_rejected_schedule(canonical_in), validacoes)
    if certification_intent == "PREVIEW" and missing_productivity_evidence and not any(
        v.codigo == "VAL-CRON-PROD-PREVIEW" for v in validacoes
    ):
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-CRON-PROD-PREVIEW",
                status="AVISO",
                mensagem=(
                    "PREVIEW: produtividade por fallback/campo legado ou sem fonte versionada; "
                    "o cronograma não constitui certificado GO."
                ),
            )
        )
    if not failed and mode and mode.startswith("AUTO") and schedule_selected is not None:
        original_selected_candidate = schedule_selected
        physical_resolution = resolve_skill04_physical_schedule(
            canonical=canonical_in,
            inputs=inputs,
            mode=mode,
            schedule_selected=schedule_selected,
            distribution_by_item=distribuicao_por_item,
            fallback_item_ids=fallback_item_ids,
            weeks=semanas_obra,
            cpu_lookup=cpu_lookup,
            production_lookup=producao_lookup,
            regime=regime,
            practicability_weekly=prat_semanal,
            practicability_monthly=prat_mensal,
            calendar_factor_weekly=fator_calendario_semanal,
            validacoes=validacoes,
        )
        p15_physical_resolution = {
            "schema": "concilium.p15.physical-resolution.v1",
            "status": physical_resolution.status,
            "audit_status": physical_resolution.audit_status,
            "attempts": physical_resolution.attempts,
            "complete_search": physical_resolution.complete_search,
            "reason": physical_resolution.reason,
            "violation_details": list(physical_resolution.violation_details),
            "schedule_sha256": None,
        }
        if physical_resolution.status == "PASS":
            schedule_selected = physical_resolution.schedule_selected
            distribuicao_por_item = physical_resolution.distribution_by_item
            fallback_item_ids = physical_resolution.fallback_item_ids
            # Replace only the chosen candidate, not every candidate that
            # happens to use the same heuristic family.
            schedule_candidates = [
                schedule_selected if candidate is original_selected_candidate else candidate
                for candidate in schedule_candidates
            ]
        elif physical_resolution.status == "UNKNOWN":
            validacoes.append(
                ValidacaoItem(
                    codigo="VAL-RCPSP-RESOLVE-UNKNOWN",
                    status="ERRO",
                    mensagem=(
                        f"P15: re-resolução física sem evidência suficiente: {physical_resolution.reason}. "
                        "Sem testemunho físico verificável, nenhum modo pode publicar o cronograma como viável."
                    ),
                )
            )
            rejected = _invalidate_rejected_schedule(canonical_in).model_copy(
                update={"p15_physical_resolution": p15_physical_resolution}
            )
            return SkillResult(rejected, validacoes)
        elif physical_resolution.status == "FAIL":
            validacoes.append(
                ValidacaoItem(
                    codigo="VAL-RCPSP-RESOLVE",
                    status="ERRO",
                    mensagem=(
                        f"P15: nenhum calendário físico admissível após {physical_resolution.attempts} "
                        f"tentativas (motivo={physical_resolution.reason}; "
                        f"busca_completa={physical_resolution.complete_search!r}). "
                        "O cronograma anterior não será publicado como autoridade."
                    ),
                )
            )
            for detail in physical_resolution.violation_details[:8]:
                validacoes.append(
                    ValidacaoItem(
                        codigo="VAL-RCPSP-RESOLVE-DETAIL",
                        status="ERRO",
                        mensagem=detail,
                    )
                )
            rejected = _invalidate_rejected_schedule(canonical_in).model_copy(
                update={"p15_physical_resolution": p15_physical_resolution}
            )
            return SkillResult(rejected, validacoes)


    if failed:
        return SkillResult(_invalidate_rejected_schedule(canonical_in), validacoes)

    # P14-B: never publish an authoritative schedule whose calendar/physical
    # predecessors failed. SkillResult.has_errors alone cannot protect consumers
    # if a partial cronograma is still included in the canonical output.
    blocking_codes = {"VAL-CRON-01", "VAL-CRON-PRECEDENCIA"}
    if any(v.status == "ERRO" and v.codigo in blocking_codes for v in validacoes):
        return SkillResult(_invalidate_rejected_schedule(canonical_in), validacoes)

    pool_violations = _check_pool_violations(canonical_in, distribuicao_por_item, cpu_lookup, validacoes)
    if pool_violations:
        # P15: shifting/extending physical activities after the nominal solver
        # can overbook a resource. An ERRO diagnostic alone is insufficient if
        # the stale/invalid schedule and its economic artifacts are published.
        # Never substitute zero cost or an optimistic GO for unavailable pool.
        blocked = canonical_in.model_copy(
            update={
                # Pool rejection is a schedule rejection too: clear every
                # dependent projection and Skill 05-derived resource artifact.
                **_invalidate_derived_costs(canonical_in),
                "mob_schedule": None,
                "cronograma": None,
                "intervalos_atividade": [],
                "resultado": None,
                "custos_atividades": [],
                # These are *derived* from the rejected schedule, not exogenous
                # calendar/practicability or physical resource definitions.
                # Never publish previous inventory/costs as if they were
                # outcomes of a physically impossible new allocation.
                "recursos_consumiveis": [],
                "resumo_estoque_consumiveis": [],
                "curvas_forca": [],
                "analise_campanhas": None,
                "contratos_recurso": [],
                "cadeias_perpetuacao": [],
                "instancias_recurso": [],
                "resumo_utilizacao_contratos": [],
                "indiretos_semanal": [],
                "resultado_reconciliado": None,
                "tabela_bdi_efetiva": None,
                "diagnostico_pe": None,
                "backtracking_pe": None,
                "bridge_analysis": None,
                "criticality_report": None,
                "cost_criticality_report": None,
                "replan_suggestions": None,
                "plan_space_result": None,
                "replan_exato": None,
                "cpu_exposure_perfis": [],
                "relatorio_criticidade": None,
                "relatorio_sensibilidade": None,
                "relatorio_intervencao": None,
                "constraint_violations": [
                    *(canonical_in.constraint_violations or []),
                    *pool_violations,
                ],
                "p15_physical_resolution": {
                    "schema": "concilium.p15.physical-resolution.v1",
                    "status": "FAIL",
                    "audit_status": "FAIL",
                    "attempts": (p15_physical_resolution or {}).get("attempts", 0),
                    "complete_search": (p15_physical_resolution or {}).get("complete_search"),
                    "reason": "post-materialization resource-pool violation",
                    "violation_details": [
                        f"V6_POOL_OVERBOOKED:{item.code}:{item.remediation_hint or ''}"
                        for item in pool_violations
                    ],
                    "schedule_sha256": None,
                },
            }
        )
        return SkillResult(blocked, validacoes)

    scheduled_activities_out = _build_scheduled_activities(
        canonical_in, distribuicao_por_item, semanas_obra, schedule_selected, fallback_item_ids
    )
    # P23 N25.1 (#258): testemunha exata da taxa por frente que o cronograma usou.
    scheduled_activities_out = attach_per_front_rate_witness(
        canonical_in, scheduled_activities_out, cpu_lookup, producao_lookup
    )
    distribuicao_mensal = _aggregate_to_monthly(distribuicao_por_item)
    cronograma_out = _build_cronograma_out(
        mode, schedule_selected, scheduled_activities_out, semanas_obra, distribuicao_mensal, validacoes
    )
    intervalos, analise_campanhas = _build_intervalos_and_campanhas(
        canonical_in, cronograma_out, scheduled_activities_out, validacoes
    )
    if p15_physical_resolution and p15_physical_resolution.get("status") == "PASS":
        p15_physical_resolution = {
            **p15_physical_resolution,
            "schedule_sha256": fingerprint_source(
                "schedule", {"cronograma": cronograma_out.model_dump(mode="json")}
            ),
        }

    mob_schedule = _run_cronograma_infer_mob_schedule(canonical_in, validacoes)

    # ADR-128 F6: contabilização canônica de consumíveis (paridade com pool) — opt-in,
    # vazio quando nenhum ReplenishableResource foi construído/aplicado.
    recursos_consumiveis_out, resumo_estoque_out = build_estoque_consumivel_canonical(
        replenishable_resources, cronograma_out.scheduled_activities, cronograma_out.estoque_delays
    )

    # A new schedule invalidates every historical finance/analysis projection:
    # verified productivity is evidence about F(m), not evidence that an old BDI,
    # break-even point, stock report or cube matches this new timeline.
    stale_financials = _invalidate_derived_costs(canonical_in)
    stale_financials.pop("recursos_consumiveis")
    stale_financials.pop("resumo_estoque_consumiveis")
    update_dict = {
        **stale_financials,
        "cronograma": cronograma_out,
        "intervalos_atividade": intervalos,
        "p15_physical_resolution": p15_physical_resolution,
        "fator_calendario_semanal": fator_calendario_semanal,
        "calendario_operacional": calendario_operacional,
        "constraint_violations": pool_violations if pool_violations else canonical_in.constraint_violations,
        "curvas_forca": wmp_curves if wmp_curves else canonical_in.curvas_forca,
        "analise_campanhas": analise_campanhas,
        "recursos_consumiveis": recursos_consumiveis_out,
        "resumo_estoque_consumiveis": resumo_estoque_out,
    }
    if mob_schedule:
        update_dict["mob_schedule"] = mob_schedule

    updated_canonical = canonical_in.model_copy(update=update_dict)

    validacoes.append(
        ValidacaoItem(
            codigo="VAL-CRON-OK",
            status="OK",
            mensagem=(
                f"Cronograma ({mode}): {len(scheduled_activities_out)} atividades, {len(distribuicao_mensal)} meses."
            ),
        )
    )

    return SkillResult(updated_canonical, validacoes)
