"""Exact decomposition of the per-item break-even gap, derived on demand (P23 N23.3, N25, #258).

Splits gap_i = C_i - C^cat_i (N24) into allocation, contractual tariff, journey, calendar,
weather, closure and consumables columns that sum exactly to the gap. Reads only exact
witnesses: the per-item catalog rates persisted with the envelope (N22.1), the schedule's
exact per-front rate (N25.1), the integer fronts per week and the 4-decimal calendar and
weather factors checked against their sources. Any missing or divergent witness leaves the
whole decomposition NOT_EVALUATED with the reasons; the gap itself stays exact (N24).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from fractions import Fraction
from typing import Any

AVALIADO = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
COLUNAS = ("alocacao", "tarifa", "jornada", "calendario", "clima", "fechamento", "consumiveis")
ROTULOS = {
    "alocacao": "Alocação",
    "tarifa": "Tarifa contratual",
    "jornada": "Jornada",
    "calendario": "Calendário",
    "clima": "Clima",
    "fechamento": "Fechamento",
    "consumiveis": "Consumíveis",
}
# N25.5 (#281): structural (contracts and inputs vs the catalog), circumstantial (this project's
# window, site and regime — never evidence about the catalog, N27) and allocation (pool).
BLOCOS: dict[str, tuple[str, ...]] = {
    "estrutural": ("tarifa", "consumiveis"),
    "circunstancial": ("jornada", "calendario", "clima", "fechamento"),
    "alocacao": ("alocacao",),
}
ROTULOS_BLOCOS = {"estrutural": "Estrutural", "circunstancial": "Circunstancial", "alocacao": "Alocação"}
NOTA_BLOCOS = (
    "Estrutural = tarifa + consumíveis (contratos e insumos contra o catálogo); circunstancial = jornada + "
    "calendário + clima + fechamento (janela, local e regime desta obra — não indica erro de catálogo); "
    "alocação = standby + mob/desmob. O catálogo não é ajustado por um plano (P23 N27)."
)


def blocos_de(cols: Mapping[str, Any]) -> dict[str, Fraction]:
    """N25.5: the three exact block subtotals of a column row."""
    return {b: sum((Fraction(str(cols[c])) for c in membros), Fraction(0)) for b, membros in BLOCOS.items()}

_MENSAGENS = {
    "TAXAS_AUSENTES": "O envelope de catálogo do item não persiste γ^K, ρ e d·h (N22.1).",
    "TAXAS_INCOERENTES": "As taxas de catálogo do item não reproduzem o seu custo contratual (N25.2).",
    "TAXA_SEM_TESTEMUNHA": "O cronograma não tem testemunha exata da taxa por frente da atividade (N25.1).",
    "PRODUTIVIDADE_DIVERGENTE": "A taxa por frente do cronograma difere da produtividade de catálogo ρ_i (N25.2).",
    "FATOR_SEM_TESTEMUNHA": "Um fator semanal do cronograma não é o valor exato da sua origem (N25.2).",
    "FECHAMENTO_FORA_DA_SEMANA_FINAL": "O fechamento não cabe na última semana das atividades do item (N25.2).",
}


class _Falha(Exception):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


def _q(value: Any) -> Fraction:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"not an exact number: {value!r}")
    return Fraction(str(value))


def _week_order(key: str) -> tuple[int, int]:
    year, week = key.split("-W")
    return int(year), int(week)


def _month_of(key: str) -> str:
    year, week = _week_order(key)
    return f"{date.fromisocalendar(year, week, 1).month:02d}"


def _fonte_clima(semana: str, fontes: Mapping[str, Any]) -> Any:
    semanal = fontes.get("clima_semanal") or {}
    if semana in semanal:
        return semanal[semana]
    mensal = fontes.get("clima_mensal") or {}
    return mensal.get(_month_of(semana), 1.0)


def _check_factor(cell: Any, source: Any, label: str) -> Fraction:
    value = _q(cell)
    if not (0 <= value <= 1) or value != _q(source):
        raise _Falha("FATOR_SEM_TESTEMUNHA", label)
    return value


def _item_columns(
    item: Mapping[str, Any],
    env: Mapping[str, Any],
    custo_rows: list[Mapping[str, Any]],
    weeks_by_activity: Mapping[str, Mapping[str, Any]],
    regime: Mapping[str, Any],
    fontes: Mapping[str, Any],
    q: Fraction,
) -> dict[str, Fraction]:
    ident = str(item["item"])
    try:
        gamma, rho, horas = (_q(env[k]) for k in ("taxa_contratual_horaria", "produtividade_horaria", "horas_semana"))
    except (KeyError, ValueError) as exc:
        raise _Falha("TAXAS_AUSENTES", ident) from exc
    cat_k, cat_v = _q(env["contratual"]), _q(env["consumivel"])
    d, h, h_imp = (_q(regime[k]) for k in ("dias_semana", "horas_dia", "horas_improdutivas_dia"))
    if min(gamma, rho, horas) <= 0 or q * gamma / rho != cat_k or horas != d * h:
        raise _Falha("TAXAS_INCOERENTES", ident)
    t_cat = gamma * horas
    f_j = (h - h_imp) / h

    soma_m = soma_j = soma_c = soma_p = Fraction(0)
    capacidade_final = Fraction(0)
    for row in custo_rows:
        aid = str(row["atividade"])
        atividade = weeks_by_activity.get(aid) or {}
        taxa = atividade.get("taxa")
        if taxa is None:
            raise _Falha("TAXA_SEM_TESTEMUNHA", f"{ident}/{aid}")
        if _q(taxa) != rho:
            raise _Falha("PRODUTIVIDADE_DIVERGENTE", f"{ident}/{aid}")
        semanas = sorted(atividade.get("semanas") or [], key=lambda s: _week_order(str(s["semana"])))
        for pos, cell in enumerate(semanas):
            wk = str(cell["semana"])
            m = cell["m"]
            if isinstance(m, bool) or not isinstance(m, int) or m < 0:
                raise _Falha("FATOR_SEM_TESTEMUNHA", f"{ident}/{aid}/{wk}")
            fonte_c = (fontes.get("calendario") or {}).get(wk, 1.0)
            fc = _check_factor(cell["calendario"], fonte_c, f"{ident}/{aid}/{wk}")
            fp = _check_factor(cell["clima"], _fonte_clima(wk, fontes), f"{ident}/{aid}/{wk}")
            if _q(cell["jornada"]) != _q(round(float(f_j), 4)):
                raise _Falha("FATOR_SEM_TESTEMUNHA", f"{ident}/{aid}/{wk}")
            soma_m += m
            soma_j += m * (1 - f_j)
            soma_c += m * f_j * (1 - fc)
            soma_p += m * f_j * fc * (1 - fp)
            if pos == len(semanas) - 1:
                capacidade_final += t_cat * m * f_j * fc * fp
    efetivo = soma_m - soma_j - soma_c - soma_p  # Σ m f^J f^C f^P
    fechamento = t_cat * efetivo - cat_k
    if not (0 <= fechamento <= capacidade_final):
        raise _Falha("FECHAMENTO_FORA_DA_SEMANA_FINAL", ident)

    ativo = sum((_q(r["contratual_ativo"]) for r in custo_rows), Fraction(0))
    consumiveis = sum((_q(v) for r in custo_rows for v in (r.get("consumiveis") or {}).values()), Fraction(0))
    alocacao = sum((_q(r["standby_mobilizacao"]) for r in custo_rows), Fraction(0))
    return {
        "alocacao": alocacao,
        "tarifa": ativo - t_cat * soma_m,
        "jornada": t_cat * soma_j,
        "calendario": t_cat * soma_c,
        "clima": t_cat * soma_p,
        "fechamento": fechamento,
        "consumiveis": consumiveis - cat_v,
    }


def dominante(totais: Mapping[str, Fraction]) -> str | None:
    """N25.4: the column with the largest positive total, ties by the fixed column order."""
    best: str | None = None
    for col in COLUNAS:
        if totais[col] > 0 and (best is None or totais[col] > totais[best]):
            best = col
    return best


def decomposition_from(
    pe: Mapping[str, Any],
    custo: Mapping[str, Any],
    envelope_itens: Sequence[Mapping[str, Any]],
    regime: Mapping[str, Any],
    cronograma: Sequence[Mapping[str, Any]],
    fontes: Mapping[str, Any],
    eap: Sequence[Mapping[str, str]],
    atividades: Sequence[Mapping[str, str]],
) -> dict[str, Any]:
    """N25 over plain data (see ``build_exact_break_even_decomposition`` for the shapes)."""
    if pe.get("status") != AVALIADO:
        return {"status": NOT_EVALUATED, "motivos": [dict(m) for m in pe.get("motivos") or []]}
    eap_ids = {e["item"] for e in eap}
    parent = {a["atividade"]: a["eap_item_id"] for a in atividades}
    rows_by_item: dict[str, list[Mapping[str, Any]]] = {}
    for row in custo["atividades"]:
        aid = row["atividade"]
        rows_by_item.setdefault(aid if aid in eap_ids else parent[aid], []).append(row)
    env_by_item = {str(e["item"]): e for e in envelope_itens}
    weeks = {str(a["atividade"]): a for a in cronograma}
    quantidade = {e["item"]: Fraction(e["Q"]) for e in eap}

    linhas: list[dict[str, Any]] = []
    motivos: list[dict[str, Any]] = []
    for item in pe["itens"]:
        ident = str(item["item"])
        try:
            cols = _item_columns(
                item, env_by_item.get(ident) or {}, rows_by_item[ident], weeks, regime, fontes, quantidade[ident]
            )
        except _Falha as falha:
            motivos.append({"code": falha.code, "message": _MENSAGENS[falha.code], "detail": falha.detail})
            continue
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            motivos.append({"code": "FATOR_SEM_TESTEMUNHA", "message": _MENSAGENS["FATOR_SEM_TESTEMUNHA"],
                            "detail": ident})
            continue
        if sum(cols.values(), Fraction(0)) != _q(item["gap"]):  # telescoping identity, N25.3
            raise AssertionError(f"{ident}: decomposition does not close the gap")
        blocos = blocos_de(cols)
        if sum(blocos.values(), Fraction(0)) != _q(item["gap"]):  # N25.5
            raise AssertionError(f"{ident}: blocks do not close the gap")
        linhas.append({
            "item": ident, **{c: str(cols[c]) for c in COLUNAS}, "blocos": {b: str(v) for b, v in blocos.items()},
        })
    if motivos:
        return {"status": NOT_EVALUATED, "motivos": motivos}
    totais = {c: sum((Fraction(r[c]) for r in linhas), Fraction(0)) for c in COLUNAS}
    return {
        "status": AVALIADO,
        "colunas": list(COLUNAS),
        "itens": linhas,
        "totais": {c: str(v) for c, v in totais.items()},
        "totais_blocos": {b: str(v) for b, v in blocos_de(totais).items()},
        "dominante": dominante(totais),
    }


def _read(source: Any, key: str) -> Any:
    if isinstance(source, Mapping):
        return source.get(key)
    return getattr(source, key, None)


def _num(value: Any) -> Any:
    """Plain JSON number/str of a persisted value (floats keep their shortest repr)."""
    return value if isinstance(value, (int, str)) and not isinstance(value, bool) else (
        str(value) if isinstance(value, float) else value
    )


def schedule_witness(canonical: Any) -> list[dict[str, Any]]:
    """``[{atividade, taxa, semanas: [{semana, m, calendario, clima, jornada}]}]`` from the cronograma."""
    cronograma = _read(canonical, "cronograma")
    out: list[dict[str, Any]] = []
    for sa in _read(cronograma, "scheduled_activities") or []:
        semanas = []
        for wk, cell in (_read(sa, "distribuicao_semanal") or {}).items():
            semanas.append({
                "semana": str(wk),
                "m": _read(cell, "num_equipes"),
                "calendario": _num(_read(cell, "fator_calendario")),
                "clima": _num(_read(cell, "fator_clima")),
                "jornada": _num(_read(cell, "fator_jornada")),
            })
        out.append({
            "atividade": str(_read(sa, "activity_id")),
            "taxa": _read(sa, "produtividade_por_frente_exata"),
            "semanas": semanas,
        })
    return out


def schedule_sources(canonical: Any) -> dict[str, Any]:
    """The canonical origins of the calendar and weather factors (N25.2)."""
    prat = _read(canonical, "praticabilidade")
    return {
        "calendario": {k: _num(v) for k, v in (_read(canonical, "fator_calendario_semanal") or {}).items()},
        "clima_semanal": {k: _num(v) for k, v in (_read(prat, "percentual_produtivo_semanal") or {}).items()},
        "clima_mensal": {k: _num(v) for k, v in (_read(prat, "percentual_produtivo_mensal") or {}).items()},
    }


def build_exact_break_even_decomposition(
    canonical: Any, pe: Mapping[str, Any], custo: Mapping[str, Any]
) -> dict[str, Any]:
    """N25 for ``canonical`` given its N24 view ``pe`` and the N20 view ``custo`` it was built from."""
    if pe.get("status") != AVALIADO:
        return decomposition_from(pe, {}, [], {}, [], {}, [], [])
    regime = _read(_read(canonical, "projeto"), "regime_trabalho")
    envelope = _read(_read(canonical, "resultado"), "catalog_envelope") or {}
    return decomposition_from(
        pe,
        custo,
        list(_read(envelope, "itens") or []),
        {k: _num(_read(regime, k)) for k in ("dias_semana", "horas_dia", "horas_improdutivas_dia")},
        schedule_witness(canonical),
        schedule_sources(canonical),
        [{"item": str(_read(e, "item_id")), "Q": str(_read(e, "quantitativo"))} for e in _read(canonical, "eap") or []],
        [
            {"atividade": str(_read(a, "atividade_id")), "eap_item_id": str(_read(a, "eap_item_id"))}
            for a in _read(canonical, "atividades") or []
        ],
    )
