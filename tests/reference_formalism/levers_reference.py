"""Independent stdlib oracle for P23 N31 (#263): the ranked exact levers.

Written apart from production. It generates the fixed N31.1 candidate list from the version's
journey terms and ranks N30 results: gates PASS first, then the exact cost delta, then the
candidate order; the recommendation is the first candidate that meets the N29.2 target.
"""

from __future__ import annotations

from fractions import Fraction as F

VERSION = "formalism-levers/1"
SCHEMA = "concilium.p23.levers.v1"
SHIFTS = (28, -28, 56, -56, 91, -91)


def candidates(project: dict) -> list[dict]:
    h, d = project["horas_dia"], project["dias_semana"]
    out = []
    for name, value, low, high in (("horas_dia", h + 1, 1, 24), ("horas_dia", h - 1, 1, 24),
                                   ("dias_semana", d + 1, 1, 7), ("dias_semana", d - 1, 1, 7)):
        if low <= value <= high:
            out.append({"tipo": "jornada", "parametros": {name: value}})
    out += [{"tipo": "inicio", "parametros": {"deslocamento_dias": s}} for s in SHIFTS]
    return out


def evaluate(case: dict) -> dict:
    ident = case["identidade"]
    if ident["status"] != "AVALIADO":
        return {"schema": SCHEMA, "status": "NOT_EVALUATED", "motivos": ident["motivos"]}
    ranked, skipped, base = [], [], None
    for order, (lever, res) in enumerate(zip(candidates(case["projeto"]), case["resultados"], strict=True)):
        if res["status"] != "AVALIADO":
            skipped.append({"ordem": order, "alavanca": lever, "motivos": res["motivos"]})
            continue
        base = base or res["base"]
        ranked.append({"ordem": order, "alavanca": res["alavanca"], "deltas": res["deltas"],
                       "gates": res["cenario"]["gates"], "meta": res["meta"]})
    ranked.sort(key=lambda c: (c["gates"] != "PASS", F(c["deltas"]["custo"]), c["ordem"]))
    best = next((c for c in ranked if c["meta"]["atende_alvo"]), None)
    if best is not None:
        why = None
    elif not ranked:
        why = "SEM_CANDIDATO_AVALIADO"
    elif any(c["gates"] == "PASS" for c in ranked):
        why = "SEM_REDUCAO_COM_GATES"
    else:
        why = "GATES_NAO_ATENDIDOS"
    return {"schema": SCHEMA, "status": "AVALIADO", "base": base, "candidatos": ranked,
            "nao_avaliados": skipped, "recomendada": best, "motivo_sem_recomendacao": why}
