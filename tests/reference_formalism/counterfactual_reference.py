"""Independent stdlib oracle for P23 N30 (#262): the exact counterfactual evaluator.

Written apart from production. From the identity re-run and the scenario re-run (their errors,
exact financial view subset and N24 view subset) it validates the lever (N30.3), transforms the
project terms the lever touches, checks the state in the N30.5 order and returns the facts of
both sides, the exact deltas (N30.6) and the target flags of N29.2.
"""

from __future__ import annotations

from datetime import date, timedelta
from fractions import Fraction as F

VERSION = "formalism-counterfactual/1"
SCHEMA = "concilium.p23.counterfactual.v1"
LEVERS = ("frentes", "jornada", "inicio", "equipe", "tarifa")
RANGES = {"horas_dia": (1, 24), "dias_semana": (1, 7)}

MESSAGES = {
    "PARAMETRO_INVALIDO": "A alavanca ou os seus parâmetros não são válidos (N30.3).",
    "ALAVANCA_SEM_TRANSFORMACAO": "Esta alavanca de N29 ainda não tem transformação exata (#263).",
    "CENARIO_COM_ERRO": "A reexecução terminou com erro de validação (N30.5).",
    "BASE_NAO_AVALIADA": "A visão exata da identidade reexecutada não está avaliada (N30.5).",
    "REEXECUCAO_DIVERGENTE": "A identidade reexecutada difere da versão persistida (N30.2).",
    "CENARIO_NAO_AVALIADO": "A visão exata do cenário não está avaliada (N30.5).",
}


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _reason(code: str, detail: str | None) -> dict:
    return {"code": code, "message": MESSAGES[code], "detail": detail}


def _lever(lever: dict, project: dict) -> tuple[dict | None, dict | None, dict | None]:
    """(normalised parameters, scenario project terms, reason)."""
    kind, params = lever.get("tipo"), lever.get("parametros")
    if kind not in LEVERS:
        return None, None, _reason("PARAMETRO_INVALIDO", f"tipo: {kind!r} fora de N29.1")
    if not isinstance(params, dict):
        return None, None, _reason("PARAMETRO_INVALIDO", "parametros: objeto exigido")
    if kind == "jornada":
        if not params or set(params) - set(RANGES):
            return None, None, _reason("PARAMETRO_INVALIDO", "jornada: horas_dia e/ou dias_semana")
        for name, value in params.items():
            low, high = RANGES[name]
            if not _whole(value) or not low <= value <= high:
                return None, None, _reason("PARAMETRO_INVALIDO", f"{name}: inteiro em {low}..{high}")
        norm = {"horas_dia": params.get("horas_dia", project["horas_dia"]),
                "dias_semana": params.get("dias_semana", project["dias_semana"])}
        return norm, {**project, **norm}, None
    if kind == "inicio":
        if set(params) != {"deslocamento_dias"} or not _whole(params["deslocamento_dias"]):
            return None, None, _reason("PARAMETRO_INVALIDO", "inicio: deslocamento_dias inteiro")
        shift = timedelta(days=params["deslocamento_dias"])
        moved = {k: (date.fromisoformat(project[k]) + shift).isoformat() for k in ("data_inicio", "data_termino")}
        return {"deslocamento_dias": params["deslocamento_dias"]}, {**project, **moved}, None
    return None, None, _reason("ALAVANCA_SEM_TRANSFORMACAO", kind)


def _not_evaluated(lever: dict, reasons: list[dict]) -> dict:
    return {"schema": SCHEMA, "status": "NOT_EVALUATED", "alavanca": dict(lever), "motivos": reasons}


def _view_reasons(code: str, side: dict) -> list[dict]:
    out = []
    for view, key in (("financeiro", "reasons"), ("pe", "motivos")):
        if side[view]["status"] != "AVALIADO":
            for r in side[view].get(key) or []:
                out.append(_reason(code, f"{view} {r['code']}: {r.get('detail') or r.get('message')}"))
            if not side[view].get(key):
                out.append(_reason(code, f"{view}: sem motivo registrado"))
    return out


def _facts(side: dict) -> dict:
    fin, pe = side["financeiro"], side["pe"]
    return {
        "custo": {
            "total": str(F(fin["cost"]["total"])),
            "direto": str(F(fin["cost"]["direct"])),
            "indireto": str(F(fin["cost"]["indirect"])),
        },
        "preco": str(F(fin["price"])),
        "gates": fin["gates"]["status"],
        "catalogo": str(F(pe["totais"]["catalogo"])),
        "itens": [{"item": i["item"], "custo": str(F(i["custo"])), "catalogo": str(F(i["catalogo"]))}
                  for i in pe["itens"]],
    }


def evaluate(case: dict) -> dict:
    lever = case["alavanca"]
    params, scenario_project, reason = _lever(lever, case["projeto"])
    if reason is not None:
        return _not_evaluated(lever, [reason])
    ident, scen = case["identidade"], case["cenario"]
    if ident["erros"]:
        return _not_evaluated(lever, [_reason("CENARIO_COM_ERRO", f"identidade: {e}") for e in ident["erros"]])
    base_reasons = _view_reasons("BASE_NAO_AVALIADA", ident)
    if base_reasons:
        return _not_evaluated(lever, base_reasons)
    if not case["reproduz"]:
        return _not_evaluated(lever, [_reason("REEXECUCAO_DIVERGENTE", None)])
    if scen["erros"]:
        return _not_evaluated(lever, [_reason("CENARIO_COM_ERRO", f"cenario: {e}") for e in scen["erros"]])
    scen_reasons = _view_reasons("CENARIO_NAO_AVALIADO", scen)
    if scen_reasons:
        return _not_evaluated(lever, scen_reasons)
    base, after = _facts(ident), _facts(scen)
    if [i["item"] for i in base["itens"]] != [i["item"] for i in after["itens"]]:
        return _not_evaluated(lever, [_reason(
            "CENARIO_NAO_AVALIADO", "itens do envelope divergem entre identidade e cenário")])
    item_deltas = [
        {"item": b["item"], "custo": str(F(a["custo"]) - F(b["custo"])),
         "catalogo": str(F(a["catalogo"]) - F(b["catalogo"]))}
        for b, a in zip(base["itens"], after["itens"], strict=True)
    ]
    delta_total = F(after["custo"]["total"]) - F(base["custo"]["total"])
    pe_delta = F(scen["pe"]["totais"]["custo"]) - F(ident["pe"]["totais"]["custo"])
    assert sum((F(d["custo"]) for d in item_deltas), F(0)) == pe_delta, "N30.6 item sum"
    gates_pass = after["gates"] == "PASS"
    return {
        "schema": SCHEMA,
        "status": "AVALIADO",
        "alavanca": {"tipo": lever["tipo"], "parametros": params},
        "projeto_cenario": scenario_project,
        "declaracao_p21": case["declaracao_p21"],
        "base": base,
        "cenario": after,
        "deltas": {
            "custo": str(delta_total),
            "preco": str(F(after["preco"]) - F(base["preco"])),
            "catalogo": str(F(after["catalogo"]) - F(base["catalogo"])),
            "itens": item_deltas,
        },
        "meta": {"gates_pass": gates_pass, "reduz_custo": delta_total < 0,
                 "atende_alvo": gates_pass and delta_total < 0},
    }
