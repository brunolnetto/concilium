"""Independent stdlib oracle for P23 N26 (#259): exact break-even backtracking.

Rebuilds C_i and C^cat_i per item from the raw cost and envelope rows, and solves each
closed-form inverse by isolating its parameter in gap_i(theta) = 0; the roundtrip is
re-evaluated by substitution.
"""

from __future__ import annotations

from fractions import Fraction as F

VERSION = "formalism-break-even-backtracking/1"
TEXTO = {
    "TAXAS_AUSENTES": "O envelope de catálogo do item deficitário não persiste γ^K e ρ (N22.1).",
    "FRENTES_AUSENTES": "O item deficitário não tem frente-semanas ou custo contratual ativo no cronograma (N26.1).",
}


def evaluate(case: dict) -> dict:
    custo = case["custo"]
    if custo["status"] != "AVALIADO":
        return {"status": "NOT_EVALUATED", "motivos": custo["motivos"]}
    eap = {e["item"]: F(e["Q"]) for e in case["eap"]}
    pai = {a["atividade"]: a["eap_item_id"] for a in case["atividades"]}
    semanas = {c["atividade"]: [s["m"] for s in c["semanas"]] for c in case["cronograma"]}
    linhas: dict = {}
    for x in custo["atividades"]:
        linhas.setdefault(x["atividade"] if x["atividade"] in eap else pai[x["atividade"]], []).append(x)
    out, sem, motivos = [], [], []
    for env in case["envelope_itens"]:
        i = env["item"]
        xs = linhas[i]
        c = sum((F(x["total"]) for x in xs), F(0))
        cat = F(env["contratual"]) + F(env["consumivel"])
        if c - cat <= 0:
            sem.append(i)
            continue
        if env.get("taxa_contratual_horaria") is None or env.get("produtividade_horaria") is None:
            motivos.append({"code": "TAXAS_AUSENTES", "message": TEXTO["TAXAS_AUSENTES"], "detail": i})
            continue
        g, r = F(env["taxa_contratual_horaria"]), F(env["produtividade_horaria"])
        if g <= 0 or r <= 0:
            motivos.append({"code": "TAXAS_AUSENTES", "message": TEXTO["TAXAS_AUSENTES"], "detail": i})
            continue
        if not all(x["atividade"] in semanas for x in xs):
            motivos.append({"code": "FRENTES_AUSENTES", "message": TEXTO["FRENTES_AUSENTES"], "detail": i})
            continue
        w = F(sum(sum(semanas[x["atividade"]]) for x in xs))
        sk = sum((F(x["contratual_ativo"]) for x in xs), F(0))
        if w <= 0 or sk <= 0:
            motivos.append({"code": "FRENTES_AUSENTES", "message": TEXTO["FRENTES_AUSENTES"], "detail": i})
            continue
        a = sum((F(x["standby_mobilizacao"]) for x in xs), F(0))
        v = sum((F(y) for x in xs for y in x["consumiveis"].values()), F(0))
        q, vcat = eap[i], F(env["consumivel"])
        # gap(rho) = c - (q g / rho + vcat) = 0  ->  rho = q g / (c - vcat)
        rs = q * g / (c - vcat)
        assert c - (q * g / rs + vcat) == 0
        # gap(W) = a + (sk / w) W + v - cat = 0  ->  W = (cat - a - v) w / sk
        ws = (cat - a - v) * w / sk
        assert a + sk / w * ws + v - cat == 0
        out.append({"item": i, "gap": str(c - cat), "rho": str(r), "rho_estrela": str(rs), "fator_rho": str(rs / r),
                    "frente_semanas": str(w), "frente_semanas_estrela": str(ws) if ws >= 0 else None,
                    "tarifa_efetiva": str(sk / w), "viavel": ws >= 0})
    if motivos:
        return {"status": "NOT_EVALUATED", "motivos": motivos}
    return {"status": "AVALIADO", "itens": out, "sem_deficit": sem}
