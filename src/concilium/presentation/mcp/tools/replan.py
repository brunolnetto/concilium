"""Ferramentas MCP de Replanejamento e Simulação — ADR-037 / ADR-101 F4."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from concilium.application.scheduling.exact_financial_view import build_exact_financial_view, compact_view
from concilium.infrastructure.auth.permission_guard import permission


def _pipeline_service() -> Any:
    from concilium.application.services.pipeline_service import PipelineService
    from concilium.application.services.project.audit_service import AuditService
    from concilium.presentation.mcp._context import _project_repository, _runtime

    return PipelineService(_project_repository(), AuditService(), runtime_factory=_runtime)


def _canonical_ativo(store: Any) -> tuple[Any, str | None]:
    """``(canonical, version)``: the active plan's canonical (no run version) or the flat one."""
    from concilium.presentation.mcp.tools.escopo import _resolve_escopo_id

    try:
        es = store.escopo(_resolve_escopo_id(store, None))
        active = es.active_plan()
        if active is not None:
            canonical = es.plan(active.plano_id).load_canonical()
            if canonical is not None:
                return canonical, None
    except Exception:
        pass
    version = store.current_version()
    return store.load_canonical(), version


def simular_alavanca(
    store: Any, project_id: str, tipo: str, parametros: Any, service_factory: Any = None
) -> dict[str, Any]:
    """P23 N32 (#267): the call translated into an N29 lever and evaluated by N30; nothing is persisted."""
    from concilium.application.scheduling.exact_counterfactual import (
        MENSAGENS,
        alavanca_da_simulacao,
        nao_avaliado,
    )

    canonical, version = _canonical_ativo(store)
    if canonical is None:
        return {"erro": f"Canonical não encontrado para projeto '{project_id}'."}
    traducao = alavanca_da_simulacao(tipo, parametros)
    pedida = {"tipo": tipo, "parametros": parametros}
    if traducao["alavanca"] is None:
        contrafactual = nao_avaliado(pedida, traducao["motivos"])
    elif version is None:
        motivo = {"code": "SEM_RUN", "message": MENSAGENS["SEM_RUN"],
                  "detail": "plano ativo: o avaliador N30 só reexecuta uma versão produzida por um run"}
        contrafactual = nao_avaliado(traducao["alavanca"], [motivo])
    else:
        service = (service_factory or _pipeline_service)()
        contrafactual = service.evaluate_counterfactual(project_id, version, traducao["alavanca"])
    return {
        "tipo": tipo,
        "alavanca": traducao["alavanca"],
        "contrafactual": contrafactual,
        "financeiro_exato_atual": compact_view(build_exact_financial_view(canonical)),
        "nota": "Simulação exata em memória (P23 N30/N32); nada é persistido. Para aplicar, use disparar_pipeline.",
    }


def register(server: FastMCP) -> None:
    """Registra as ferramentas consolidadas de replanejamento."""

    @server.tool()
    @permission("project:read")
    def consultar_ponto_equilibrio(project_id: str) -> dict[str, Any]:
        """Ponto de equilíbrio por item do plano atual (P23 N24, #257).

        Exato, derivado sob demanda: por item, custo exato (N20) × envelope de catálogo
        (N22), gap, razão R_i com estado, alocação (standby + mob/desmob) e PUs; sem as
        visões exatas, ``NOT_EVALUATED`` com os motivos. A decomposição do gap é #258.
        """
        try:
            from concilium.presentation.mcp._context import _project
            from concilium.presentation.mcp.tools.escopo import _resolve_escopo_id

            store = _project(project_id)
            canonical = None
            try:
                eid = _resolve_escopo_id(store, None)
                es = store.escopo(eid)
                active = es.active_plan()
                if active is not None:
                    canonical = es.plan(active.plano_id).load_canonical()
            except Exception:
                canonical = None
            if canonical is None:
                canonical = store.load_canonical()
            if canonical is None:
                return {"erro": f"Canonical não encontrado para projeto '{project_id}'."}

            from concilium.application.scheduling.exact_break_even import build_exact_break_even

            return {
                "ponto_equilibrio": build_exact_break_even(canonical),
                "financeiro_exato": compact_view(build_exact_financial_view(canonical)),
            }
        except Exception as exc:
            return {"erro": f"Erro ao consultar ponto de equilíbrio: {exc}"}

    @server.tool()
    @permission("project:run")
    def simular_cenario_replan(
        project_id: str,
        tipo: str,
        parametros: dict[str, Any],
        incluir_indiretos: bool = True,
    ) -> dict[str, Any]:
        """Simula o efeito exato de uma alavanca de plano (P23 N30/N32, #267), sem persistir nada.

        Reexecuta em memória as skills 04 → 06 da versão corrente com a alavanca aplicada e
        devolve os deltas exatos de custo, preço e catálogo e os gates P21 do cenário. Para o
        estado atual use ``consultar_ponto_equilibrio``; para o ranking, a rota ``alavancas-exatas``.

        Tipos (N32.1):
          - ``lever_adjust`` (app diagnostico-pe): ``horas_dia``/``dias_semana`` (0 = inalterado)
            viram a alavanca ``jornada``; ``fator_equipes`` ≠ 1 é a alavanca ``equipe``, ainda
            ``NOT_EVALUATED`` (sem transformação exata).
          - ``jornada``, ``inicio`` (``deslocamento_dias``) e demais alavancas de N29: os
            ``parametros`` vão sem tradução ao avaliador.

        Para replanejamento definitivo, use ``disparar_pipeline`` após confirmar os parâmetros.
        """
        try:
            from concilium.presentation.mcp._context import _project

            return simular_alavanca(_project(project_id), project_id, tipo, parametros)
        except Exception as exc:
            return {"erro": f"Erro ao simular cenário: {exc}"}

    # ADR-101: _meta.ui para MCP Apps (Fase 1)
    _ui_metas = {
        "simular_cenario_replan": {"ui": {"resourceUri": "ui://concilium/diagnostico-pe", "permissions": []}},
    }
    for tool_name, meta in _ui_metas.items():
        try:
            tool = server._tool_manager._tools.get(tool_name)
            if tool is not None:
                tool.meta = meta
        except Exception:
            pass
