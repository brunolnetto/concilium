"""Skill 05 — Equipes e Alocação (helpers A, parte extraída de _dimensionamento_equipe.py)."""

from __future__ import annotations

import math
from typing import Any

from concilium.domain.constants import SEMANAS_POR_MES
from concilium.domain.models.canonical import (
    CanonicalModel,
    EquipeDireta,
    ValidacaoItem,
)
from concilium.domain.services.sinergia_equipe import (
    construir_producao_catalogo_para_sinergia,
    resolver_producao_efetiva,
)

from ._dimensionamento_custos import _RepoCtx, _resolve_preco  # ty: ignore[import-not-found]
from ._dimensionamento_itens import (  # ty: ignore[import-not-found]
    _build_comp_para_item,
    _processar_equipamentos_item,
    _processar_funcoes_item,
    _semanas_ativas,
    _validar_materiais_item,
)


def _resolve_preco_diesel(inputs: dict, catalogo: dict, ctx: _RepoCtx) -> float:
    """Returns resolved diesel price from catalog or inputs fallback."""
    preco_diesel = inputs.get("preco_diesel", 6.20)
    for i in catalogo.get("insumos", []):
        if i["codigo"] == "DIESEL-S10":
            return _resolve_preco(ctx, "DIESEL-S10", float(i.get("preco_unitario", preco_diesel) or preco_diesel))
    return preco_diesel


def _resolve_prod_lookup(catalogo: dict) -> dict:
    """Returns {id: producao_dict} from catalog produtividades or producoes."""
    fonte = catalogo.get("produtividades", []) or catalogo.get("producoes", [])
    return {p.get("id"): p for p in fonte if p.get("id")}


def _setup_dimensionamento_context(
    canonical_in: CanonicalModel,
    inputs: dict,
    catalogo: dict,
    ctx: _RepoCtx,
) -> tuple:
    """Resolve o preço de diesel (só para o consumo L/h por decomposição) e as tabelas de lookup."""
    preco_diesel = _resolve_preco_diesel(inputs, catalogo, ctx)
    horas_dia = canonical_in.projeto.regime_trabalho.horas_dia
    cpu_lookup = {c["codigo"]: c for c in catalogo.get("cpus", [])}
    prod_lookup = _resolve_prod_lookup(catalogo)
    sched_acts = canonical_in.cronograma.scheduled_activities if canonical_in.cronograma else []
    cron_lookup = {sa.activity_id: sa for sa in sched_acts}
    return preco_diesel, horas_dia, cpu_lookup, prod_lookup, cron_lookup


def _checar_leadtime_mob_ausente(item: Any, validacoes: list) -> None:
    """ADR-181 D3/F3, decisão D5 do plano W5 (P23 N49): todo item sem
    `leadtime_mob_semanas` dispara o aviso, sem teto em R$; 0 semanas de
    pré-ativação são assumidas."""
    if getattr(item, "leadtime_mob_semanas", None) is not None:
        return
    validacoes.append(
        ValidacaoItem(
            codigo="VAL-MOB-LEADTIME-01",
            status="AVISO",
            mensagem=(
                f"Item '{item.item_id}' não informa leadtime_mob_semanas: assumidas 0 semanas de "
                f"pré-ativação. Revisar se há prazo real de pré-ativação/deslocamento a considerar."
            ),
        )
    )


def _resolve_num_equipes_paralelas(cron: Any) -> int:
    """Peak parallel fronts m_ij of the activity in the Skill04 schedule (N7).

    Skill04 materialises m_ij = min_g floor(x_g / a_g^front) per week
    (CAPACIDADE_E_RECURSOS N7); ramp weeks carry n_max * fraction, so the
    peak rounds up to n_max. ``assigned_resources`` holds units of
    heterogeneous resource types (plant, loaders, workers...): their sum is not
    a front count and once reported 7-10 "fronts" for a one-front team (#206).
    """
    dist_semanal = getattr(cron, "distribuicao_semanal", {}) or {}
    if not isinstance(dist_semanal, dict):
        return 1
    peak = max((float(getattr(d, "num_equipes", 0) or 0) for d in dist_semanal.values()), default=0.0)
    return max(1, math.ceil(peak - 1e-9))


def _dimensionar_item_equipe(
    item: Any,
    cpu: dict,
    producao: dict | None,
    cron: Any,
    comp: dict,
    item_custom: dict,
    ctx: _RepoCtx,
    horas_dia: float,
    dias_semana: float,
    preco_diesel: float,
    validacoes: list,
) -> EquipeDireta:
    """Dimensiona a equipe direta física de um item de EAP (P23 N49: sem dinheiro)."""
    funcoes = _processar_funcoes_item(comp, item.item_id, ctx, validacoes)
    equipamentos, modo_est = _processar_equipamentos_item(
        comp, item.item_id, item_custom, preco_diesel, ctx, validacoes
    )
    _validar_materiais_item(comp, cpu, validacoes)
    _checar_leadtime_mob_ausente(item, validacoes)
    ativos = _semanas_ativas(cron)
    producao_tipificada = construir_producao_catalogo_para_sinergia(producao) if isinstance(producao, dict) else None
    produtividade_horaria = (
        resolver_producao_efetiva(producao_tipificada).valor
        if producao_tipificada is not None
        else float((producao or {}).get("producao_horaria") or 0.0)
    )
    return EquipeDireta(
        equipe_id=f"eq-{item.item_id}",
        item_id=item.item_id,
        cpu_id=item.cpu_id,
        nome=f"Equipe {cpu['descricao'][:30]}",
        num_equipes_base=_resolve_num_equipes_paralelas(cron),
        funcoes=funcoes,
        equipamentos=equipamentos,
        permanencia_meses=round(ativos / SEMANAS_POR_MES, 2),
        # ADR-162 D4 / ADR-172: semanas ativas de UMA frente, robusto a rampa.
        permanencia_efetiva_meses=round(ativos / SEMANAS_POR_MES, 4),
        modo_estimativa=modo_est,
        produtividade_horaria=produtividade_horaria,
        horas_dia=horas_dia,
        dias_semana=dias_semana,
    )


def _build_dimensionamento(
    canonical_in: CanonicalModel,
    inputs: dict,
    catalogo: dict,
    ctx: _RepoCtx,
    validacoes: list,
) -> list[EquipeDireta]:
    """Seção 1: Dimensionamento de equipes (Antiga Skill 03)."""
    preco_diesel, horas_dia, cpu_lookup, prod_lookup, cron_lookup = _setup_dimensionamento_context(
        canonical_in, inputs, catalogo, ctx
    )
    composicao_customizada = inputs.get("composicao_customizada", {})

    equipes: list[EquipeDireta] = []
    for item in canonical_in.eap:
        cpu = cpu_lookup.get(item.cpu_id)
        cron = cron_lookup.get(item.item_id)
        if not cpu or not cron:
            continue
        comp = _build_comp_para_item(cpu, prod_lookup, validacoes)
        producao = prod_lookup.get(cpu.get("producao_id_ref") or "")
        item_custom = composicao_customizada.get(item.item_id, {})
        equipes.append(
            _dimensionar_item_equipe(
                item,
                cpu,
            producao if isinstance(producao, dict) else None,
                cron,
                comp,
                item_custom,
                ctx,
                horas_dia,
                canonical_in.projeto.regime_trabalho.dias_semana,
                preco_diesel,
                validacoes,
            )
        )
    if not equipes:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-EQUIP-MODO-INICIAL",
                status="INFO",
                mensagem="Nenhuma equipe dimensionada — pipeline sem atividades elegíveis.",
            )
        )
    return equipes


