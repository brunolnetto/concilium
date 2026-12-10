"""Relatório executivo consolidado — absorvido de 15-relatorio-executivo (NEP-041 Fase 1).

Gera RelatorioCriticidade, RelatorioSensibilidade, RelatorioIntervencao e o
BridgeWaterfall como estágio interno do skill 09. Originalmente em skill-15,
agora computado dentro de 09 para eliminar o passo intermediário (ADR-026).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from concilium.domain.models.artifact import ArtifactEnvelope, ArtifactKind
from concilium.domain.models.canonical import ValidacaoItem
from concilium.domain.models.reports import (
    BridgeWaterfall,
    EixoIntervencao,
    FinanceiroExatoRelatorio,
    ItemCriticidadeRelatorio,
    ItemSensibilidade,
    RelatorioCriticidade,
    RelatorioIntervencao,
    RelatorioSensibilidade,
)

_CREATED_BY = "09-relatorio-e-artefatos"


def _rre_estado_exato(canonical_in: Any) -> tuple[FinanceiroExatoRelatorio, str]:
    """(financeiro_exato, gates_p21) da visão exata (#223) — sem semáforo nem margem."""
    from concilium.application.scheduling.exact_financial_view import AVALIADO, build_exact_financial_view

    view = build_exact_financial_view(canonical_in)
    if view.get("status") != AVALIADO:
        return "NAO_AVALIADO", "NAO_AVALIADO"
    return "AVALIADO", str((view.get("gates") or {}).get("status") or "UNKNOWN")


def _rre_build_criticidade(ccr, proj, now) -> tuple:
    """Builds RelatorioCriticidade from the exact cost criticality (P23 N21, #228), its artifact
    and validation, or (None, None, None). Fora de AVALIADO: sem itens, com os motivos."""
    if not ccr:
        return None, None, None
    itens_crit = []
    for prof in getattr(ccr, "atividades", []) or []:
        itens_crit.append(
            ItemCriticidadeRelatorio(
                atividade_id=str(prof.atividade_id),
                descricao="",
                classificacao=prof.classe,
                pareto_frontier=bool(prof.pareto_frontier),
                custo_share=float(prof.custo.valor_raw),
                duracao_share=float(prof.duracao.valor_raw),
                custo_share_exato=prof.custo.valor_exato,
                recurso_status="CONSTRANGIDO" if prof.recurso.valor_raw > 0 else "LIVRE",
            )
        )
    relatorio = RelatorioCriticidade(
        projeto_id=str(proj.id),
        versao=str(proj.revisao),
        gerado_em=now,
        itens=itens_crit,
        status=getattr(ccr, "status", "NOT_EVALUATED"),
        motivos=list(getattr(ccr, "motivos", []) or []),
    ).calcular_estatisticas()
    artifact = ArtifactEnvelope.create(
        payload=relatorio,
        kind=ArtifactKind.RELATORIO_CRITICIDADE,
        schema_name="RelatorioCriticidade",
        schema_version="1.0.0",
        created_by=_CREATED_BY,
    )
    validacao = ValidacaoItem(
        codigo="VAL-REX-CRIT",
        status="OK",
        mensagem=(
            f"Criticidade: {relatorio.total_A_mais} A+, {relatorio.total_A} A."
            if relatorio.status == "AVALIADO"
            else "Criticidade de custo não avaliada (P23 N21): sem custo exato por atividade."
        ),
    )
    return relatorio, artifact, validacao


def _rre_build_sensibilidade(rp, proj, now, financeiro_exato: FinanceiroExatoRelatorio, gates_p21: str) -> tuple:
    """Builds RelatorioSensibilidade (#223: estado exato; efeito dos levers NOT_EVALUATED até #229)."""
    passos = []
    oportunidades = []
    _TIPO_TO_LEVER = {
        "CRONOGRAMA": "REDUCE_DURATION",
        "EQUIPES": "ADD_TEAMS",
        "RECURSOS": "EXPAND_POOL",
        "ESCOPO": "REVIEW_BDI",
        "BDI": "REVIEW_BDI",
    }
    for sugestao in getattr(rp, "sugestoes", []) if rp else []:
        raw_tipo = getattr(sugestao, "tipo", "BDI")
        item = ItemSensibilidade(
            lever_tipo=_TIPO_TO_LEVER.get(raw_tipo, raw_tipo),
            lever_checkpoint=str(getattr(sugestao, "checkpoint", "")),
            confianca=getattr(sugestao, "confianca", "MEDIA"),
            atividades_afetadas=list(getattr(sugestao, "atividades_afetadas", [])),
        )
        (passos if gates_p21 == "FAIL" else oportunidades).append(item)
    relatorio = RelatorioSensibilidade(
        projeto_id=str(proj.id),
        versao=str(proj.revisao),
        gerado_em=now,
        financeiro_exato=financeiro_exato,
        gates_p21=gates_p21,
        passos_repair=passos,
        oportunidades=oportunidades,
    )
    artifact = ArtifactEnvelope.create(
        payload=relatorio,
        kind=ArtifactKind.RELATORIO_SENSIBILIDADE,
        schema_name="RelatorioSensibilidade",
        schema_version="2.0.0",
        created_by=_CREATED_BY,
    )
    validacao = ValidacaoItem(
        codigo="VAL-REX-SENS",
        status="OK",
        mensagem=(
            f"Sensibilidade: {len(relatorio.passos_repair)} repair, {len(relatorio.oportunidades)} oport. "
            f"(financeiro {financeiro_exato}, gates P21 {gates_p21}; efeito dos levers não avaliado — #229)."
        ),
    )
    return relatorio, artifact, validacao


def _rre_oport_eixo(oport) -> EixoIntervencao:
    """Builds an EixoIntervencao from a psr opportunity."""
    l_tipo = str(getattr(oport.lever, "tipo", "")) if getattr(oport, "lever", None) else ""
    confianca = getattr(oport, "confianca", "MEDIA") if hasattr(oport, "confianca") else "MEDIA"
    return EixoIntervencao(
        nome=f"Oportunidade {l_tipo}",
        confianca=confianca,
        risco=getattr(oport, "risco", "BAIXO"),
        levers_combinados=[l_tipo] if l_tipo else [],
    )


def _rre_build_intervencao(psr, proj, now, financeiro_exato: FinanceiroExatoRelatorio, gates_p21: str) -> tuple:
    """Builds RelatorioIntervencao (#223: estado exato; sem semáforo nem margem estimada)."""
    eixos = []
    fronteira = []
    repair_path = getattr(psr, "repair_path", None) if psr else None
    if repair_path:
        e_rep = EixoIntervencao(
            nome="Repair (gates P21 FAIL → PASS)",
            prazo_delta_dias=getattr(repair_path, "prazo_delta_dias", None),
            confianca=getattr(repair_path, "confianca", "MEDIA"),
            risco=getattr(repair_path, "risco", "MEDIO"),
            levers_combinados=[str(getattr(s, "tipo", "")) for s in getattr(repair_path, "steps", [])],
        )
        eixos.append(e_rep)
        fronteira.append(e_rep)
    for oport in getattr(psr, "oportunidades", []) if psr else []:
        eixos.append(_rre_oport_eixo(oport))
    recomendacao = fronteira[0] if fronteira else (eixos[0] if eixos else None)
    relatorio = RelatorioIntervencao(
        projeto_id=str(proj.id),
        versao=str(proj.revisao),
        gerado_em=now,
        financeiro_exato=financeiro_exato,
        gates_p21=gates_p21,
        eixos_intervencao=eixos,
        fronteira_pareto=fronteira,
        recomendacao_primaria=recomendacao,
    )
    artifact = ArtifactEnvelope.create(
        payload=relatorio,
        kind=ArtifactKind.RELATORIO_INTERVENCAO,
        schema_name="RelatorioIntervencao",
        schema_version="2.0.0",
        created_by=_CREATED_BY,
    )
    rec_nome = recomendacao.nome if recomendacao else "Nenhuma"
    validacao = ValidacaoItem(
        codigo="VAL-REX-INT",
        status="OK",
        mensagem=f"Intervenção: Recomendação '{rec_nome}'.",
    )
    return relatorio, artifact, validacao


def _rre_build_bridge_waterfall(bridge_analysis: dict, limitacao_clima_n4: Any = None) -> dict:
    """Monta o dict do artefato BridgeWaterfall (extraído para ser testável isoladamente).

    Args:
        limitacao_clima_n4: `Resultado.limitacao_clima_n4` (issue #124) quando presente —
            documenta no artefato que o gap climático diagnosticado (N3) não é cobrado em N4.
    """
    n1 = bridge_analysis.get("nivel_1_catalogo_base", 0)
    n2 = bridge_analysis.get("nivel_2_catalogo_escalado", 0)
    n3 = bridge_analysis.get("nivel_3_catalogo_normalizado", 0)
    n4 = bridge_analysis.get("nivel_4_operacional")
    status_bridge = bridge_analysis.get("status_alerta", "SEM_DADOS")
    delta_real = bridge_analysis.get("delta_real_abs")
    delta_pct = bridge_analysis.get("delta_real_percentual")
    waterfall = {
        "nota_metodologica": (
            "ADR-039 The Bridge: N1=catálogo base puro | "
            "N2=escalado por quantização de frentes (overhead de escala) | "
            "N3=normalizado por praticabilidade climática (parada forçada por chuva) | "
            "N4=custo operacional real medido. "
            "O delta real (N4−N3) isola a ineficiência gestional genuína, "
            "separada de causas estruturais não controláveis pelo orçamentista. "
            "Glossário de eficiência (ADR-124): a fase de PLANEJAMENTO usa "
            "η_plan = η_clima · δ (praticabilidade climática × calendário); os fatores "
            "η_s (alocação) e η_w (gestão) pertencem à fase de CONTROLE e só têm conteúdo "
            "diagnóstico com dados de execução real."
        ),
        "niveis": {
            "N1_catalogo_base": round(n1, 2),
            "N2_catalogo_escalado": round(n2, 2),
            "N3_catalogo_normalizado": round(n3, 2),
            "N4_operacional_real": round(n4, 2) if n4 is not None else None,
        },
        "desvios": {
            "desvio_escala_abs": bridge_analysis.get("desvio_escala_abs"),
            "desvio_clima_abs": bridge_analysis.get("desvio_clima_abs"),
            "delta_estrutural_abs": bridge_analysis.get("delta_estrutural_abs"),
            "delta_real_abs": delta_real,
            "delta_real_pct": delta_pct,
        },
        "fatores": {
            "fator_quantizacao": bridge_analysis.get("fator_quantizacao"),
            "fator_praticabilidade": bridge_analysis.get("fator_praticabilidade"),
        },
        "status_alerta": status_bridge,
    }
    # Issue #124: torna explícito, no artefato voltado ao usuário final, que o gap
    # climático diagnosticado (N3) nunca é cobrado no custo operacional real (N4).
    if limitacao_clima_n4 is not None:
        waterfall["limitacao_clima_n4"] = {
            "gap_praticabilidade_abs": limitacao_clima_n4.gap_praticabilidade_abs,
            "cobrado_no_custo_operacional": limitacao_clima_n4.cobrado_no_custo_operacional,
            "mensagem": limitacao_clima_n4.mensagem,
        }
    return waterfall


def _rre_build_bridge(bridge_analysis, proj, now, limitacao_clima_n4: Any = None) -> tuple:
    """Builds bridge waterfall artifact and validation.

    Args:
        limitacao_clima_n4: `Resultado.limitacao_clima_n4` (issue #124) quando presente —
            documenta no artefato que o gap climático diagnosticado (N3) não é cobrado em N4.
    """
    if not (bridge_analysis and isinstance(bridge_analysis, dict)):
        validacao = ValidacaoItem(
            codigo="VAL-REX-BRIDGE",
            status="AVISO",
            mensagem=(
                "Bridge Analysis ausente — execute a consolidação financeira "
                "(06-resultado-financeiro/_consolidacao) antes."
            ),
        )
        return None, validacao
    n4 = bridge_analysis.get("nivel_4_operacional")
    status_bridge = bridge_analysis.get("status_alerta", "SEM_DADOS")
    delta_pct = bridge_analysis.get("delta_real_percentual")
    n1 = bridge_analysis.get("nivel_1_catalogo_base", 0)
    n2 = bridge_analysis.get("nivel_2_catalogo_escalado", 0)
    n3 = bridge_analysis.get("nivel_3_catalogo_normalizado", 0)
    waterfall = _rre_build_bridge_waterfall(bridge_analysis, limitacao_clima_n4)
    # NEP-041 Fase 1: como estágio interno do skill de saída (09), um bridge VERMELHO
    # é um achado diagnóstico a reportar — não uma falha de geração de relatório.
    # Mantém-se como AVISO (visível) em vez de ERRO (que bloquearia o nó terminal).
    status_val = "OK" if status_bridge in ("VERDE", "SEM_DADOS") else "AVISO"
    n4_str = f" → N4={n4:,.0f}" if n4 is not None else ""
    delta_str = f" | Δreal={delta_pct:+.1f}%" if delta_pct is not None else ""
    validacao = ValidacaoItem(
        codigo="VAL-REX-BRIDGE",
        status=status_val,
        mensagem=(f"Bridge {status_bridge}: N1={n1:,.0f} → N2={n2:,.0f} → N3={n3:,.0f}{n4_str}{delta_str}"),
    )
    artifact = ArtifactEnvelope.create(
        payload=BridgeWaterfall.model_validate(waterfall),
        kind=ArtifactKind.RELATORIO_EXECUTIVO,
        schema_name="BridgeWaterfall",
        schema_version="1.0.0",
        created_by=_CREATED_BY,
    )
    return artifact, validacao


def build_relatorio_executivo(canonical_in: Any) -> tuple[dict, list, list]:
    """NEP-041 Fase 1: computa os relatórios executivos como estágio interno de 09.

    Returns:
        (canonical_update, artifacts, validacoes) — onde canonical_update tem as
        chaves relatorio_criticidade/sensibilidade/intervencao para model_copy.
    """
    now = datetime.now(UTC)
    proj = canonical_in.projeto
    resultado = canonical_in.resultado
    artifacts: list = []
    validacoes: list[ValidacaoItem] = []
    financeiro_exato, gates_p21 = _rre_estado_exato(canonical_in)

    relatorio_crit, art_crit, val_crit = _rre_build_criticidade(canonical_in.cost_criticality_report, proj, now)
    if art_crit is not None:
        artifacts.append(art_crit)
        validacoes.append(val_crit)
    relatorio_sens, art_sens, val_sens = _rre_build_sensibilidade(
        canonical_in.replan_suggestions, proj, now, financeiro_exato, gates_p21
    )
    artifacts.append(art_sens)
    validacoes.append(val_sens)
    relatorio_int, art_int, val_int = _rre_build_intervencao(
        canonical_in.plan_space_result, proj, now, financeiro_exato, gates_p21
    )
    artifacts.append(art_int)
    validacoes.append(val_int)
    _limitacao_clima_n4 = getattr(resultado, "limitacao_clima_n4", None) if resultado else None
    art_bridge, val_bridge = _rre_build_bridge(canonical_in.bridge_analysis, proj, now, _limitacao_clima_n4)
    if art_bridge is not None:
        artifacts.append(art_bridge)
    validacoes.append(val_bridge)

    canonical_update = {
        "relatorio_criticidade": relatorio_crit,
        "relatorio_sensibilidade": relatorio_sens,
        "relatorio_intervencao": relatorio_int,
    }
    return canonical_update, artifacts, validacoes
