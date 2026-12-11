"""Skill 10 — Adapter de Saída (gera JSON + Excel .xlsm) — seção RESULTADO e montagem do relatório."""

from datetime import UTC, datetime
from typing import Any

from concilium.domain.models.canonical._pool_recursos import (
    CAMPOS_DINHEIRO_LEGADO_INSTANCIA,
    CAMPOS_DINHEIRO_LEGADO_RESUMO,
)

from ._compressao_cronograma import (  # ty: ignore[import-not-found]
    _rra_build_compressao_cronograma,
    _rra_build_decomposicao_pool,
)


def _rra_build_resultado_section(
    canonical_in: Any,
    benchmark_reference_projection: dict[str, Any] | None = None,
) -> dict:
    """Seção RESULTADO do relatório: só a visão financeira exata (#222).

    Sem visão avaliada, a seção traz apenas os motivos — nenhum número legado
    (``venda``/``custo``/``margem_pct``/``status_margem``) é lido.
    """
    from concilium.application.scheduling.exact_financial_document import resultado_section

    return resultado_section(canonical_in, benchmark_reference_projection)


# Campos de margem legada dos relatórios executivos (semáforo, margem (P − C)/P e
# deltas de margem): omitidos do documento (#222); os modelos são remodelados em #223.
_CAMPOS_MARGEM_LEGADA = frozenset(
    {
        "status_margem",
        "status_entrada",
        "margem_entrada",
        "margem_alvo_min",
        "margem_pos_repair",
        "delta_margem",
        "margem_estimada",
    }
)


def _sem_margem_legada(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _sem_margem_legada(v) for k, v in obj.items() if k not in _CAMPOS_MARGEM_LEGADA}
    if isinstance(obj, list):
        return [_sem_margem_legada(v) for v in obj]
    return obj


def _rra_build_actionable_insights(canonical_in: Any) -> dict:
    """Builds ACTIONABLE_INSIGHTS dict, sem os campos de margem legada (#222)."""

    def _dump(obj: Any) -> Any:
        return _sem_margem_legada(obj.model_dump(mode="json")) if obj else None

    return {
        "criticidade": _dump(canonical_in.relatorio_criticidade),
        "sensibilidade": _dump(canonical_in.relatorio_sensibilidade),
        "intervencao": _dump(canonical_in.relatorio_intervencao),
        "campos_legados_omitidos": sorted(_CAMPOS_MARGEM_LEGADA),
    }


def _rra_build_relatorio(
    canonical_in: Any,
    proj: Any,
    res: Any,
    planejamento_rows: list,
    equipe_rows: list,
    indireto_rows: list,
    graficos: Any,
    eap_by_item_id: dict,
    project_months: list,
    benchmark_mode: bool = False,
    benchmark_reference_projection: dict[str, Any] | None = None,
) -> dict:
    """Assembles the full relatorio dict."""
    from concilium.application.scheduling.exact_break_even import build_exact_break_even
    resultado_section = _rra_build_resultado_section(canonical_in, benchmark_reference_projection)
    ponto_equilibrio = build_exact_break_even(canonical_in)
    # P23 N25 (#258): decomposição exata do gap; sem a visão N24, os motivos dela.
    decomposicao = ponto_equilibrio.get("decomposicao") or {
        "status": ponto_equilibrio["status"],
        "motivos": ponto_equilibrio.get("motivos", []),
    }
    validacoes_pipeline = [{"codigo": v.codigo, "status": v.status, "mensagem": v.mensagem} for v in res.validacoes]
    return {
        "meta": {
            "gerado_em": datetime.now(UTC).isoformat(),
            "framework": "concilium",
            "adapter": "relatorio_validacao_v1",
            "nota": "Relatório de validação na ausência do template .xlsm original.",
        },
        "resumo": {
            "projeto": proj.nome,
            "tipo_obra": proj.tipo_obra,
            "localizacao": (
                f"lat={proj.localizacao.lat:.5f}, lng={proj.localizacao.lng:.5f}"
                if hasattr(proj.localizacao, "lat")
                else proj.localizacao
            ),
            "periodo": f"{proj.data_inicio} -> {proj.data_termino}",
            "status": proj.status,
        },
        "PLANEJAMENTO": planejamento_rows,
        "EQUIPE": equipe_rows,
        "analise_composicional": decomposicao.get("itens", []),
        "analise_composicional_status": {k: v for k, v in decomposicao.items() if k != "itens"},
        "INDIRETOS": indireto_rows,
        "RESULTADO": resultado_section,
        "GRAFICOS": graficos,
        # #257 (P23 N24): ponto de equilíbrio por item exato, derivado sob demanda; sem a visão
        # exata, nenhuma linha e o bloco NOT_EVALUATED com os motivos.
        "ponto_equilibrio": ponto_equilibrio.get("itens", []),
        "ponto_equilibrio_status": {k: v for k, v in ponto_equilibrio.items() if k != "itens"},
        # NEP-042 D4 → #257 (P23 N23.2/N24): PU de catálogo e PU operacional exatos por item;
        # a camada "operacional autônoma" foi removida (contrafactual sem ledger).
        "PRECO_UNITARIO_TRES_CAMADAS": [
            {k: row[k] for k in ("item", "quantidade", "pu_catalogo", "pu_operacional")}
            for row in ponto_equilibrio.get("itens", [])
        ],
        "PRECO_UNITARIO_TRES_CAMADAS_status": {
            "status": ponto_equilibrio["status"],
            "motivos": ponto_equilibrio.get("motivos", []),
            "camadas": ["pu_catalogo", "pu_operacional"],
            "camada_autonoma": "REMOVIDA (P23 N23.2: contrafactual sem ledger)",
        },
        "ACTIONABLE_INSIGHTS": _rra_build_actionable_insights(canonical_in),
        "validacoes_pipeline": validacoes_pipeline,
        # ADR-077: mapa instancial de utilização
        # #234 (W5): sem os campos de dinheiro legado; o custo do pool é o exato (decomposicao_pool).
        "resumo_utilizacao_contratos": [
            r.model_dump(exclude=set(CAMPOS_DINHEIRO_LEGADO_RESUMO))
            for r in (canonical_in.resumo_utilizacao_contratos or [])
        ],
        "instancias_recurso": [
            i.model_dump(exclude=set(CAMPOS_DINHEIRO_LEGADO_INSTANCIA)) for i in (canonical_in.instancias_recurso or [])
        ],
        # ADR-086: decomposição explorável de pool (faces físicas + causais + narrativa honesta)
        "decomposicao_pool": _rra_build_decomposicao_pool(canonical_in),  # #232: pool exato (P23 N19)
        # ADR-078: pré-processamento estrutural de compartilhamento
        "relatorio_oportunidades": (
            canonical_in.relatorio_oportunidades.model_dump() if canonical_in.relatorio_oportunidades else None
        ),
        # NEP-038: análise de compressão de cronograma por k-scaling
        "COMPRESSAO_CRONOGRAMA": _rra_build_compressao_cronograma(canonical_in),
    }
