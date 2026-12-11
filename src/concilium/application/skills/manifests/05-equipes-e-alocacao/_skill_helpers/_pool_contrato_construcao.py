"""Skill 05 — Equipes e Alocação (helpers A, parte extraída de _pool_contrato.py)."""

from __future__ import annotations

import math
from hashlib import sha1
from typing import Any

from concilium.application.scheduling.p16_idle_rule import regra_ociosidade
from concilium.domain.models.canonical import (
    CadeiaPerpetuacao,
    CanonicalModel,
    EquipeDireta,
    RecursoContrato,
)

from ._perpetuation_chains import _build_perpetuation_chains  # ty: ignore[import-not-found]
from ._pool_contrato_demanda import (  # ty: ignore[import-not-found]
    _collect_tipo_items_and_demands,
    _integral_front_count,
    _week_idx,
)


def _build_item_tipo_map(activities: list) -> dict:
    """Returns {item_id: {tipo: required}} from rcpsp activities."""
    item_tipo_map: dict[str, dict[str, int]] = {}
    for act in activities:
        iid = act.get("item_id")
        rr = act.get("required_resources", {})
        if iid and rr:
            item_tipo_map[iid] = {k: _integral_front_count(v, f"{iid}/{k}") for k, v in rr.items()}
    return item_tipo_map


def _safe_str_val(v: Any) -> str:
    """Converte um valor potencialmente None/vazio em string limpa (sem espaços nas pontas)."""
    return str(v or "").strip()


def _safe_str_field(d: dict | None, key: str) -> str:
    """Lê `d[key]` com segurança contra `d`/valor None, retornando string limpa."""
    return _safe_str_val((d or {}).get(key))


def _positive_qty(d: dict | None, key: str, default: float = 1.0) -> float:
    """Lê uma quantidade numérica de `d[key]`, com fallback para `default` quando ausente/zero."""
    return round(float((d or {}).get(key, default) or default), 4)


def _tipo_recurso_fungivel(cpu_id: str, composicao: dict[str, Any]) -> str:
    """Deriva o tipo_id fungível de uma equipe a partir da assinatura da sua composição.

    CPUs iguais ou com mesma composição (funções + equipamentos + quantidades)
    compartilham recurso sem depender de regex sobre cpu_id.
    """
    equip = composicao.get("equipamentos") or []
    funcs = composicao.get("funcoes") or []
    # Invariante do único call site: composicao sempre tem ao menos um de
    # equipamentos/funcoes não-vazio antes de chegar aqui — guard "equip or funcs"
    # removido por ser sempre verdadeiro nesse ponto.
    tokens: list[str] = []
    for f in sorted(funcs, key=lambda x: _safe_str_field(x, "funcao_id")):
        fid = _safe_str_field(f, "funcao_id").upper()
        qtd = _positive_qty(f, "num_pessoas")
        if fid:
            tokens.append(f"F:{fid}:{qtd}")
    for e in sorted(equip, key=lambda x: _safe_str_field(x, "equip_id")):
        eid = _safe_str_field(e, "equip_id").upper()
        qtd = _positive_qty(e, "num_unidades")
        if eid:
            tokens.append(f"E:{eid}:{qtd}")
    if tokens:
        signature = "|".join(tokens)
        digest = sha1(signature.encode("utf-8")).hexdigest()[:12]
        return f"EQUIPE-COMP-{digest}"
    raw = _safe_str_val(cpu_id).upper()
    return f"EQUIPE-CPU-{raw}" if raw else "EQUIPE"


def _build_cpu_prod_lookups_rcpsp(catalogo: dict) -> tuple[dict, dict]:
    """Constrói os lookups de CPU e produção/produtividade a partir do catálogo."""
    cpu_lookup: dict = {c["codigo"]: c for c in catalogo.get("cpus", []) if c.get("codigo")}
    prod_lookup: dict = {
        p.get("id") or p.get("codigo", ""): p
        for p in (catalogo.get("producoes") or catalogo.get("produtividades") or [])
    }
    return cpu_lookup, prod_lookup


def _derive_item_tipo_requerido(item: Any, sa: Any, cpu_lookup: dict, prod_lookup: dict) -> tuple[str, int] | None:
    """Deriva (tipo_fungivel, required) para um item de EAP; None se sem composição válida."""
    cpu = cpu_lookup.get(item.cpu_id, {})
    prod_id = cpu.get("producao_id_ref")
    prod = prod_lookup.get(prod_id or "", {})
    equipe = prod.get("composicao_padrao_equipe", {}) if prod else {}
    if not (equipe.get("equipamentos") or equipe.get("funcoes")):
        return None
    dist = getattr(sa, "distribuicao_semanal", None) or {}
    required = max((int(math.ceil(float(getattr(d, "num_equipes", 0) or 0.0))) for d in dist.values()), default=1)
    required = max(1, required)
    return _tipo_recurso_fungivel(str(item.cpu_id or ""), equipe), required


def _collect_item_tipo_ids_and_pool_caps(
    eap_items: Any, sched_lookup: dict, cpu_lookup: dict, prod_lookup: dict
) -> tuple[dict[str, tuple[str, int]], dict[str, int]]:
    """Percorre a EAP e coleta (tipo, required) por item e a capacidade de pool por tipo."""
    item_tipo_ids: dict[str, tuple[str, int]] = {}
    pool_caps: dict[str, int] = {}
    for item in eap_items:
        sa = sched_lookup.get(item.item_id)
        if sa is None:
            continue
        resultado = _derive_item_tipo_requerido(item, sa, cpu_lookup, prod_lookup)
        if resultado is None:
            continue
        tipo, required = resultado
        item_tipo_ids[item.item_id] = (tipo, required)
        pool_caps[tipo] = max(pool_caps.get(tipo, 0), required)
    return item_tipo_ids, pool_caps


def _derive_rcpsp_from_canonical(canonical_in: CanonicalModel, catalogo: dict) -> dict | None:
    """Deriva rcpsp_spec a partir do canônico quando não fornecido nos inputs.

    Convenção de tipo_id: família fungível da equipe, derivada da assinatura da
    composição padrão (funções + equipamentos + quantidades). Assim, CPUs iguais
    ou com mesma composição compartilham recurso sem depender de regex sobre cpu_id.

    O spec é só físico (pool e recursos requeridos). As taxas em float por tipo
    (`resource_costs`) saíram em #234 (P23 N46); a ociosidade entre usos só usa a
    tarifa P16 exata declarada (N35), e sem ela nenhum intervalo fica ocioso (N40).

    Retorna None quando não há cronograma ou EAP suficientes para derivar o spec.
    """
    sched_acts = canonical_in.cronograma.scheduled_activities if canonical_in.cronograma else []
    if not sched_acts:
        return None
    eap_items = canonical_in.eap
    if not eap_items:
        return None
    sched_lookup = {sa.activity_id: sa for sa in sched_acts}
    cpu_lookup, prod_lookup = _build_cpu_prod_lookups_rcpsp(catalogo)
    item_tipo_ids, pool_caps = _collect_item_tipo_ids_and_pool_caps(eap_items, sched_lookup, cpu_lookup, prod_lookup)
    if not pool_caps:
        return None
    activities = [
        {"item_id": iid, "required_resources": {tipo: required}} for iid, (tipo, required) in item_tipo_ids.items()
    ]
    return {"resource_pool": dict(pool_caps), "activities": activities}


def _setup_contratos_context(equipes: list, rcpsp_spec: dict) -> tuple:
    """Extrai pool/activities/item_tipo_map/equipe_map/delta_max do rcpsp_spec."""
    pool = rcpsp_spec.get("resource_pool", {})
    activities = rcpsp_spec.get("activities", [])
    if not pool and activities:
        from concilium.application.scheduling import inferir_pool_minimo_from_spec

        pool, _diag = inferir_pool_minimo_from_spec(rcpsp_spec)
        rcpsp_spec["resource_pool"] = dict(pool)
    item_tipo_map = _build_item_tipo_map(activities)
    equipe_map: dict[str, EquipeDireta] = {eq.item_id: eq for eq in equipes}
    delta_max = int(rcpsp_spec.get("delta_perpetuacao_semanas", 2))
    return pool, activities, item_tipo_map, equipe_map, delta_max


def _build_tipo_contrato(
    tipo: str,
    items: list,
    week_demand: dict,
    pool: dict,
    delta_max: int,
    todas_cadeias: list,
    validacoes: list | None = None,
    p16_tariff: dict | None = None,
) -> RecursoContrato:
    """Constrói o RecursoContrato (só físico) de um tipo de pool.

    P23 N35/N40 (#234): a decisão de manter a unidade ociosa entre trechos usa só a
    tarifa P16 exata declarada para o tipo; sem ela, nenhum intervalo fica ocioso.
    P23 N46: o contrato não carrega mais dinheiro em float (taxas, custo total, mob/desmob,
    standby, gap econômico); o dinheiro do pool é o exato (P16/P23 N19).
    """
    all_weeks_sorted = sorted(week_demand.keys(), key=_week_idx)
    semana_inicio = all_weeks_sorted[0]
    semana_fim = all_weeks_sorted[-1]
    pool_cap = int(pool.get(tipo, max(week_demand.values())))
    cadeias = _build_perpetuation_chains(
        tipo_id=tipo,
        items=items,
        delta_max=delta_max,
        validacoes=validacoes,
        week_demand=week_demand,
        regra_p16=regra_ociosidade(p16_tariff) if p16_tariff is not None else None,
    )
    todas_cadeias.extend(cadeias)
    return RecursoContrato(
        contrato_id=f"contrato-{tipo.lower().replace('-', '_')}",
        tipo_id=tipo,
        quantidade_contratada=min(max(week_demand.values()), pool_cap),
        semana_inicio=semana_inicio,
        semana_fim=semana_fim,
        semanas_contrato=_week_idx(semana_fim) - _week_idx(semana_inicio) + 1,
        items_cobertos=[it["item_id"] for it in items],
        demanda_fisica_semanal=dict(week_demand),
        demanda_por_item_semanal={item["item_id"]: dict(item["demand_per_week"]) for item in items},
        frentes_por_item_semanal={item["item_id"]: dict(item["frentes_por_semana"]) for item in items},
        n_cadeias=len(cadeias),
        r_naive=sum(it["required"] for it in items),
    )


def _build_contratos_por_tipo(
    tipo_items: dict,
    tipo_week_demand: dict,
    pool: dict,
    delta_max: int,
    todas_cadeias: list,
    validacoes: list | None = None,
    p16_tariffs: dict | None = None,
) -> list[RecursoContrato]:
    """Constrói um RecursoContrato por tipo de pool com machine-weeks > 0."""
    contratos: list[RecursoContrato] = []
    for tipo, items in tipo_items.items():
        # tipo_items[tipo] e tipo_week_demand[tipo] são sempre populados juntos
        # em _add_tipo_item_demand (mesmo active_weeks não-vazio).
        if sum(it["machine_weeks"] for it in items) == 0:
            continue
        contratos.append(
            _build_tipo_contrato(
                tipo,
                items,
                tipo_week_demand[tipo],
                pool,
                delta_max,
                todas_cadeias,
                validacoes=validacoes,
                p16_tariff=(p16_tariffs or {}).get(tipo),
            )
        )
    return contratos


def _build_contratos_recurso(
    equipes: list[EquipeDireta],
    rcpsp_spec: dict,
    sched_lookup: dict,
    validacoes: list,
) -> tuple[list[RecursoContrato], list[CadeiaPerpetuacao]]:
    """Calcula os contratos de pool (ADR-071) e as cadeias de perpetuação (ADR-073).

    O contrato de um tipo cobre o pico de demanda simultânea (≤ pool_size) durante o span
    das semanas ativas. Só física: o dinheiro do pool é o exato (P16/P23 N19); a
    atribuição em float por machine-weeks saiu em #234 (P23 N46).

    Parâmetros
    ----------
    equipes       : lista de EquipeDireta (só a presença por item é usada)
    rcpsp_spec    : dict com 'resource_pool' e 'activities[].required_resources'
    sched_lookup  : {activity_id: ScheduledActivity} do cronograma RCPSP
    validacoes    : lista acumulada de validações (append de INFOs/AVISOs)
    """
    pool, activities, item_tipo_map, equipe_map, delta_max = _setup_contratos_context(equipes, rcpsp_spec)
    if not pool or not activities:
        return [], []
    # Explicit physical resource-composition provenance for nonlinear or
    # heterogeneous types. The automatically derived EQUIPE-COMP/CPU type
    # already denotes exactly one complete crew per scheduled front.
    resource_profiles = {act["item_id"]: act.get("resource_profiles", {}) for act in activities if act.get("item_id")}
    tipo_items, tipo_week_demand = _collect_tipo_items_and_demands(
        item_tipo_map,
        equipe_map,
        pool,
        sched_lookup,
        validacoes,
        resource_profiles,
    )
    todas_cadeias: list[CadeiaPerpetuacao] = []
    p16_tariffs = rcpsp_spec.get("p16_exact_tariffs")
    contratos = _build_contratos_por_tipo(
        tipo_items,
        tipo_week_demand,
        pool,
        delta_max,
        todas_cadeias,
        validacoes=validacoes,
        p16_tariffs=p16_tariffs if isinstance(p16_tariffs, dict) else None,
    )
    return contratos, todas_cadeias
