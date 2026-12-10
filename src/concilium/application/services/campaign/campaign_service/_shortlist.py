"""ADR-070 — Campaign service (parte extraída de campaign_service.py)."""

from __future__ import annotations

from fractions import Fraction

from concilium.domain.models.campaign.campaign import (
    CampaignStatus,
    CenarioAvaliado,
    CenarioRankeado,
    JustificativaCenario,
    PerfilExpectativas,
    VetorEspacoEF,
    VetorEspacoO,
)

from ._pareto import calcular_pareto


def _destaques_O_justificativa(v_O: VetorEspacoO) -> list[str]:
    destaques_O = []
    if v_O.folga_semanas is not None:
        tag = "OK" if v_O.folga_semanas >= 0 else "WARN"
        destaques_O.append(f"[{tag}] Folga {v_O.folga_semanas:+.0f} sem")
    if v_O.fe_nec_medio is not None:
        destaques_O.append(f"fe_nec medio {v_O.fe_nec_medio:.2f}")
    if v_O.itens_criticos_pct == 0:
        destaques_O.append("0 itens criticos")
    elif v_O.itens_criticos_pct is not None:
        destaques_O.append(f"{v_O.itens_criticos_pct * 100:.0f}% itens criticos")
    return destaques_O


def _destaques_EF_justificativa(v_EF: VetorEspacoEF) -> list[str]:
    """Destaques EF a partir do financeiro exato (#221); valores aproximados só para leitura."""
    if v_EF.financeiro_exato != "AVALIADO":
        return ["Financeiro exato não avaliado"]
    destaques_EF = [f"Gates P21 {v_EF.gates_p21 or 'UNKNOWN'}"]
    if v_EF.profit_layer_share is not None:
        destaques_EF.append(f"Camada de lucro {v_EF.profit_layer_share * 100:.1f}% do preço")
    if v_EF.cost_ratio_vs_catalog is not None:
        if v_EF.cost_ratio_vs_catalog <= 1:
            destaques_EF.append(f"Custo {(1 - v_EF.cost_ratio_vs_catalog) * 100:.1f}% abaixo do catálogo")
        else:
            destaques_EF.append(f"Custo {(v_EF.cost_ratio_vs_catalog - 1) * 100:.1f}% acima do catálogo")
    return destaques_EF


def _alertas_justificativa(c: CenarioAvaliado) -> list[str]:
    alertas = []
    if c.classificacao_O == "ATENCAO":
        alertas.append("O-space: atencao em alguma dimensao")
    if c.classificacao_EF == "ATENCAO":
        alertas.append("EF-space: custo até 10% acima do catálogo")
    if c.classificacao_EF == "NAO_AVALIADO":
        alertas.append("EF-space: financeiro exato não avaliado (gates P21 sem decisão)")
    return alertas


def _build_justificativa(c: CenarioAvaliado, motivo: str) -> JustificativaCenario:
    v_O, v_EF = c.vetor_O, c.vetor_EF
    destaques_O = _destaques_O_justificativa(v_O)
    destaques_EF = _destaques_EF_justificativa(v_EF)
    alertas = _alertas_justificativa(c)

    return JustificativaCenario(
        motivo_inclusao=motivo,
        destaques_O=destaques_O,
        destaques_EF=destaques_EF,
        alertas=alertas,
        parametros_chave=c.parametros_variados,
    )


def _marcar_flags_pareto(viaveis: list[CenarioAvaliado]) -> None:
    pareto_O_ids = calcular_pareto(viaveis, "O")
    pareto_EF_ids = calcular_pareto(viaveis, "EF")
    for c in viaveis:
        c.pareto_O = c.cenario_id in pareto_O_ids
        c.pareto_EF = c.cenario_id in pareto_EF_ids
        c.pareto_intersecao = c.pareto_O and c.pareto_EF


def _selecionar_pool_shortlist(viaveis: list[CenarioAvaliado]) -> list[CenarioAvaliado]:
    intersecao = [c for c in viaveis if c.pareto_intersecao]
    return intersecao if intersecao else ([c for c in viaveis if c.pareto_EF] or viaveis)


def _exato_ou(v: VetorEspacoEF, key: str) -> Fraction | None:
    raw = v.exato.get(key) if v.financeiro_exato == "AVALIADO" else None
    return Fraction(raw) if raw is not None else None


def _rank_key_shortlist(c: CenarioAvaliado) -> tuple:
    """Ranking: classificações, depois maior camada de lucro e menor preço exatos (#221)."""
    share = _exato_ou(c.vetor_EF, "profit_layer_share")
    price = _exato_ou(c.vetor_EF, "price")
    return (
        c.classificacao_O != "IDEAL",
        c.classificacao_EF != "DENTRO_EXPECTATIVA",
        share is None,
        -(share or 0),
        price is None,
        price or 0,
        (c.vetor_O.prazo_semanas or 9999),
        (c.vetor_O.fe_nec_medio or 9999),
        c.cenario_id,
    )


def _montar_shortlist(ranked: list[CenarioAvaliado], top_k: int) -> list[CenarioRankeado]:
    shortlist = []
    for i, c in enumerate(ranked[:top_k]):
        c.rank_final = i + 1
        motivo = "pareto_intersecao" if c.pareto_intersecao else ("pareto_EF" if c.pareto_EF else "melhor_viavel")
        shortlist.append(
            CenarioRankeado(
                rank=i + 1,
                cenario=c,
                justificativa=_build_justificativa(c, motivo),
            )
        )
    return shortlist


def curar_shortlist(
    cenarios: list[CenarioAvaliado],
    top_k: int,
    perfil: PerfilExpectativas | None = None,
) -> list[CenarioRankeado]:
    viaveis = [c for c in cenarios if c.viabilidade in {"APROVADO", "APROVADO_COM_RESSALVAS"}]
    if not viaveis:
        return []

    _marcar_flags_pareto(viaveis)
    pool = _selecionar_pool_shortlist(viaveis)
    ranked = sorted(pool, key=_rank_key_shortlist)
    return _montar_shortlist(ranked, top_k)


def _status_bundle_sem_viaveis(cenarios: list[CenarioAvaliado], falhas: list[CenarioAvaliado]) -> CampaignStatus:
    if any(c.viabilidade == "NAO_AVALIADO" for c in cenarios):
        return "INCONCLUSO"
    return "ABORTADO" if len(falhas) == len(cenarios) else "INFEASIBLE"


def _tem_fronteira_unica(viaveis: list[CenarioAvaliado]) -> bool:
    pareto_O = [c for c in viaveis if c.pareto_O]
    pareto_EF = [c for c in viaveis if c.pareto_EF]
    return bool(pareto_O and pareto_EF)


def _status_bundle_com_viaveis(viaveis: list[CenarioAvaliado]) -> CampaignStatus:
    intersecao = [c for c in viaveis if c.pareto_intersecao]
    if intersecao:
        return "SUCESSO"
    if _tem_fronteira_unica(viaveis):
        return "FRONTEIRA_UNICA"
    return "SUCESSO_PARCIAL"


def classificar_bundle(cenarios: list[CenarioAvaliado]) -> CampaignStatus:
    viaveis = [c for c in cenarios if c.viabilidade in {"APROVADO", "APROVADO_COM_RESSALVAS"}]
    # A campaign with unassessed scenarios is only partially evaluated even
    # if other scenarios are viable; do not advertise a complete search.
    if any(c.viabilidade == "NAO_AVALIADO" for c in cenarios):
        return "INCONCLUSO"
    if not viaveis:
        falhas = [c for c in cenarios if c.erro]
        return _status_bundle_sem_viaveis(cenarios, falhas)
    return _status_bundle_com_viaveis(viaveis)
