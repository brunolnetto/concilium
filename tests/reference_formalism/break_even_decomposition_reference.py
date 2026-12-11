"""Independent stdlib oracle for P23 N25 (#258): exact decomposition of the break-even gap.

Written apart from production: per item it rebuilds C_i and C^cat_i, the catalog weekly
rate T^cat = gamma_K * d * h, and walks the activities' weeks with the factor product
p_j = f^J f^C_j f^P_j. The columns are taken one by one from the N25.3 formulas; the gap
is checked to equal their sum. N25.5 (#281): the columns are grouped into the structural,
circumstantial and allocation blocks, which also sum to the gap.
"""

from __future__ import annotations

import datetime
from fractions import Fraction as F

VERSION = "formalism-break-even-decomposition/2"
ORDEM = ("alocacao", "tarifa", "jornada", "calendario", "clima", "fechamento", "consumiveis")
BLOCOS = {
    "estrutural": ("tarifa", "consumiveis"),
    "circunstancial": ("jornada", "calendario", "clima", "fechamento"),
    "alocacao": ("alocacao",),
}


def _blocos(col: dict) -> dict:
    return {b: str(sum((F(col[k]) for k in ks), F(0))) for b, ks in BLOCOS.items()}
TEXTO = {
    "TAXAS_AUSENTES": "O envelope de catálogo do item não persiste γ^K, ρ e d·h (N22.1).",
    "TAXAS_INCOERENTES": "As taxas de catálogo do item não reproduzem o seu custo contratual (N25.2).",
    "TAXA_SEM_TESTEMUNHA": "O cronograma não tem testemunha exata da taxa por frente da atividade (N25.1).",
    "PRODUTIVIDADE_DIVERGENTE": "A taxa por frente do cronograma difere da produtividade de catálogo ρ_i (N25.2).",
    "FATOR_SEM_TESTEMUNHA": "Um fator semanal do cronograma não é o valor exato da sua origem (N25.2).",
    "FECHAMENTO_FORA_DA_SEMANA_FINAL": "O fechamento não cabe na última semana das atividades do item (N25.2).",
}


class Recusa(Exception):
    pass


def _r(code: str, detail: str) -> Recusa:
    return Recusa({"code": code, "message": TEXTO[code], "detail": detail})


def _ordem_semana(s: str) -> tuple[int, int]:
    a, w = s.split("-W")
    return (int(a), int(w))


def _clima_origem(semana: str, fontes: dict):
    if semana in fontes.get("clima_semanal", {}):
        return fontes["clima_semanal"][semana]
    a, w = _ordem_semana(semana)
    mes = f"{datetime.date.fromisocalendar(a, w, 1).month:02d}"
    return fontes.get("clima_mensal", {}).get(mes, 1.0)


def _item(ident, q, env, linhas_custo, cron, regime, fontes):
    for k in ("taxa_contratual_horaria", "produtividade_horaria", "horas_semana"):
        if env.get(k) is None:
            raise _r("TAXAS_AUSENTES", ident)
    gamma = F(str(env["taxa_contratual_horaria"]))
    rho = F(str(env["produtividade_horaria"]))
    H = F(str(env["horas_semana"]))
    d, h, h0 = F(str(regime["dias_semana"])), F(str(regime["horas_dia"])), F(str(regime["horas_improdutivas_dia"]))
    kcat, vcat = F(env["contratual"]), F(env["consumivel"])
    if gamma <= 0 or rho <= 0 or H <= 0 or H != d * h or q * gamma / rho != kcat:
        raise _r("TAXAS_INCOERENTES", ident)
    tcat = gamma * H
    fj = (h - h0) / h
    semanas = []  # (m, fC, fP, ultima)
    for linha in linhas_custo:
        a = linha["atividade"]
        reg = cron.get(a)
        if reg is None or reg.get("taxa") is None:
            raise _r("TAXA_SEM_TESTEMUNHA", f"{ident}/{a}")
        if F(str(reg["taxa"])) != rho:
            raise _r("PRODUTIVIDADE_DIVERGENTE", f"{ident}/{a}")
        celulas = sorted(reg["semanas"], key=lambda c: _ordem_semana(c["semana"]))
        for i, c in enumerate(celulas):
            onde = f"{ident}/{a}/{c['semana']}"
            m = c["m"]
            if type(m) is not int or m < 0:
                raise _r("FATOR_SEM_TESTEMUNHA", onde)
            fc = F(str(c["calendario"]))
            if not (0 <= fc <= 1) or fc != F(str(fontes.get("calendario", {}).get(c["semana"], 1.0))):
                raise _r("FATOR_SEM_TESTEMUNHA", onde)
            fp = F(str(c["clima"]))
            if not (0 <= fp <= 1) or fp != F(str(_clima_origem(c["semana"], fontes))):
                raise _r("FATOR_SEM_TESTEMUNHA", onde)
            if F(str(c["jornada"])) != F(str(round(float(fj), 4))):
                raise _r("FATOR_SEM_TESTEMUNHA", onde)
            semanas.append((m, fc, fp, i == len(celulas) - 1))
    p = [(m, fj * fc * fp, ult) for m, fc, fp, ult in semanas]
    fechamento = sum((tcat * m * pj for m, pj, _ in p), F(0)) - kcat
    teto = sum((tcat * m * pj for m, pj, ult in p if ult), F(0))
    if fechamento < 0 or fechamento > teto:
        raise _r("FECHAMENTO_FORA_DA_SEMANA_FINAL", ident)
    col = {
        "alocacao": sum((F(x["standby_mobilizacao"]) for x in linhas_custo), F(0)),
        "tarifa": sum((F(x["contratual_ativo"]) for x in linhas_custo), F(0))
        - sum((tcat * m for m, _, _, _ in semanas), F(0)),
        "jornada": sum((tcat * m * (1 - fj) for m, _, _, _ in semanas), F(0)),
        "calendario": sum((tcat * m * fj * (1 - fc) for m, fc, _, _ in semanas), F(0)),
        "clima": sum((tcat * m * fj * fc * (1 - fp) for m, fc, fp, _ in semanas), F(0)),
        "fechamento": fechamento,
        "consumiveis": sum((F(v) for x in linhas_custo for v in x.get("consumiveis", {}).values()), F(0)) - vcat,
    }
    custo = sum((F(x["total"]) for x in linhas_custo), F(0))
    assert sum(col.values(), F(0)) == custo - (kcat + vcat), ident
    return col


def evaluate(case: dict) -> dict:
    custo = case["custo"]
    if custo["status"] != "AVALIADO":
        return {"status": "NOT_EVALUATED", "motivos": custo["motivos"]}
    eap = {e["item"]: F(e["Q"]) for e in case["eap"]}
    pai = {a["atividade"]: a["eap_item_id"] for a in case["atividades"]}
    por_item: dict = {}
    for linha in custo["atividades"]:
        a = linha["atividade"]
        por_item.setdefault(a if a in eap else pai[a], []).append(linha)
    cron = {c["atividade"]: c for c in case["cronograma"]}
    itens, motivos = [], []
    for env in case["envelope_itens"]:
        ident = env["item"]
        try:
            col = _item(ident, eap[ident], env, por_item[ident], cron, case["regime"], case["fontes"])
        except Recusa as r:
            motivos.append(r.args[0])
            continue
        itens.append({"item": ident, **{k: str(col[k]) for k in ORDEM}, "blocos": _blocos(col)})
    if motivos:
        return {"status": "NOT_EVALUATED", "motivos": motivos}
    tot = {k: sum((F(i[k]) for i in itens), F(0)) for k in ORDEM}
    positivos = [k for k in ORDEM if tot[k] > 0]
    dom = None
    if positivos:
        maior = max(tot[k] for k in positivos)
        dom = next(k for k in ORDEM if tot[k] == maior)
    return {"status": "AVALIADO", "colunas": list(ORDEM), "itens": itens,
            "totais": {k: str(v) for k, v in tot.items()}, "totais_blocos": _blocos(tot), "dominante": dom}
