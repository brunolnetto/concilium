from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


def _bfc_custo_indireto(custo: object) -> float:
    """Soma dos indiretos legados — só para o detalhamento exibido (breakdown, #222)."""
    return round(
        (getattr(custo, "indireto_adm", 0) or 0)
        + (getattr(custo, "indireto_top", 0) or 0)
        + (getattr(custo, "indireto_lab", 0) or 0)
        + (getattr(custo, "indireto_qsms", 0) or 0)
        + (getattr(custo, "indireto_mob", 0) or 0),
        2,
    )


# #221 Q17 (decisão do proprietário 2026-12-10): o lado "ferramenta" do confronto com a
# referência vem só da visão financeira exata. Custo direto comparável = benchmark de
# catálogo exato (PU×Q); indireto = custo indireto exato; total = custo total exato;
# preço = preço exato. Não há preço "derivado" nem BDI padrão de 0,15: sem evidência
# exata, as métricas ficam None e o gate do benchmark fica NOT_EVALUATED.
FERRAMENTA_METRICS: dict[str, tuple[str, ...]] = {
    "custo_direto": ("catalog_benchmark",),
    "custo_indireto": ("cost", "indirect"),
    "custo_total": ("cost", "total"),
    "preco_venda": ("price",),
}
FONTE_EXATA = "financeiro_exato"


def _view_path(view: dict[str, Any], path: tuple[str, ...]) -> Any:
    node: Any = view
    for key in path:
        node = node.get(key) if isinstance(node, dict) else None
    return node


def build_ferramenta_exata(canonical: Any) -> dict[str, Any]:
    """Métricas da ferramenta para o confronto: racionais exatos + aproximação de exibição."""
    from concilium.application.scheduling.exact_financial_view import (
        AVALIADO,
        build_exact_financial_view,
        display_float,
        reason_lines,
    )

    view = build_exact_financial_view(canonical)
    if view.get("status") != AVALIADO:
        return {
            "financeiro_exato": view.get("status"),
            "motivos": reason_lines(view),
            "preco_venda_fonte": "indisponivel",
            "exato": {metric: None for metric in FERRAMENTA_METRICS},
            **{metric: None for metric in FERRAMENTA_METRICS},
        }
    exato = {metric: _view_path(view, path) for metric, path in FERRAMENTA_METRICS.items()}
    return {
        "financeiro_exato": AVALIADO,
        "preco_venda_fonte": FONTE_EXATA,
        "exato": exato,
        # aproximações só para exibição; o gate decide sobre `exato`
        **{metric: display_float(value) for metric, value in exato.items()},
        "custo_direto_operacional": display_float(_view_path(view, ("cost", "direct"))),
        "bdi_sobre_catalogo": view.get("bdi_on_catalog"),
        "gates_p21": _view_path(view, ("gates", "status")),
    }


def _build_breakdown_indireto(custo: Any, custo_indireto: float | None) -> dict[str, Any]:
    return {
        "adm": round(getattr(custo, "indireto_adm", 0.0) or 0.0, 2),
        "top": round(getattr(custo, "indireto_top", 0.0) or 0.0, 2),
        "lab": round(getattr(custo, "indireto_lab", 0.0) or 0.0, 2),
        "qsms": round(getattr(custo, "indireto_qsms", 0.0) or 0.0, 2),
        "mob": round(getattr(custo, "indireto_mob", 0.0) or 0.0, 2),
        "total": round(custo_indireto or 0.0, 2),
    }


def _build_breakdown_direto_pu_q(cat_totals: dict[str, float], custo_direto: Any, eq_total: float) -> dict[str, Any]:
    cat_total = cat_totals["total"]
    total_from_components = (
        cat_totals["mao_obra"] + cat_totals["equipamentos"] + cat_totals["diesel"] + cat_totals["materiais"]
    )
    computed_catalog_total = cat_total if cat_total > 0 else total_from_components
    comb_total = round(cat_totals["diesel"], 2)
    return {
        "base": "pu_q",
        "mao_obra_total": round(cat_totals["mao_obra"], 2),
        "equipamentos_total": round(cat_totals["equipamentos"], 2),
        "combustivel_total": comb_total,
        # ADR-107 D5: breakdown por tipo de combustível só existe no path via equipes_diretas;
        # _accumulate_planejamento (fonte de cat_totals) não rastreia por tipo.
        "combustivel_por_tipo": {},
        "diesel_total": comb_total,  # ADR-107 D5: alias backward compat
        "materiais_total": round(cat_totals["materiais"], 2),
        "direto_total": round(computed_catalog_total, 2),
        "direto_total_pu_q": round(computed_catalog_total, 2),
        "direto_total_equipes": round(eq_total, 2),
    }


@dataclass
class TotaisDiretosEquipes:
    """Acumulador de custos diretos por categoria a partir de equipes_diretas.

    combustivel_por_tipo fica à parte dos demais campos (float) por ter forma
    própria — ADR-107 D5.
    """

    mao_obra: float = 0.0
    equipamentos: float = 0.0
    diesel: float = 0.0
    materiais: float = 0.0
    total: float = 0.0
    combustivel_por_tipo: dict[str, float] = field(default_factory=dict)


def _build_breakdown_direto_equipes(eq_totals: TotaisDiretosEquipes) -> dict[str, Any]:
    comb_total = round(eq_totals.diesel, 2)
    return {
        "base": "equipes",
        "mao_obra_total": round(eq_totals.mao_obra, 2),
        "equipamentos_total": round(eq_totals.equipamentos, 2),
        "combustivel_total": comb_total,
        "combustivel_por_tipo": eq_totals.combustivel_por_tipo,
        "diesel_total": comb_total,  # ADR-107 D5: alias backward compat
        "materiais_total": round(eq_totals.materiais, 2),
        "direto_total": round(eq_totals.total, 2),
        "direto_total_equipes": round(eq_totals.total, 2),
    }


def _accumulate_planejamento(planejamento: list) -> tuple[bool, dict[str, float]]:
    totals = {"mao_obra": 0.0, "equipamentos": 0.0, "diesel": 0.0, "materiais": 0.0, "total": 0.0}
    has_catalog = False
    for plan_item in planejamento:
        subtotal = getattr(plan_item, "subtotal", None)
        sem_bdi = getattr(subtotal, "sem_bdi", None) if subtotal is not None else None
        if sem_bdi is None:
            continue
        has_catalog = True
        totals["mao_obra"] += float(getattr(sem_bdi, "mao_obra", 0.0))
        totals["equipamentos"] += float(getattr(sem_bdi, "equipamentos", 0.0))
        totals["diesel"] += float(getattr(sem_bdi, "diesel", 0.0))
        totals["materiais"] += float(getattr(sem_bdi, "material", 0.0))
        totals["total"] += float(getattr(sem_bdi, "total", 0.0))
    return has_catalog, totals


def _accumulate_equipe_via_custo_instancial(equipe: Any, totals: TotaisDiretosEquipes) -> None:
    """PATH 1: com decomposição instancial (Estágio 4), usa dados oficiais (ADR-104)."""
    totals.mao_obra += equipe.custo_inst_mo
    totals.equipamentos += equipe.custo_inst_eq
    totals.diesel += equipe.custo_inst_comb
    totals.materiais += equipe.custo_inst_mat
    # custo_inst_mob_demob já está em custo_total, não somar separado


def _accumulate_equipe_via_fallback(equipe: Any, totals: TotaisDiretosEquipes) -> None:
    """PATH 2: sem decomposição (Estágio 1/3, sem pool contracts) — fallback heurístico."""
    if equipe.custo_fixo_mensal <= 0:
        return
    fator = equipe.custo_total / equipe.custo_fixo_mensal
    totals.mao_obra += equipe.custo_mao_obra_mensal * fator
    totals.equipamentos += equipe.custo_equipamentos_mensal * fator
    totals.diesel += equipe.custo_combustivel_total_mensal * fator
    totals.materiais += getattr(equipe, "custo_material_mensal", 0.0) * fator


def _accumulate_combustivel_por_tipo(equipe: Any, totals: TotaisDiretosEquipes) -> None:
    """ADR-107 D5: breakdown de combustível por TipoCombustivel via equipamentos da equipe."""
    from concilium.domain.models.catalog.catalogo import _infer_tipo_combustivel

    for equip in getattr(equipe, "equipamentos", []) or []:
        comb_val = float(getattr(equip, "custo_combustivel_mensal", 0.0) or 0.0)
        if comb_val <= 0:
            continue
        perm = float(getattr(equipe, "permanencia_meses", 0.0) or 0.0)
        tc = getattr(equip, "tipo_combustivel", None) or _infer_tipo_combustivel(getattr(equip, "equip_id", "") or "")
        tc_key = str(tc)
        cpt = totals.combustivel_por_tipo
        cpt[tc_key] = round(cpt.get(tc_key, 0.0) + comb_val * perm, 2)


def _accumulate_equipes(equipes_diretas: list) -> TotaisDiretosEquipes:
    """Acumula custos por categoria a partir de custo_inst_* quando disponível.

    Dois paths:
    1. Estágio 4 (com pool contracts): usa custo_inst_* (decomposição oficial — ADR-104)
    2. Estágio 1/3 (sem pool): fallback heurístico — menos preciso mas funciona

    ADR-107 D5: popula também combustivel_por_tipo com breakdown por TipoCombustivel.
    """
    totals = TotaisDiretosEquipes()

    for equipe in equipes_diretas:
        if equipe.custo_inst_mo is not None:
            _accumulate_equipe_via_custo_instancial(equipe, totals)
        else:
            _accumulate_equipe_via_fallback(equipe, totals)
        _accumulate_combustivel_por_tipo(equipe, totals)

    # NEP-043 original: "custo_total = custo de 1 frente → multiplicar por num_equipes_base".
    # ADR-091: a normalização de custo_total em skill-05 já divide pelo número de frentes
    # paralelas ANTES de armazenar, garantindo que custo_total represente o custo total
    # da atividade (todas as frentes pelo período). Multiplicar novamente por num_equipes_base
    # gera dupla contagem quando num_equipes_base > 1.
    # Quando custo_inst_* está disponível (PATH 1), o total já está correto via inst fields;
    # quando não está (PATH 2), custo_total é o valor correto diretamente.
    totals.total = sum(equipe.custo_total for equipe in equipes_diretas)
    return totals


def _build_actionable_insights(canonical: Any) -> dict[str, Any]:
    insights: dict[str, Any] = {}
    _bai_fill_criticidade(insights, canonical)
    _bai_fill_sensibilidade(insights, canonical)
    _bai_fill_intervencao(insights, canonical)
    return insights


def _bai_fill_criticidade(insights: dict, canonical: Any) -> None:
    report = getattr(canonical, "cost_criticality_report", None)
    if report is None:
        return
    ats = report.atividades
    count_a = sum(1 for a in ats if a.classe == "A")
    count_b = sum(1 for a in ats if a.classe == "B")
    count_c = sum(1 for a in ats if a.classe == "C")
    insights["criticidade"] = f"{count_a} A, {count_b} B, {count_c} C"


def _bai_fill_sensibilidade(insights: dict, canonical: Any) -> None:
    rel = getattr(canonical, "relatorio_sensibilidade", None)
    if rel is None:
        return
    n_rep = len(getattr(rel, "passos_repair", []))
    n_opp = len(getattr(rel, "oportunidades", []))
    insights["sensibilidade"] = f"{n_rep} alavancas corretivas, {n_opp} oportunidades"


def _bai_fill_intervencao(insights: dict, canonical: Any) -> None:
    relatorio = getattr(canonical, "relatorio_executivo", None) or getattr(canonical, "relatorio_intervencao", None)
    if relatorio is None:
        return
    rec = relatorio.recomendacao_primaria
    insights["intervencao"] = f"Recomendacao Principal: {rec.nome if rec else 'Nenhuma'}"


@dataclass
class BenchmarkProjection:
    ferramenta: dict[str, Any] = field(default_factory=dict)
    ponto_equilibrio_ferramenta: dict[str, Any] | None = None
    ferramenta_breakdown_direto: dict[str, Any] | None = None
    ferramenta_breakdown_indireto: dict[str, Any] | None = None
    actionable_insights: dict[str, Any] | None = None
    preco_venda_fonte: str | None = None  # #221: "financeiro_exato" | "indisponivel"

    def _populate_resultado(self, resultado: Any) -> tuple[Any, Any]:
        """Popula ferramenta, breakdown_indireto e PE. Retorna (custo_direto, custo_indireto)."""
        custo = getattr(resultado, "custo", None)
        custo_direto = self.ferramenta.get("custo_direto")
        custo_indireto = None
        if custo is not None:
            # Detalhamento exibido (#222 documentos); não entra no gate.
            custo_indireto = _bfc_custo_indireto(custo)
            self.ferramenta_breakdown_indireto = _build_breakdown_indireto(custo, custo_indireto)
        balanco_pe = getattr(resultado, "balanco_ponto_equilibrio", None)
        if balanco_pe:
            self.ponto_equilibrio_ferramenta = {
                "total_hc_operacional": getattr(balanco_pe, "total_hc_operacional", None),
                "total_hc_indireto": getattr(balanco_pe, "total_hc_indireto", None),
                "total_hc": getattr(balanco_pe, "total_hc", None),
                "custo_fixo_mensal": getattr(balanco_pe, "custo_fixo_mensal", None),
                "custo_fixo_total": getattr(balanco_pe, "custo_fixo_total", None),
                "equipes": getattr(balanco_pe, "numero_equipes_diretas", None),
            }
        return custo_direto, custo_indireto

    def _populate_breakdown_direto(self, canonical: Any, custo_direto: Any) -> None:
        equipes_diretas = getattr(canonical, "equipes_diretas", None) or []
        planejamento = getattr(canonical, "planejamento", None) or []
        has_catalog, cat_totals = _accumulate_planejamento(planejamento)
        eq_totals = _accumulate_equipes(equipes_diretas) if equipes_diretas else TotaisDiretosEquipes()
        eq_total = eq_totals.total
        if has_catalog:
            self.ferramenta_breakdown_direto = _build_breakdown_direto_pu_q(cat_totals, custo_direto, eq_total)
        elif equipes_diretas:
            self.ferramenta_breakdown_direto = _build_breakdown_direto_equipes(eq_totals)

    @classmethod
    def from_canonical(cls, canonical: Any) -> BenchmarkProjection:
        projection = cls()
        if canonical is None:
            return projection
        resultado = getattr(canonical, "resultado", None)
        projection.ferramenta = build_ferramenta_exata(canonical)
        projection.preco_venda_fonte = projection.ferramenta.get("preco_venda_fonte")
        custo_direto = None
        if resultado is not None:
            custo_direto, _ = projection._populate_resultado(resultado)
        projection._populate_breakdown_direto(canonical, custo_direto)
        insights = _build_actionable_insights(canonical)
        if insights:
            projection.actionable_insights = insights
        return projection
