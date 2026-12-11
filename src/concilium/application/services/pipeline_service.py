from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from threading import RLock
from typing import Any
from uuid import uuid4

from concilium.application.pipeline_strategy import get_pipeline_strategy
from concilium.application.scheduling.formalism_certification_service import (
    FORMALISM_SHA256,
    ORACLE_SHA256,
    build_productivity_rate_witnesses,
    build_solver_context,
    certificate_scope_for_run,
    certificate_summary,
    evaluate_and_persist_project_certificate,
    load_resolved_catalog_snapshot,
    read_current_project_certificate,
)
from concilium.application.skills.phase_classifier import get_pipeline_profile_for_intent, normalize_procurement_intent

from .project.audit_service import AuditService
from .project.project_files import DEFAULT_PROJECT_FILES, ProjectFiles
from .project.project_repository import ProjectHandle, ProjectRepository
from .project.project_service._shared import _resolve_project_type
from .service_support import build_summary, deep_merge


def _run_errors_from_skills_log(skills_log: list[dict[str, Any]]) -> tuple[str, ...]:
    """Skill errors of a run, as fed to P23 (GO requires a run without ERRO)."""
    errors: list[str] = []
    for item in skills_log:
        status = item.get("status")
        if status not in ("ERRO", "EXCEPTION"):
            continue
        skill = str(item.get("skill") or item.get("skill_id") or "?")
        messages = [str(m) for m in (item.get("erros") or []) if str(m).strip()]
        if not messages and str(item.get("erro") or "").strip():
            messages = [str(item["erro"])]
        if not messages:
            messages = [f"status {status}"]
        errors.extend(f"{skill}: {message}" for message in messages)
    return tuple(errors)


def _without_unrevalidated_certificate(run: dict[str, Any]) -> dict[str, Any]:
    """Strip the issuance-time GO claim from a run listed without revalidation.

    runs.json stores the projection as it was when issued (status CURRENT,
    project_go True). Listing does not re-fingerprint sources, so it exposes
    only the immutable pointer; get_run returns the revalidated certificate.
    """
    certificate = run.get("formalism_certificate")
    if not isinstance(certificate, dict):
        return run
    return {
        **run,
        "formalism_certificate": {
            "status": "NOT_REVALIDATED",
            "recorded_decision": certificate.get("recorded_decision"),
            "effective_decision": "NOT_CERTIFIABLE",
            "project_go": False,
            "scope": certificate.get("scope"),
            "evaluation_sha256": certificate.get("evaluation_sha256"),
            "reasons": [
                "run listing does not revalidate source fingerprints; read the run for the current certificate"
            ],
        },
    }


class PipelineService:
    def __init__(
        self,
        repository: ProjectRepository,
        audit_service: AuditService,
        runtime_factory,
        files: ProjectFiles = DEFAULT_PROJECT_FILES,
    ):
        self._repository = repository
        self._audit_service = audit_service
        self._runtime_factory = runtime_factory
        self._files = files
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="concilium-prototype")
        self._lock = RLock()
        self._futures: dict[str, Future[None]] = {}

    def run_project(
        self,
        project_id: str,
        *,
        base_version: str | None,
        fork_version: bool,
        procurement_intent: str | None = None,
        skill_inputs_override: dict[str, dict[str, Any]],
        use_saved_overrides: bool,
        use_mobilizacao_policy: bool,
        use_strict_catalog_baseline: bool,
        actor: str = "system",
    ) -> dict[str, Any]:
        project = self._repository.get_project(project_id)
        run_id = self._create_run(
            project,
            base_version=base_version,
            fork_version=fork_version,
            procurement_intent=procurement_intent,
            skill_inputs_override=skill_inputs_override,
            use_saved_overrides=use_saved_overrides,
            use_mobilizacao_policy=use_mobilizacao_policy,
            use_strict_catalog_baseline=use_strict_catalog_baseline,
            actor=actor,
            mode="sync",
        )
        self._execute_run(project, run_id)
        payload = self.get_run(project_id, run_id)
        self._audit_service.log(
            project,
            action="run_project_sync",
            actor=actor,
            payload={
                "run_id": run_id,
                "base_version": base_version,
                "fork_version": fork_version,
                "procurement_intent": normalize_procurement_intent(procurement_intent).value,
                "use_saved_overrides": use_saved_overrides,
                "use_mobilizacao_policy": use_mobilizacao_policy,
                "use_strict_catalog_baseline": use_strict_catalog_baseline,
            },
            result={"status": payload.get("status"), "version": payload.get("version")},
        )
        return payload

    def start_run_project(
        self,
        project_id: str,
        *,
        base_version: str | None,
        fork_version: bool,
        procurement_intent: str | None = None,
        skill_inputs_override: dict[str, dict[str, Any]],
        use_saved_overrides: bool,
        use_mobilizacao_policy: bool,
        use_strict_catalog_baseline: bool,
        actor: str = "system",
    ) -> dict[str, Any]:
        project = self._repository.get_project(project_id)
        run_id = self._create_run(
            project,
            base_version=base_version,
            fork_version=fork_version,
            procurement_intent=procurement_intent,
            skill_inputs_override=skill_inputs_override,
            use_saved_overrides=use_saved_overrides,
            use_mobilizacao_policy=use_mobilizacao_policy,
            use_strict_catalog_baseline=use_strict_catalog_baseline,
            actor=actor,
            mode="async",
        )
        future = self._executor.submit(self._execute_run, project, run_id)
        with self._lock:
            self._futures[run_id] = future

        payload = {
            "project_id": project_id,
            "run_id": run_id,
            "status": "PENDING",
        }
        self._audit_service.log(
            project,
            action="start_run_project",
            actor=actor,
            payload={
                "run_id": run_id,
                "base_version": base_version,
                "fork_version": fork_version,
                "procurement_intent": normalize_procurement_intent(procurement_intent).value,
                "use_saved_overrides": use_saved_overrides,
                "use_mobilizacao_policy": use_mobilizacao_policy,
                "use_strict_catalog_baseline": use_strict_catalog_baseline,
            },
            result=payload,
        )
        return payload

    def list_runs(self, project_id: str) -> list[dict[str, Any]]:
        project = self._repository.get_project(project_id)
        raw_runs = project.read_json(self._files.runs, [])
        if not isinstance(raw_runs, list):
            return []
        runs: list[dict[str, Any]] = [
            _without_unrevalidated_certificate(r) for r in raw_runs if isinstance(r, dict)
        ]
        return sorted(runs, key=lambda item: item.get("requested_at", ""), reverse=True)

    def get_run(self, project_id: str, run_id: str) -> dict[str, Any]:
        project = self._repository.get_project(project_id)
        runs = project.read_json(self._files.runs, [])
        if not isinstance(runs, list):
            raise FileNotFoundError(f"Run '{run_id}' nao encontrado.")

        run = next((item for item in runs if item.get("run_id") == run_id), None)
        if run is None:
            raise FileNotFoundError(f"Run '{run_id}' nao encontrado.")

        progress = self._read_run_progress(project, run)
        formalism_certificate = self._read_current_formalism_certificate(project, run)
        return {
            "project_id": project_id,
            "run_id": run_id,
            "status": run.get("status"),
            "procurement_intent": run.get("procurement_intent", "rfi"),
            "requested_at": run.get("requested_at"),
            "started_at": run.get("started_at"),
            "finished_at": run.get("finished_at"),
            "base_version": run.get("base_version"),
            "version": run.get("version"),
            "fork_version": run.get("fork_version", False),
            "use_mobilizacao_policy": run.get("use_mobilizacao_policy", True),
            "use_strict_catalog_baseline": run.get("use_strict_catalog_baseline", False),
            "catalogo_base_origem": run.get("catalogo_base_origem"),
            "catalogo_base_hash": run.get("catalogo_base_hash"),
            "skills_log": run.get("skills_log", []),
            "skills_progress": progress,
            "summary": run.get("summary", {}),
            "output_files": run.get("output_files", []),
            "error": run.get("error"),
            "formalism_certificate": formalism_certificate,
        }

    def _read_current_formalism_certificate(
        self,
        project: ProjectHandle,
        run: dict[str, Any],
    ) -> dict[str, Any]:
        """Re-fingerprint a persisted run certificate before every presentation."""
        version = run.get("version")
        certificate = run.get("formalism_certificate")
        evaluation_sha256 = (
            certificate.get("evaluation_sha256")
            if isinstance(certificate, dict) else None
        )
        if not isinstance(version, str) or not isinstance(evaluation_sha256, str):
            return {
                "status": "NOT_EVALUATED",
                "recorded_decision": None,
                "effective_decision": "NOT_CERTIFIABLE",
                "project_go": False,
                "scope": None,
                "reasons": ["this run has no persisted formalism evaluation"],
                "gates": [],
                "invalidated_sources": [],
            }
        try:
            canonical = project.load_canonical(version)
            if canonical is None:
                raise ValueError("run canonical snapshot is missing")
            resolved_catalog = load_resolved_catalog_snapshot(project, version, str(run.get("run_id") or ""))
            productivity_witnesses = build_productivity_rate_witnesses(
                canonical, resolved_catalog,
            )
            solver_context = build_solver_context(run, version, canonical)
            current = read_current_project_certificate(
                project,
                run_id=str(run.get("run_id") or ""),
                evaluation_sha256=evaluation_sha256,
                canonical=canonical,
                resolved_catalog=resolved_catalog,
                productivity_witnesses=productivity_witnesses,
                solver_context=solver_context,
                current_formalism_sha256=FORMALISM_SHA256,
                current_oracle_sha256=ORACLE_SHA256,
            )
            return certificate_summary(current)
        except Exception as exc:
            # Read-time failures must never leak a previously recorded GO.
            return {
                "status": "INVALIDATED",
                "recorded_decision": (
                    certificate.get("recorded_decision")
                    if isinstance(certificate, dict) else None
                ),
                "effective_decision": "NOT_CERTIFIABLE",
                "project_go": False,
                "scope": certificate.get("scope") if isinstance(certificate, dict) else None,
                "reasons": [f"certificate revalidation failed: {exc}"],
                "gates": [],
                "invalidated_sources": ["read_validation"],
            }

    def _create_run(
        self,
        project: ProjectHandle,
        *,
        base_version: str | None,
        fork_version: bool,
        procurement_intent: str | None = None,
        skill_inputs_override: dict[str, dict[str, Any]],
        use_saved_overrides: bool,
        use_mobilizacao_policy: bool,
        use_strict_catalog_baseline: bool,
        actor: str,
        mode: str,
    ) -> str:
        run_id = f"run_{uuid4().hex[:12]}"
        intent = normalize_procurement_intent(procurement_intent)
        run = {  # type: ignore[var-annotated]
            "run_id": run_id,
            "project_id": project.meta.get("id"),
            "requested_at": self._now_iso(),
            "started_at": None,
            "finished_at": None,
            "status": "PENDING",
            "mode": mode,
            "actor": actor,
            "base_version": base_version,
            "version": None,
            "fork_version": fork_version,
            "procurement_intent": intent.value,
            "use_saved_overrides": use_saved_overrides,
            "use_mobilizacao_policy": use_mobilizacao_policy,
            "use_strict_catalog_baseline": use_strict_catalog_baseline,
            "catalogo_base_origem": None,
            "catalogo_base_hash": None,
            "skill_inputs_override": skill_inputs_override,
            "skills_log": [],
            "summary": {},
            "output_files": [],
            "error": None,
        }
        with self._lock:
            runs = project.read_json(self._files.runs, [])
            if not isinstance(runs, list):
                runs = []
            runs.append(run)
            project.write_json(self._files.runs, runs)
        return run_id

    def _prepare_skill_inputs(self, project, run: dict) -> dict:
        skill_inputs = project.read_json(self._files.skill_inputs, {})
        # ADR-063 D3: a `project` runs on the EAP composed via upsert_eap (the one
        # whose RASCUNHO_PRONTO status gates the run, typed predecessors included),
        # not on the EAP frozen at creation. Explicit run overrides still win.
        if _resolve_project_type(project.meta if isinstance(project.meta, dict) else {}) == "project":
            composed = project.read_json(self._files.eap_items, [])
            if isinstance(composed, list) and composed:
                skill_inputs = deep_merge(skill_inputs, {"01-escopo-e-eap": {"eap": composed}})
        if run.get("use_saved_overrides"):
            saved_overrides = project.read_json(self._files.overrides, {})
            skill_inputs = deep_merge(skill_inputs, saved_overrides)
        skill_inputs_override = run.get("skill_inputs_override") or {}
        skill_inputs = deep_merge(skill_inputs, skill_inputs_override)
        use_wmp = bool(run.get("use_mobilizacao_policy", True))
        if use_wmp and run.get("use_saved_overrides", True):
            policies = project.read_json(self._files.mobilizacao_policies, {})
            if policies:
                skill04 = skill_inputs.setdefault("04-cronograma", {})
                if "mobilizacao_policies" not in skill04:
                    skill04["mobilizacao_policies"] = policies
        return skill_inputs

    @staticmethod
    def _resolve_actor_context(run: dict[str, Any]) -> tuple[str, str | None, Any]:
        """Captura identidade do ator via contextvars (ADR-118) para a execução do run."""
        # ADR-119 D3: captura identidade do ator via contextvars (ADR-118)
        from concilium.infrastructure.auth.permission_guard import (
            _current_roles,
            get_current_user_id,
        )

        actor_user_id = get_current_user_id() or run.get("actor") or "system"
        actor_roles = list(_current_roles.get())
        actor_role = actor_roles[0] if actor_roles else None
        intent = run.get("procurement_intent")
        return actor_user_id, actor_role, intent

    def _ensure_run_version(
        self,
        project: ProjectHandle,
        run: dict[str, Any],
        actor_user_id: str,
        actor_role: str | None,
        intent: Any,
    ) -> str:
        """Garante que o projeto tenha uma versão corrente (criando/forkando se necessário)."""
        if project.current_version() is None:
            project.new_version(
                criado_por=actor_user_id,
                role_criador=actor_role,
                procurement_intent=intent,
            )

        base_version = run.get("base_version")
        if run.get("fork_version"):
            project.new_version(
                base=base_version or project.current_version(),
                criado_por=actor_user_id,
                role_criador=actor_role,
                procurement_intent=intent,
                forked_from=base_version or project.current_version(),
            )

        version = project.current_version()
        if version is None:
            raise RuntimeError("Falha ao resolver versao para execucao.")
        return version

    @staticmethod
    def _resolve_catalog_baseline_origin(project: ProjectHandle, run: dict[str, Any]) -> str:
        """Resolve a origem do baseline de catálogo, validando o modo estrito quando aplicável.

        Deve ocorrer antes do pipeline para que falhas de strict_baseline reprovem o run,
        não o passo de persistência pós-run (que engoliria o erro silenciosamente).
        """
        use_strict_catalog_baseline = bool(run.get("use_strict_catalog_baseline", False))
        benchmark_ref = project.read_json("benchmark_reference.json", {})
        project_catalog = benchmark_ref.get("catalog") if isinstance(benchmark_ref, dict) else None
        has_project_catalog = isinstance(project_catalog, dict) and bool(project_catalog)
        if use_strict_catalog_baseline and not has_project_catalog:
            raise RuntimeError("Baseline de catalogo do projeto nao encontrado")
        return "project_reference" if has_project_catalog else "master"

    def _execute_run(self, project: ProjectHandle, run_id: str) -> None:
        run = self._find_run(project, run_id)
        if run is None:
            return

        self._update_run(
            project,
            run_id,
            {
                "status": "RUNNING",
                "started_at": self._now_iso(),
            },
        )
        try:
            _actor_user_id, _actor_role, _intent = self._resolve_actor_context(run)
            version = self._ensure_run_version(project, run, _actor_user_id, _actor_role, _intent)

            line_offset = len(project.read_lines(f"{version}/invocations.log"))
            self._update_run(project, run_id, {"version": version, "invocation_line_offset": line_offset})

            catalogo_base_origem = self._resolve_catalog_baseline_origin(project, run)
            self._update_run(project, run_id, {"catalogo_base_origem": catalogo_base_origem})

            skill_inputs = self._prepare_skill_inputs(project, run)

            # ADR-063 §D6: validate preconditions per project type
            strategy = get_pipeline_strategy(project)
            strategy.validate_preconditions(project)

            # Linguagem RFX nativa no core: caminho (skills) definido por intent.
            profile = get_pipeline_profile_for_intent(run.get("procurement_intent", "rfi"))

            runtime = self._runtime_factory()
            skills_log = runtime.run_pipeline(
                project,
                skill_inputs,
                invocation_context={"run_id": run_id},
                skill_sequence=profile.skill_sequence or strategy.skill_sequence(),
            )
            canonical = project.load_canonical(version)
            has_errors = any(item.get("status") in ("ERRO", "EXCEPTION") for item in skills_log)

            # ADR-066 §F4: persist compact resolved catalog for run immutability
            self._persist_resolved_catalog(project, version, run_id, runtime)

            # P23: evaluate the finished run from the exact pinned catalog and
            # persisted P15/P16/P20/P21 evidence. A certificate failure must not
            # rewrite the planning run's operational status; it can only deny GO.
            formalism_certificate: dict[str, Any]
            try:
                current_run = self._find_run(project, run_id) or run
                resolved_catalog = load_resolved_catalog_snapshot(project, version, run_id)
                productivity_witnesses = build_productivity_rate_witnesses(
                    canonical, resolved_catalog,
                )
                solver_context = build_solver_context(current_run, version, canonical)
                _envelope, evaluation, persisted = evaluate_and_persist_project_certificate(
                    project,
                    canonical,
                    project_id=str(current_run.get("project_id") or project.meta.get("id") or project.root.name),
                    run_id=run_id,
                    scope=certificate_scope_for_run(current_run),
                    formalism_sha256=FORMALISM_SHA256,
                    oracle_sha256=ORACLE_SHA256,
                    resolved_catalog=resolved_catalog,
                    productivity_witnesses=productivity_witnesses,
                    solver_context=solver_context,
                    run_errors=_run_errors_from_skills_log(skills_log),
                )
                formalism_certificate = {
                    "status": "CURRENT",
                    "recorded_decision": evaluation.decision,
                    "effective_decision": evaluation.decision,
                    "project_go": evaluation.decision == "GO",
                    "scope": evaluation.scope,
                    "evaluation_sha256": evaluation.evaluation_sha256,
                    "record_sha256": persisted.record_sha256,
                    "reasons": list(evaluation.reasons),
                    "gates": [
                        gate.model_dump(mode="json")
                        for gate in evaluation.gate_evidence
                    ],
                    "invalidated_sources": [],
                }
            except Exception as exc:
                formalism_certificate = {
                    "status": "NOT_EVALUATED",
                    "recorded_decision": None,
                    "effective_decision": "NOT_CERTIFIABLE",
                    "project_go": False,
                    "scope": certificate_scope_for_run(run),
                    "reasons": [f"P23 evaluation/persistence failed closed: {exc}"],
                    "gates": [],
                    "invalidated_sources": [],
                }

            self._update_run(
                project,
                run_id,
                {
                    "status": "ERRO" if has_errors else "OK",
                    "finished_at": self._now_iso(),
                    "skills_log": skills_log,
                    "path_name": profile.path_name,
                    "summary": build_summary(canonical),
                    "output_files": project.list_output_files(version),
                    "formalism_certificate": formalism_certificate,
                    "error": None,
                },
            )
        except Exception as exc:
            self._update_run(
                project,
                run_id,
                {
                    "status": "EXCEPTION",
                    "finished_at": self._now_iso(),
                    "error": str(exc),
                },
            )
        finally:
            with self._lock:
                self._futures.pop(run_id, None)

    def _read_run_progress(self, project: ProjectHandle, run: dict[str, Any]) -> list[dict[str, Any]]:
        version = run.get("version")
        if not version:
            return []

        start_line = int(run.get("invocation_line_offset") or 0)
        rows = project.read_lines(f"{version}/invocations.log")
        progress: list[dict[str, Any]] = []
        for line in rows[start_line:]:
            try:
                item = self._load_json_from_line(line)
            except Exception:
                continue
            if item.get("run_id") != run.get("run_id"):
                continue
            progress.append(
                {
                    "skill": item.get("skill"),
                    "status": item.get("status"),
                    "duration_ms": item.get("duration_ms"),
                    "error_kind": item.get("error_kind"),
                    "avisos": item.get("avisos") or [],
                }
            )
        return progress

    def _counterfactual_context(self, project_id: str, version: str) -> tuple[Any, Any] | dict[str, Any]:
        """``(canonical, rerun)`` for N30/N31 over ``version``, or the SEM_RUN reason.

        The inputs are those of the last finished run that produced the version (N30.1).
        """
        from concilium.application.scheduling.exact_counterfactual import MENSAGENS, pipeline_rerunner

        project = self._repository.get_project(project_id)
        runs = project.read_json(self._files.runs, [])
        produced = [
            run for run in (runs if isinstance(runs, list) else [])
            if isinstance(run, dict) and run.get("version") == version and run.get("status") in ("OK", "ERRO")
        ]
        canonical = project.load_canonical(version)
        if not produced or canonical is None:
            return {"code": "SEM_RUN", "message": MENSAGENS["SEM_RUN"], "detail": version}
        run = max(produced, key=lambda item: item.get("finished_at") or "")
        skill_inputs = self._prepare_skill_inputs(project, run)
        return canonical, pipeline_rerunner(self._runtime_factory(), project, version, skill_inputs)

    def evaluate_counterfactual(
        self, project_id: str, version: str, alavanca: dict[str, Any]
    ) -> dict[str, Any]:
        """P23 N30 (#262): one N29 lever over ``version``, re-run in memory; nothing is persisted."""
        from concilium.application.scheduling.exact_counterfactual import evaluate_counterfactual, nao_avaliado

        context = self._counterfactual_context(project_id, version)
        if isinstance(context, dict):
            return nao_avaliado(alavanca, [context])
        canonical, rerun = context
        return evaluate_counterfactual(canonical, alavanca, rerun)

    def evaluate_levers(self, project_id: str, version: str) -> dict[str, Any]:
        """P23 N31 (#263): the ranked exact levers of ``version``, on demand; nothing is persisted."""
        from concilium.application.scheduling.exact_levers import SCHEMA, evaluate_levers

        context = self._counterfactual_context(project_id, version)
        if isinstance(context, dict):
            return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": [context]}
        canonical, rerun = context
        return evaluate_levers(canonical, rerun)

    def _find_run(self, project: ProjectHandle, run_id: str) -> dict[str, Any] | None:
        runs = project.read_json(self._files.runs, [])
        if not isinstance(runs, list):
            return None
        for run in runs:
            if run.get("run_id") == run_id:
                return run
        return None

    def _update_run(self, project: ProjectHandle, run_id: str, patch: dict[str, Any]) -> None:
        with self._lock:
            runs = project.read_json(self._files.runs, [])
            if not isinstance(runs, list):
                runs = []
            for index, run in enumerate(runs):
                if run.get("run_id") != run_id:
                    continue
                updated = dict(run)
                updated.update(patch)
                runs[index] = updated
                project.write_json(self._files.runs, runs)
                return

    def _resolve_catalog_via_runtime(
        self,
        project: ProjectHandle,
        version: str,
        run_id: str,
        run: dict[str, Any],
        runtime: Any,
    ) -> dict[str, Any]:
        """Resolve o catálogo compacto via runtime (caminho de produção)."""
        contexto = runtime.load_contexto(project.meta["contexto_id"])
        use_strict_catalog_baseline = bool(run.get("use_strict_catalog_baseline", False))
        canonical = project.load_canonical(version)
        eap_cpu_ids: set[str] | None = None
        if canonical and canonical.eap:
            eap_cpu_ids = {item.cpu_id for item in canonical.eap if item.cpu_id}

        resolved, provenance = runtime._load_resolved_catalog_with_provenance(
            contexto.catalogo_id,
            contexto.jurisdicao_id,
            project,
            version,
            strict_baseline=use_strict_catalog_baseline,
        )
        if eap_cpu_ids is not None:
            resolved["cpus"] = [c for c in resolved.get("cpus", []) if c.get("codigo") in eap_cpu_ids]

        return {
            "run_id": run_id,
            "version": version,
            "catalogo_id": contexto.catalogo_id,
            "jurisdicao_id": contexto.jurisdicao_id,
            "resolved_at": self._now_iso(),
            "catalogo_base_origem": provenance.get("catalogo_base_origem"),
            "catalogo_base_hash": provenance.get("catalogo_base_hash"),
            "use_strict_catalog_baseline": use_strict_catalog_baseline,
            "resolution_trace": provenance.get("resolution_trace", {}),
            "items": {
                "cpus": resolved.get("cpus", []),
                "insumos": resolved.get("insumos", []),
                "producoes": resolved.get("producoes", []),
            },
        }

    def _resolve_catalog_fallback(
        self,
        version: str,
        run_id: str,
        project_catalog: Any,
        catalogo_base_origem_local: str,
    ) -> dict[str, Any]:
        """Fallback: usa o catálogo local do projeto (ex.: ambientes de teste sem runtime)."""
        catalog = (
            project_catalog
            if isinstance(project_catalog, dict) and project_catalog
            else {"cpus": [], "insumos": [], "producoes": []}
        )
        return {
            "run_id": run_id,
            "version": version,
            "resolved_at": self._now_iso(),
            "catalogo_base_origem": catalogo_base_origem_local,
            "catalogo_base_hash": None,
            "items": {
                "cpus": catalog.get("cpus", []),
                "insumos": catalog.get("insumos", []),
                "producoes": catalog.get("producoes", []),
            },
        }

    def _persist_resolved_catalog(
        self,
        project: ProjectHandle,
        version: str,
        run_id: str,
        runtime: Any,
    ) -> None:
        """ADR-066 §F4: persist compact resolved catalog for run immutability.

        Tries to resolve via runtime first; falls back to project-local
        benchmark_reference.catalog so the file is always written even in
        test environments where the runtime does not implement catalog methods.
        """
        try:
            run = self._find_run(project, run_id) or {}

            # Determine project catalog baseline from local file (no runtime needed)
            benchmark_ref = project.read_json("benchmark_reference.json", {})
            _project_catalog = benchmark_ref.get("catalog") if isinstance(benchmark_ref, dict) else None
            _has_project_catalog = isinstance(_project_catalog, dict) and bool(_project_catalog)
            catalogo_base_origem_local = "project_reference" if _has_project_catalog else "master"

            try:
                payload = self._resolve_catalog_via_runtime(project, version, run_id, run, runtime)
            except Exception:
                # Fallback: use project-local catalog (e.g. test environments without
                # runtime catalog support, or contexts where contexto is unavailable)
                payload = self._resolve_catalog_fallback(version, run_id, _project_catalog, catalogo_base_origem_local)

            project.write_json(f"{version}/resolved_catalog.json", payload)
            self._update_run(
                project,
                run_id,
                {
                    "catalogo_base_origem": payload.get("catalogo_base_origem"),
                    "catalogo_base_hash": payload.get("catalogo_base_hash"),
                },
            )
        except Exception:
            pass  # best-effort: run must not fail because of resolved_catalog persistence

    @staticmethod
    def _load_json_from_line(line: str) -> dict[str, Any]:
        import json

        return json.loads(line)

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(UTC).isoformat()
