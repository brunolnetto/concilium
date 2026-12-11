"""Compressão de cronograma RCPSP por k-scaling de equipes.

NEP-038: Criticidade RCPSP e Teoria de Compressão de Cronograma.

Invariante fundamental:
    custo_direto(k) = k · c_i · (d_i / k) = c_i · d_i   (constante em k)

Apenas o custo de instâncias de pool (mob/demob/idle) aumenta com k.
O benefício vem da redução de overhead do projeto × semanas ganhas.

P23 N37 (#234): o dinheiro (custo extra, poupança, ROI, k ótimo) é exato e vem da tarifa P16
declarada do tipo de recurso gargalo. Sem tarifa declarada, só a física (γ, makespan, classe)
é avaliada; o dinheiro da atividade fica NOT_EVALUATED.

Três categorias de criticidade:
    PC  — Precedência-Crítica: TF_CPM = 0, γ ≈ 1
    RC  — Recurso-Crítica: TF_CPM > 0, TF_RCPSP ≈ 0, γ > 0
    GW  — Gateway: TF_RCPSP > 0, γ > 0 (libera recursos que o solver reotimiza)
    Bloqueada: γ < 0 (k-scaling satura pool compartilhado e piora o schedule)
    Livre: γ ≈ 0 (float absorve toda a compressão)
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from fractions import Fraction

from .models import Activity, ActivityDAG, ResourcePool, ScheduleOutput

_log = logging.getLogger(__name__)

# Fração da duração nova em que as unidades extras ficam ociosas (NEP-038, N37.2).
IDLE_FRACTION = Fraction(1, 5)
MOTIVO_SEM_TARIFA = "Tipo de recurso gargalo sem tarifa P16 declarada (P23 N37.3)."

# ── Dataclasses de resultado ──────────────────────────────────────────────────


@dataclass
class KScaleResult:
    """Resultado de k-scaling para um valor de k específico."""

    k: int
    duration_new: int  # d_i(k) = ⌈d_i/k⌉
    makespan_new: int  # C_max após re-resolver RCPSP
    delta_makespan: int  # C_max^* - C_max(k)  (>0 = melhora)
    delta_duration: int  # d_i - d_i(k)
    gamma: float  # ΔC_max / Δd  ∈ [-∞, 1]
    # N37: dinheiro exato; None quando não avaliado (sem tarifa P16 declarada).
    cost_extra: Fraction | None = None  # R$ mob+demob+idle das instâncias extras
    poupanca: Fraction | None = None  # C_semana × delta_makespan
    roi: Fraction | None = None  # poupanca / cost_extra (None: infinito ou não avaliado)
    roi_infinito: bool = False  # custo extra nulo com ganho positivo

    @property
    def avaliado(self) -> bool:
        return self.cost_extra is not None

    @property
    def viable(self) -> bool:
        if not self.avaliado or self.delta_makespan <= 0:
            return False
        return self.roi_infinito or (self.roi is not None and self.roi > 1)

    def roi_ordem(self) -> float:
        """Chave de ordenação do ROI (infinito > qualquer valor; não avaliado = 0)."""
        if self.roi_infinito:
            return math.inf
        return float(self.roi) if self.roi is not None else 0.0


@dataclass
class CompressionResult:
    """Análise de compressão de uma atividade para múltiplos k."""

    activity_id: str
    tipo_recurso_bottleneck: str  # recurso com maior r_{ir}
    n_base: int  # unidades de pool usadas no baseline
    duration_base: int  # duração produtiva base (semanas)
    start_base: int  # início na solução RCPSP base
    makespan_base: int
    float_rcpsp: float  # TF na solução RCPSP atual
    float_cpm: float  # TF no CPM sem restrição de recursos
    resource_delay: float  # start^RCPSP - ES^CPM (atraso por recurso)
    criticality_class: str  # "PC" | "RC" | "GW" | "Bloqueada" | "Livre"
    by_k: dict[int, KScaleResult] = field(default_factory=dict)
    status_monetario: str = "AVALIADO"  # "AVALIADO" | "NOT_EVALUATED" (N37.3)
    motivos: list[str] = field(default_factory=list)

    @property
    def best_roi(self) -> float:
        viable = [r for r in self.by_k.values() if r.delta_makespan > 0 and r.avaliado]
        return max((r.roi_ordem() for r in viable), default=0.0)

    @property
    def best_k(self) -> int | None:
        """N37.4: maior ROI entre os k viáveis; no empate, o menor k."""
        viable = sorted((r for r in self.by_k.values() if r.viable), key=lambda r: r.k)
        if not viable:
            return None
        # max() devolve o primeiro máximo: com a lista em k crescente, o empate fica com o menor k.
        return max(viable, key=lambda r: (r.roi_infinito, r.roi if r.roi is not None else Fraction(0))).k

    @property
    def max_gamma(self) -> float:
        return max((r.gamma for r in self.by_k.values()), default=0.0)


# ── Helpers internos ─────────────────────────────────────────────────────────


def _cpm_forward_backward(
    dag: ActivityDAG,
    makespan: int,
) -> tuple[dict[str, float], dict[str, float]]:
    """CPM sem restrição de recursos.

    Returns:
        (es_map, tf_map) onde es_map[aid] = earliest start CPM,
        tf_map[aid] = total float CPM.
    """
    acts = {a.activity_id: a for a in dag.activities}

    # Forward pass
    es: dict[str, float] = {}
    for aid in dag.topological_order():
        preds = dag.predecessors(aid)
        if not preds:
            es[aid] = 0.0
        else:
            unlock = 0.0
            for p in preds:
                theta = dag.get_threshold(p, aid)
                d_p = acts[p].duration_weeks
                unlock = max(unlock, es[p] + math.ceil(d_p * theta))
            es[aid] = unlock

    c_max_cpm = max(es[a] + acts[a].duration_weeks for a in acts)

    # Backward pass
    ls: dict[str, float] = {}
    for aid in reversed(dag.topological_order()):
        succs = dag.successors(aid)
        d = acts[aid].duration_weeks
        if not succs:
            ls[aid] = c_max_cpm - d
        else:
            ls[aid] = min(ls[s] for s in succs) - d

    tf = {aid: ls[aid] - es[aid] for aid in acts}
    return es, tf


def _rcpsp_backward_ls_for_activity(
    aid: str,
    dag: ActivityDAG,
    sa_map: dict,
    ls: dict[str, float],
    c_max: int,
) -> float:
    d = sa_map[aid].duration_weeks
    succs = [s for s in dag.successors(aid) if s in sa_map]
    if not succs:
        return float(c_max - d)
    return min(ls[s] for s in succs if s in ls) - d


def _rcpsp_backward(
    sched_output: ScheduleOutput,
    dag: ActivityDAG,
) -> dict[str, float]:
    """Float na solução RCPSP via backward pass a partir do makespan real."""
    sa_map = {sa.activity_id: sa for sa in sched_output.scheduled_activities}
    c_max = sched_output.makespan

    ls: dict[str, float] = {}
    for aid in reversed(dag.topological_order()):
        if aid not in sa_map:
            continue
        ls[aid] = _rcpsp_backward_ls_for_activity(aid, dag, sa_map, ls, c_max)

    return {aid: ls.get(aid, 0.0) - sa_map[aid].start_week for aid in sa_map if aid in ls}


def _build_scaled_activities(
    dag: ActivityDAG,
    scale_id: str,
    k: int,
) -> list[Activity]:
    """Reconstrói lista de Activity com scale_id escalado por k."""
    result = []
    for act in dag.activities:
        if act.activity_id == scale_id:
            result.append(
                Activity(
                    activity_id=act.activity_id,
                    description=act.description,
                    duration_weeks=max(1, math.ceil(act.duration_weeks / k)),
                    required_resources={r: v * k for r, v in act.required_resources.items()},
                    window_weeks=act.window_weeks,
                    ramp_profile=act.ramp_profile,
                )
            )
        else:
            result.append(act)
    return result


def _pool_for_activities(
    activities: list[Activity],
    base_pool: ResourcePool,
) -> ResourcePool:
    """Pool mínimo que acomoda o pico de demanda das atividades escaladas."""
    needed = dict(base_pool.resources)
    for act in activities:
        for r, n in act.required_resources.items():
            needed[r] = max(needed.get(r, 0), n)
    return ResourcePool(resources=needed)


def _classify(
    tf_cpm: float,
    tf_rcpsp: float,
    max_gamma: float,
) -> str:
    if tf_cpm < 0.5:
        return "PC"
    if max_gamma < -0.01:
        return "Bloqueada"
    if max_gamma > 0.01 and tf_rcpsp < 0.5:
        return "RC"
    if max_gamma > 0.01:
        return "GW"
    return "Livre"


def _exact_rate(tariff: dict, name: str) -> Fraction:
    raw = tariff.get(name)
    if not isinstance(raw, str):
        raise ValueError(f"{name} must be an exact decimal string")
    value = Fraction(raw)
    if value < 0:
        raise ValueError(f"{name} must be nonnegative")
    return value


def tarifa_compressao(tariff: dict | None) -> tuple[Fraction, Fraction, Fraction] | None:
    """(mobilize, demobilize, idle_week) exatos da tarifa P16 declarada, ou None (N37.1)."""
    if not tariff:
        return None
    return (_exact_rate(tariff, "mobilize"), _exact_rate(tariff, "demobilize"), _exact_rate(tariff, "idle_week"))


def custo_semanal(preco: Fraction | None, makespan: int) -> Fraction | None:
    """N37.1: C = preço exato / makespan; None quando a análise não é produzida."""
    if preco is None or preco <= 0 or makespan <= 0:
        return None
    return preco / makespan


def dinheiro_kscale(
    tarifa: tuple[Fraction, Fraction, Fraction],
    n_base: int,
    k: int,
    d_new: int,
    delta_ms: int,
    custo_semana: Fraction,
) -> tuple[Fraction, Fraction, Fraction | None, bool]:
    """N37.2: (custo_extra, poupanca, roi, roi_infinito) exatos de um fator k."""
    mob, demob, idle_w = tarifa
    cost_extra = n_base * (k - 1) * (mob + demob + idle_w * d_new * IDLE_FRACTION)
    poupanca = delta_ms * custo_semana
    if cost_extra > 0:
        return cost_extra, poupanca, (poupanca / cost_extra if delta_ms > 0 else Fraction(0)), False
    return cost_extra, poupanca, None, delta_ms > 0


def _schedule_k_makespan(
    scheduler,
    dag_k: ActivityDAG,
    pool_k: ResourcePool,
    k: int,
    activity_id: str,
) -> int | None:
    """Agenda o cenário escalado por k e retorna o makespan, ou None se infeasible/falhou."""
    try:
        out_k = scheduler.schedule(dag=dag_k, pool=pool_k)
        return out_k.makespan if out_k.feasible else None
    except Exception:
        # Infeasibility (out_k.feasible=False) já é tratada acima sem exceção —
        # chegar aqui é uma falha inesperada do scheduler para este k, não um
        # candidato simplesmente ruim. Loga pra não mascarar bug real no solver.
        _log.warning(
            "Falha ao agendar k=%d para atividade '%s' — candidato descartado",
            k,
            activity_id,
            exc_info=True,
        )
        return None


def _compute_kscale_result(
    dag: ActivityDAG,
    act: Activity,
    k: int,
    pool: ResourcePool,
    scheduler,
    makespan_base: int,
    custo_semana: Fraction,
    n_base: int,
    tarifa: tuple[Fraction, Fraction, Fraction] | None,
) -> KScaleResult | None:
    """Calcula o KScaleResult para um único fator k, ou None se não aplicável."""
    d_new = max(1, math.ceil(act.duration_weeks / k))
    delta_d = act.duration_weeks - d_new
    if delta_d <= 0:
        return None

    scaled_acts = _build_scaled_activities(dag, act.activity_id, k)
    pool_k = _pool_for_activities(scaled_acts, pool)
    dag_k = ActivityDAG(
        activities=scaled_acts,
        precedence=dag.precedence,
        thresholds=dag.thresholds,
    )

    mksp_new = _schedule_k_makespan(scheduler, dag_k, pool_k, k, act.activity_id)
    if mksp_new is None:
        return None

    delta_ms = makespan_base - mksp_new
    gamma = delta_ms / delta_d if delta_d else 0.0

    fisico = KScaleResult(
        k=k,
        duration_new=d_new,
        makespan_new=mksp_new,
        delta_makespan=delta_ms,
        delta_duration=delta_d,
        gamma=gamma,
    )
    if tarifa is None:
        return fisico
    cost_extra, poupanca, roi, infinito = dinheiro_kscale(tarifa, n_base, k, d_new, delta_ms, custo_semana)
    fisico.cost_extra, fisico.poupanca, fisico.roi, fisico.roi_infinito = cost_extra, poupanca, roi, infinito
    return fisico


def _build_by_k(
    dag: ActivityDAG,
    act: Activity,
    k_values: tuple[int, ...],
    pool: ResourcePool,
    scheduler,
    makespan_base: int,
    custo_semana: Fraction,
    n_base: int,
    tarifa: tuple[Fraction, Fraction, Fraction] | None,
) -> dict[int, KScaleResult]:
    by_k: dict[int, KScaleResult] = {}
    for k in k_values:
        r = _compute_kscale_result(dag, act, k, pool, scheduler, makespan_base, custo_semana, n_base, tarifa)
        if r is not None:
            by_k[k] = r
    return by_k


def _build_compression_result_for_activity(
    act: Activity,
    sa,
    dag: ActivityDAG,
    pool: ResourcePool,
    contratos: dict[str, dict],
    custo_semana: Fraction,
    k_values: tuple[int, ...],
    scheduler,
    makespan_base: int,
    cpm_es: dict[str, float],
    cpm_tf: dict[str, float],
    rcpsp_tf: dict[str, float],
) -> CompressionResult:
    """Monta o CompressionResult de uma atividade, testando todos os k_values."""
    tipo_bot = max(act.required_resources, key=lambda t: act.required_resources[t])
    n_base = act.required_resources[tipo_bot]
    tarifa = tarifa_compressao(contratos.get(tipo_bot))

    tf_cpm = float(cpm_tf.get(act.activity_id, 99.0))
    tf_rcpsp = float(rcpsp_tf.get(act.activity_id, 99.0))
    rd = max(0.0, sa.start_week - cpm_es.get(act.activity_id, 0.0))

    by_k = _build_by_k(dag, act, k_values, pool, scheduler, makespan_base, custo_semana, n_base, tarifa)

    max_gamma = max((r.gamma for r in by_k.values()), default=0.0)
    cls = _classify(tf_cpm, tf_rcpsp, max_gamma)

    return CompressionResult(
        activity_id=act.activity_id,
        tipo_recurso_bottleneck=tipo_bot,
        n_base=n_base,
        duration_base=act.duration_weeks,
        start_base=sa.start_week,
        makespan_base=makespan_base,
        float_rcpsp=tf_rcpsp,
        float_cpm=tf_cpm,
        resource_delay=rd,
        criticality_class=cls,
        by_k=by_k,
        status_monetario="AVALIADO" if tarifa is not None else "NOT_EVALUATED",
        motivos=[] if tarifa is not None else [MOTIVO_SEM_TARIFA],
    )


# ── API pública ───────────────────────────────────────────────────────────────


def compute_compression_sensitivities(
    sched_output: ScheduleOutput,
    dag: ActivityDAG,
    pool: ResourcePool,
    contratos: dict[str, dict],
    custo_semana: Fraction,
    k_values: tuple[int, ...] = (2, 3, 4),
    scheduler_timeout: float = 45.0,
) -> list[CompressionResult]:
    """Calcula γ_i(k), ROI e classe de criticidade para cada atividade.

    Args:
        sched_output:     Solução RCPSP base (makespan, start times).
        dag:              DAG com atividades e precedências.
        pool:             Pool de recursos do baseline.
        contratos:        {tipo_id: tarifa P16 declarada} com "mobilize", "demobilize" e
                          "idle_week" em decimal exato (P23 N37.1); tipo ausente = sem tarifa.
        custo_semana:     Custo semanal exato do projeto (preço exato / makespan).
        k_values:         Fatores de escala a testar (default: 2, 3, 4).
        scheduler_timeout: Timeout do CP-SAT por chamada (segundos).

    Returns:
        Lista de CompressionResult ordenada por best_roi decrescente.
    """
    from concilium.application.scheduling.cpsat_scheduler import CpSatScheduler

    makespan_base = sched_output.makespan
    sa_map = {sa.activity_id: sa for sa in sched_output.scheduled_activities}

    # Floats CPM (sem recurso) e RCPSP (com recurso)
    cpm_es, cpm_tf = _cpm_forward_backward(dag, makespan_base)
    rcpsp_tf = _rcpsp_backward(sched_output, dag)

    scheduler = CpSatScheduler(
        timeout_seconds=scheduler_timeout,
        horizon_weeks=makespan_base * 3,
    )

    results: list[CompressionResult] = []

    for act in dag.activities:
        sa = sa_map.get(act.activity_id)
        if sa is None or not act.required_resources:
            continue

        results.append(
            _build_compression_result_for_activity(
                act,
                sa,
                dag,
                pool,
                contratos,
                custo_semana,
                k_values,
                scheduler,
                makespan_base,
                cpm_es,
                cpm_tf,
                rcpsp_tf,
            )
        )

    return sorted(results, key=lambda r: -r.best_roi)


def format_compression_table(results: list[CompressionResult]) -> str:
    """Formata tabela de resultados para exibição em texto."""
    lines = [
        f"{'Atividade':12s} {'Recurso':>10s} {'d':>4s} {'Float':>6s} {'Classe':>10s} "
        f"{'k*':>4s} {'Mksp(k*)':>9s} {'Δw':>5s} {'γ':>6s} {'ROI':>7s}",
        "─" * 75,
    ]
    for r in results:
        if r.best_k is None:
            k_str = "—"
            mksp_s = "—"
            dw_s = "—"
            gamma_s = "—"
            roi_s = "—"
        else:
            kr = r.by_k[r.best_k]
            k_str = str(r.best_k)
            mksp_s = str(kr.makespan_new)
            dw_s = f"-{kr.delta_makespan}w" if kr.delta_makespan > 0 else "0w"
            gamma_s = f"{kr.gamma:.2f}"
            roi_s = "∞" if kr.roi_infinito or kr.roi is None or kr.roi >= 1000 else f"{float(kr.roi):.1f}x"
        lines.append(
            f"{r.activity_id:12s} {r.tipo_recurso_bottleneck:>10s} {r.duration_base:>4d} "
            f"{r.float_rcpsp:>6.1f} {r.criticality_class:>10s} "
            f"{k_str:>4s} {mksp_s:>9s} {dw_s:>5s} {gamma_s:>6s} {roi_s:>7s}"
        )
    return "\n".join(lines)
