"""Ferramentas MCP de Replanejamento e Simulação — ADR-037 / ADR-101 F4."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from concilium.application.scheduling.exact_financial_view import build_exact_financial_view, compact_view
from concilium.infrastructure.auth.permission_guard import permission


def _lever_prod_factor(canonical: Any, parametros: dict) -> tuple[float, float, float, float]:
    """Resolve fator_equipes, novos horas/dia e dias/semana, e o prod_factor resultante."""
    fator_eq = float(parametros.get("fator_equipes", 1.0))
    horas_dia = int(parametros.get("horas_dia", 0)) or None
    dias_sem = int(parametros.get("dias_semana", 0)) or None

    regime = getattr(canonical, "projeto", None)
    regime = getattr(regime, "regime_trabalho", None) if regime else None
    base_horas = float(getattr(regime, "horas_dia", 8) or 8)
    base_dias = float(getattr(regime, "dias_semana", 6) or 6)

    horas_novo = float(horas_dia) if horas_dia else base_horas
    dias_novo = float(dias_sem) if dias_sem else base_dias

    prod_factor = (fator_eq * horas_novo * dias_novo) / (1.0 * base_horas * base_dias)
    return fator_eq, horas_novo, dias_novo, prod_factor








def _pe_nao_avaliado() -> dict[str, Any]:
    """Bloco NOT_EVALUATED do ponto de equilíbrio (#223): sem custos, PUs, gaps nem frentes."""
    from concilium.application.scheduling.exact_financial_document import analise_nao_avaliada

    bloco = analise_nao_avaliada("simulacao_pe")
    return {"status": bloco["status"], "reason": bloco["motivo"], "rebuild_issue": bloco["rebuild_issue"]}


def _simular_lever_adjust(canonical: Any, parametros: dict) -> dict:
    """Parâmetros aplicados de um ajuste de levers, sem estimativa financeira (#223).

    O efeito sobre custos e frentes equivalentes (razão de custo sobre o catálogo)
    vinha do ponto de equilíbrio legado: NOT_EVALUATED até #267 (o PE exato é N24, #257).
    """
    fator_eq, horas_novo, dias_novo, prod_factor = _lever_prod_factor(canonical, parametros)
    return {
        "tipo": "lever_adjust",
        "parametros_aplicados": {
            "fator_equipes": fator_eq,
            "horas_dia_novo": horas_novo,
            "dias_semana_novo": dias_novo,
            "prod_factor": round(prod_factor, 4),
        },
        "ponto_equilibrio": _pe_nao_avaliado(),
        "financeiro_exato_atual": compact_view(build_exact_financial_view(canonical)),
        "financeiro_exato_estimado": {
            "status": "NOT_EVALUATED",
            "reason": "A simulação linear de levers não produz preço nem gates exatos; reexecute o pipeline.",
            "rebuild_issue": 229,
        },
        "nota": "Para resultado definitivo use disparar_pipeline após aplicar parâmetros.",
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
        """[DEPRECATED] Simula o impacto de mudanças de levers operacionais sem re-executar o pipeline.

        **Depreciada** — para consultar o estado atual (sem simular ajuste de
        levers) use ``consultar_ponto_equilibrio``. Esta tool permanece apenas
        para o fluxo de simulação de levers do app ``diagnostico-pe``; não usar
        para leitura de baseline.

        Tipos suportados:
          - ``lever_adjust``: ajuste de fator_equipes, horas_dia, dias_semana. Não estima margem
            (#221): devolve a visão financeira exata atual e ``financeiro_exato_estimado``
            NOT_EVALUATED.

        Para replanejamento definitivo, use ``disparar_pipeline`` após confirmar os parâmetros.
        """
        try:
            # ProjectService() sem dependências quebrava com TypeError (e o método
            # load_canonical_latest nunca existiu) — o except genérico abaixo mascarava
            # a tool inteira como "Erro ao simular cenário". Usa o mesmo padrão de
            # resolução escopo→plano das tools irmãs (analise.py), com fallback flat.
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

            if tipo == "lever_adjust":
                return _simular_lever_adjust(canonical, parametros)

            return {
                "erro": f"Tipo '{tipo}' não suportado. Use 'lever_adjust'.",
                "tipos_suportados": ["lever_adjust"],
            }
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
