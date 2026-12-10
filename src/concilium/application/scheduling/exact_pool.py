"""Exact pool decomposition, derived on demand from the attributed P20 events (P23 N19, #232).

The pool is the set of INSTANCE-owned events of the exact cube (N18): each instance
(the P16 chain: resource, level, first and last week) is decomposed by state
(active, idle, mobilization, demobilization) and category, at exact cost. Never
persisted; no number unless the exact cube is evaluated and the pool events are
coherent. The savings versus autonomous execution and the causal imputation to
activities have no exact witness and are never evaluated (N19.5).
"""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from typing import Any

from concilium.application.scheduling.exact_cube import CATEGORY_ORDER, build_exact_cube

SCHEMA = "concilium.exact-pool.v1"
EVALUATED = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
STATES: dict[str, str] = {
    "CONTRACTUAL_ACTIVE": "ativo",
    "CONTRACTUAL_IDLE": "ocioso",
    "MOBILIZATION_EVENT": "mobilizacao",
    "DEMOBILIZATION_EVENT": "desmobilizacao",
}
STATE_ORDER = ("ativo", "ocioso", "mobilizacao", "desmobilizacao")
_CONTRACTUAL = frozenset({"CONTRACTUAL_ACTIVE", "CONTRACTUAL_IDLE"})
FACES = ("custo_estado_componente", "instancia_ciclo_vida")
# N19.5: faces sem testemunha exata — sempre NOT_EVALUATED, com estes motivos.
FACES_SEM_TESTEMUNHA: dict[str, dict[str, Any]] = {
    "economia_pool": {
        "code": "CONTRAFACTUAL_AUTONOMO_AUSENTE",
        "message": (
            "Economia do pool vs. execução autônoma: o P16 exato não registra o custo contrafactual "
            "da execução autônoma; nada é estimado no lugar (N19.5)."
        ),
        "detail": None,
    },
    "causa_custo": {
        "code": "IMPUTACAO_NAO_REGISTRADA",
        "message": (
            "Causa do custo do pool: o resultado exato não registra a imputação do custo de cada "
            "instância às atividades; nada é estimado no lugar (N19.5)."
        ),
        "detail": None,
    },
}


def _map(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _read(source: Any, key: str) -> Any:
    if isinstance(source, Mapping):
        return source.get(key)
    return getattr(source, key, None)


def _not_evaluated(reasons: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": reasons}


def _reason(code: str, message: str, detail: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "detail": detail}


def _incoherent(detail: str) -> dict[str, Any]:
    return _not_evaluated([
        _reason("POOL_INCOERENTE", "Os eventos do pool não formam instâncias coerentes (N19.3).", detail)
    ])


def _owner_sort(owner: tuple[str, ...]) -> tuple[tuple[int, int, str], ...]:
    return tuple((0, int(part), "") if part.isdigit() else (1, 0, part) for part in owner)


def _state_category(acc: Mapping[tuple[str, str], Fraction]) -> list[dict[str, str]]:
    return [
        {"estado": state, "categoria": category, "valor": str(acc[(state, category)])}
        for state in STATE_ORDER
        for category in CATEGORY_ORDER
        if acc.get((state, category), Fraction(0)) != 0
    ]


def build_exact_pool(canonical: Any) -> dict[str, Any]:
    """The exact pool decomposition of ``canonical`` (model or JSON mapping), N19."""
    cube = build_exact_cube(canonical)
    if cube["status"] != EVALUATED:
        return _not_evaluated(list(cube.get("motivos") or []))
    p20 = _map(_read(_read(canonical, "resultado"), "p20_financial_reconciliation"))
    events = [_map(e) for e in p20.get("event_attribution") or []]
    pool = [e for e in events if e.get("owner_scope") == "INSTANCE"]
    if not pool:
        return _not_evaluated([
            _reason("POOL_AUSENTE", "O resultado exato não registra eventos de pool (escopo INSTANCE) (N19.1).")
        ])
    if any(e.get("owner_scope") != "INSTANCE" and e.get("nature") in _CONTRACTUAL for e in events):
        return _incoherent("evento contratual fora do escopo INSTANCE")

    instances: dict[tuple[str, ...], dict[str, Any]] = {}
    contractual_weeks: set[tuple[tuple[str, ...], str]] = set()
    for event in pool:
        state = STATES.get(str(event.get("nature")))
        if state is None:
            return _incoherent(f"natureza {event.get('nature')} em evento de instância")
        owner = tuple(str(part) for part in (event.get("owner_id") or ()))
        if not owner or owner[0] != event.get("source"):
            return _incoherent("owner_id vazio ou diferente da fonte")
        week = str(event["week"])
        if state in ("ativo", "ocioso"):
            if (owner, week) in contractual_weeks:
                return _incoherent(f"dois eventos contratuais de {':'.join(owner)} em {week}")
            contractual_weeks.add((owner, week))
        inst = instances.setdefault(
            owner, {"estado": {}, "estado_categoria": {}, "semanas": [], "ativo": 0, "ocioso": 0}
        )
        amount = Fraction(str(event["amount"]))
        inst["estado"][state] = inst["estado"].get(state, Fraction(0)) + amount
        key = (state, str(event["category"]))
        inst["estado_categoria"][key] = inst["estado_categoria"].get(key, Fraction(0)) + amount
        inst["semanas"].append(week)
        if state in ("ativo", "ocioso"):
            inst[state] += 1

    rows: list[dict[str, Any]] = []
    by_state: dict[str, Fraction] = {}
    by_state_category: dict[tuple[str, str], Fraction] = {}
    for owner in sorted(instances, key=_owner_sort):
        inst = instances[owner]
        for state, value in inst["estado"].items():
            by_state[state] = by_state.get(state, Fraction(0)) + value
        for key, value in inst["estado_categoria"].items():
            by_state_category[key] = by_state_category.get(key, Fraction(0)) + value
        rows.append({
            "instancia": ":".join(owner),
            "recurso": owner[0],
            "primeira_semana": min(inst["semanas"]),
            "ultima_semana": max(inst["semanas"]),
            "semanas_ativas": inst["ativo"],
            "semanas_ociosas": inst["ocioso"],
            "por_estado": {state: str(inst["estado"].get(state, Fraction(0))) for state in STATE_ORDER},
            "por_estado_categoria": _state_category(inst["estado_categoria"]),
            "total": str(sum(inst["estado"].values(), Fraction(0))),
        })
    return {
        "schema": SCHEMA,
        "status": EVALUATED,
        "total_pool": str(sum(by_state.values(), Fraction(0))),
        "por_estado": {state: str(by_state.get(state, Fraction(0))) for state in STATE_ORDER},
        "por_estado_categoria": _state_category(by_state_category),
        "n_instancias": len(rows),
        "instancias": rows,
    }


def pool_face(
    pool: Mapping[str, Any],
    name: str,
    top_n: int = 300,
    *,
    instancia: str | None = None,
    recurso: str | None = None,
) -> list[dict[str, Any]]:
    """Rows of an exact pool face (N19.4); no rows unless the pool is evaluated."""
    if name not in FACES:
        raise ValueError(f"Face de pool exata não suportada: {name}")
    if pool.get("status") != EVALUATED:
        return []
    instances = [
        i
        for i in pool["instancias"]
        if (instancia is None or i["instancia"] == instancia) and (recurso is None or i["recurso"] == recurso)
    ]
    if name == "instancia_ciclo_vida":
        return instances[:top_n]
    acc: dict[tuple[str, str], Fraction] = {}
    for inst in instances:
        for row in inst["por_estado_categoria"]:
            key = (row["estado"], row["categoria"])
            acc[key] = acc.get(key, Fraction(0)) + Fraction(row["valor"])
    return _state_category(acc)[:top_n]
