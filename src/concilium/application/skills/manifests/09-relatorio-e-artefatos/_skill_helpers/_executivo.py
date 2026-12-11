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
    """Builds RelatorioSensibilidade (#223: estado exato; efeito dos levers sob demanda, P23 N31)."""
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
            f"(financeiro {financeiro_exato}, gates P21 {gates_p21}; efeito dos levers sob demanda — P23 N31)."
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


_NOTA_PONTE = (
    "Ponte exata N1→N4 (ADR-039 reconstruída como P23 N28, #226): N1 = custo de catálogo; "
    "N2 = N1 + estrutural (tarifa e consumíveis contra o catálogo); N3 = N2 + circunstancial "
    "(jornada, calendário, clima e fechamento desta obra); N4 = N3 + alocação (standby e "
    "mob/desmob do pool) = custo exato. Racionais exatos. O catálogo é a referência imutável "
    "(P23 N27): nenhum degrau é um ajuste de catálogo. O antigo delta de gestão exige execução "
    "realizada e não existe no plano."
)


def _rre_build_bridge_waterfall(ponte: dict) -> dict:
    """Payload do artefato BridgeWaterfall a partir da ponte exata N28."""
    if ponte.get("status") != "AVALIADO":
        return {"nota_metodologica": _NOTA_PONTE, "status": "NOT_EVALUATED",
                "motivos": [dict(m) for m in ponte.get("motivos") or []]}
    return {
        "nota_metodologica": _NOTA_PONTE,
        "status": "AVALIADO",
        "niveis": dict(ponte["niveis"]),
        "degraus": [dict(d) for d in ponte["degraus"]],
        "razao": ponte["razao"],
        "estado": ponte["estado"],
    }


def _rre_build_bridge(ponte: dict, proj, now) -> tuple:
    """Artefato BridgeWaterfall exato (P23 N28) e a sua validação.

    Sempre há artefato: não avaliada, ele carrega os motivos (AVISO). Avaliada, a validação é
    OK quando N4/N1 está na faixa OK de N24 e AVISO fora dela — achado diagnóstico, nunca ERRO
    (NEP-041: o nó terminal não falha por isso).
    """
    waterfall = _rre_build_bridge_waterfall(ponte)
    if waterfall["status"] != "AVALIADO":
        motivos = "; ".join(str(m.get("message") or m.get("code")) for m in waterfall["motivos"]) or "sem motivo"
        validacao = ValidacaoItem(
            codigo="VAL-REX-BRIDGE", status="AVISO", mensagem=f"Ponte N1→N4 não avaliada (P23 N28): {motivos}"
        )
    else:
        from fractions import Fraction

        n = {k: float(Fraction(v)) for k, v in waterfall["niveis"].items()}
        validacao = ValidacaoItem(
            codigo="VAL-REX-BRIDGE",
            status="OK" if waterfall["estado"] == "OK" else "AVISO",
            mensagem=(
                f"Ponte {waterfall['estado']}: N1={n['N1']:,.0f} → N2={n['N2']:,.0f} → N3={n['N3']:,.0f} "
                f"→ N4={n['N4']:,.0f} (N4/N1={float(Fraction(waterfall['razao'])):.4f})"
            ),
        )
    artifact = ArtifactEnvelope.create(
        payload=BridgeWaterfall.model_validate(waterfall),
        kind=ArtifactKind.RELATORIO_EXECUTIVO,
        schema_name="BridgeWaterfall",
        schema_version="2.0.0",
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
    from concilium.application.scheduling.exact_break_even import build_exact_break_even

    pe = build_exact_break_even(canonical_in)
    ponte = pe.get("ponte") or {"status": "NOT_EVALUATED", "motivos": list(pe.get("motivos") or [])}
    art_bridge, val_bridge = _rre_build_bridge(ponte, proj, now)
    artifacts.append(art_bridge)
    validacoes.append(val_bridge)

    canonical_update = {
        "relatorio_criticidade": relatorio_crit,
        "relatorio_sensibilidade": relatorio_sens,
        "relatorio_intervencao": relatorio_int,
    }
    return canonical_update, artifacts, validacoes
