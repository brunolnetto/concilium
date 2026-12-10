"""Exact analytics cube, derived on demand from the attributed P20 events and the P21 layers (P23 N18, #232).

One cell per attributed P20 event (week x category x scope/activity x source), valued
with its exact cost and, per TCU price layer of its category, the same exact fraction
of the layer as its share of the category cost. Faces are exact group-bys of the
cells. Never persisted; no number unless the exact result is evaluated and the cells
reproduce the recorded postings, category costs, total cost and certified price.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from fractions import Fraction
from typing import TYPE_CHECKING, Any

from concilium.application.scheduling.exact_financial_view import AVALIADO, build_exact_financial_view

if TYPE_CHECKING:
    from concilium.application.services.analytics.cube_projection_views import FaceGranularity

SCHEMA = "concilium.exact-cube.v1"
EVALUATED = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
CATEGORY_ORDER = ("MO", "EQ", "MAT", "COMB", "IND")
_LAYERS = (("overhead_ac", "overhead_ac"), ("overhead_rsg", "overhead_rsg"), ("overhead_df", "overhead_df"),
           ("lucro", "profit"))
_FIXED_COMPONENTS = ("custo", "overhead_ac", "overhead_rsg", "overhead_df", "lucro")
FACES = ("tempo_natureza", "tempo_componente", "categoria_componente", "atividade_componente")
# N18.4: faces que alimentam só os gráficos do cubo.
CHART_FACES = ("direto_temporal_categoria", "indireto_temporal_categoria", "direto_atividade_temporal")
_COST_ONLY = frozenset({"tempo_natureza", *CHART_FACES})
_FACE_KEYS = {
    "tempo_natureza": ("periodo", "natureza"),
    "tempo_componente": ("periodo", "componente"),
    "categoria_componente": ("categoria", "componente"),
    "atividade_componente": ("atividade", "componente"),
    "direto_temporal_categoria": ("periodo", "categoria"),
    "indireto_temporal_categoria": ("periodo", "natureza_evento"),
    "direto_atividade_temporal": ("periodo", "atividade"),
}


def _map(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _read(source: Any, key: str) -> Any:
    if isinstance(source, Mapping):
        return source.get(key)
    return getattr(source, key, None)


def _q(value: Any) -> Fraction:
    return Fraction(str(value))


def _not_evaluated(reasons: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": reasons}


def _incoherent(detail: str) -> dict[str, Any]:
    return _not_evaluated([
        {
            "code": "CUBO_INCOERENTE",
            "message": "As células não reproduzem os lançamentos, as camadas ou o preço registrados (N18.3).",
            "detail": detail,
        }
    ])


def _event_key(event: Mapping[str, Any]) -> tuple[str, str, Fraction, str]:
    return (repr(event["event_id"]), str(event["category"]), _q(event["amount"]), str(event["week"]))


def component_order(name: str) -> tuple[int, str]:
    """N18.4: custo, overhead_ac, overhead_rsg, overhead_df, lucro, then tributo:* by name."""
    if name in _FIXED_COMPONENTS:
        return (_FIXED_COMPONENTS.index(name), "")
    return (len(_FIXED_COMPONENTS), name)


def _cell(event: Mapping[str, Any], layer: Mapping[str, Any]) -> dict[str, Any] | str:
    category = str(event["category"])
    cost_c = _q(layer["cost"])
    amount = _q(event["amount"])
    parts = [(name, _q(layer[key])) for name, key in _LAYERS]
    parts += [(f"tributo:{tax}", _q(v)) for tax, v in sorted(_map(layer.get("taxes")).items())]
    components: dict[str, Fraction] = {"custo": amount}
    for name, total in parts:
        if cost_c == 0:
            if total != 0:
                return f"camada {name} de {category} sem custo"
            components[name] = Fraction(0)
        else:
            components[name] = amount * total / cost_c
    scope = event.get("owner_scope")
    return {
        "semana": str(event["week"]),
        "categoria": category,
        "natureza": "indireto" if category == "IND" else "direto",
        "escopo": scope,
        "atividade": event.get("activity_id") if scope == "ACTIVITY" else None,
        "source": event.get("source"),
        "natureza_evento": event.get("nature"),
        "componentes": components,
    }


def build_exact_cube(canonical: Any) -> dict[str, Any]:
    """The exact cube of ``canonical`` (model or JSON mapping), N18."""
    view = build_exact_financial_view(canonical)
    if view.get("status") != AVALIADO:
        return _not_evaluated([dict(r) for r in view.get("reasons") or []])
    resultado = _read(canonical, "resultado")
    p20 = _map(_read(resultado, "p20_financial_reconciliation"))
    events = p20.get("event_attribution")
    by_category = _map(_read(resultado, "markup_layers")).get("by_category")
    if not isinstance(events, list) or not isinstance(by_category, Mapping):
        return _not_evaluated([
            {
                "code": "CELULAS_AUSENTES",
                "message": "O resultado exato não registra a atribuição dos eventos ou as camadas (N18.1).",
                "detail": None,
            }
        ])
    try:
        postings = p20.get("postings") or []
        if Counter(_event_key(_map(e)) for e in events) != Counter(_event_key(_map(p)) for p in postings):
            return _incoherent("a atribuição não reproduz os lançamentos")
        cells: list[dict[str, Any]] = []
        for raw in events:
            event = _map(raw)
            layer = by_category.get(str(event["category"]))
            if not isinstance(layer, Mapping):
                return _incoherent(f"sem camadas para {event['category']}")
            cell = _cell(event, layer)
            if isinstance(cell, str):
                return _incoherent(cell)
            cells.append(cell)
        for category, layer in by_category.items():
            lay = _map(layer)
            values = [_q(lay[key]) for _, key in _LAYERS] + [_q(v) for v in _map(lay.get("taxes")).values()]
            if _q(lay["cost"]) == 0 and any(v != 0 for v in values):
                return _incoherent(f"camada de {category} sem custo")
            cost = sum((c["componentes"]["custo"] for c in cells if c["categoria"] == category), Fraction(0))
            if cost != _q(_map(layer)["cost"]):
                return _incoherent(f"custo de {category}: {cost} != {_map(layer)['cost']}")
        diagnostics = _map(_read(resultado, "pricing_diagnostics"))
        price, total_cost = _q(diagnostics["operational_price"]), _q(diagnostics["total_cost"])
    except (KeyError, ValueError, TypeError, ZeroDivisionError) as exc:
        return _incoherent(f"evento ou camada ilegível: {exc}")
    cell_cost = sum((c["componentes"]["custo"] for c in cells), Fraction(0))
    cell_price = sum((sum(c["componentes"].values(), Fraction(0)) for c in cells), Fraction(0))
    if cell_price != price or cell_cost != total_cost:
        return _incoherent(f"preço {cell_price} vs {price}; custo {cell_cost} vs {total_cost}")
    for c in cells:
        c["preco"] = str(sum(c["componentes"].values(), Fraction(0)))
        c["componentes"] = {k: str(v) for k, v in c["componentes"].items()}
    return {
        "schema": SCHEMA,
        "status": EVALUATED,
        "total_custo": str(cell_cost),
        "total_preco": str(cell_price),
        "n_celulas": len(cells),
        "celulas": cells,
    }


def cube_face(
    cube: Mapping[str, Any],
    face: str,
    granularidade: FaceGranularity = "mes",
    top_n: int = 300,
    *,
    categoria: str | None = None,
    componente: str | None = None,
    atividade: str | None = None,
) -> list[dict[str, str]]:
    """N18.4: exact group-by of the (filtered) cells; ``[]`` outside ``AVALIADO``."""
    from concilium.application.services.analytics.cube_projection_views import bucket_from_week_iso

    if face not in FACES and face not in CHART_FACES:
        raise ValueError(f"Face de projeção não suportada: {face}")
    if cube.get("status") != EVALUATED:
        return []
    sums: dict[tuple[str, str], Fraction] = {}
    for cell in cube["celulas"]:
        if categoria is not None and cell["categoria"] != categoria:
            continue
        if atividade is not None and cell["atividade"] != atividade:
            continue
        for comp, value in cell["componentes"].items():
            if componente is not None and comp != componente:
                continue
            if face in _COST_ONLY and comp != "custo":
                continue
            periodo = bucket_from_week_iso(cell["semana"], granularidade)
            act = cell["atividade"] if cell["atividade"] is not None else f"SEM_ATIVIDADE:{cell['escopo']}"
            direto = cell["natureza"] == "direto"
            if face == "tempo_natureza":
                key = (periodo, cell["natureza"])
            elif face == "tempo_componente":
                key = (periodo, comp)
            elif face == "categoria_componente":
                key = (cell["categoria"], comp)
            elif face == "atividade_componente":
                key = (act, comp)
            elif face == "direto_temporal_categoria" and direto:
                key = (periodo, cell["categoria"])
            elif face == "indireto_temporal_categoria" and not direto:
                key = (periodo, str(cell["natureza_evento"]))
            elif face == "direto_atividade_temporal" and direto:
                key = (periodo, act)
            else:
                continue
            sums[key] = sums.get(key, Fraction(0)) + Fraction(value)

    def order(key: tuple[str, str]) -> tuple[Any, ...]:
        if face in ("tempo_natureza", "indireto_temporal_categoria"):
            return key
        if face == "direto_temporal_categoria":
            rank = CATEGORY_ORDER.index(key[1]) if key[1] in CATEGORY_ORDER else len(CATEGORY_ORDER)
            return (key[0], rank, key[1])
        if face == "direto_atividade_temporal":
            return (key[0], key[1].startswith("SEM_ATIVIDADE:"), key[1])
        if face == "tempo_componente":
            return (key[0], component_order(key[1]))
        if face == "categoria_componente":
            rank = CATEGORY_ORDER.index(key[0]) if key[0] in CATEGORY_ORDER else len(CATEGORY_ORDER)
            return (rank, key[0], component_order(key[1]))
        return (key[0].startswith("SEM_ATIVIDADE:"), key[0], component_order(key[1]))

    first, second = _FACE_KEYS[face]
    rows = [
        {first: key[0], second: key[1], "valor": str(value)}
        for key, value in sorted(sums.items(), key=lambda kv: order(kv[0]))
        if value != 0
    ]
    return rows[:top_n]


__all__ = ["CHART_FACES", "FACES", "SCHEMA", "build_exact_cube", "component_order", "cube_face"]
