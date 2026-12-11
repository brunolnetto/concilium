"""Independent stdlib oracle for P23 N28 (#226): the exact N1→N4 bridge.

Written apart from production: from the per-item cost, catalog and the seven N25.3 columns it
rebuilds N1 = sum of the catalog, adds the structural, circumstantial and allocation blocks in
that order, and checks that N4 is the sum of the item costs.
"""

from __future__ import annotations

from fractions import Fraction as F

VERSION = "formalism-bridge/1"
ESTRUTURAL = ("tarifa", "consumiveis")
CIRCUNSTANCIAL = ("jornada", "calendario", "clima", "fechamento")


def _estado(r: F) -> str:
    if r <= F(5, 4):
        return "OK"
    return "AVISO" if r <= F(3, 2) else "ERRO"


def evaluate(case: dict) -> dict:
    for vista in ("pe", "decomposicao"):
        if case[vista]["status"] != "AVALIADO":
            return {"status": "NOT_EVALUATED", "motivos": case[vista]["motivos"]}
    itens = case["itens"]
    cat = sum((F(i["catalogo"]) for i in itens), F(0))
    custo = sum((F(i["custo"]) for i in itens), F(0))
    soma = {c: sum((F(i[c]) for i in itens), F(0)) for c in (*ESTRUTURAL, *CIRCUNSTANCIAL, "alocacao")}
    est = sum((soma[c] for c in ESTRUTURAL), F(0))
    circ = sum((soma[c] for c in CIRCUNSTANCIAL), F(0))
    n2 = cat + est
    n3 = n2 + circ
    n4 = n3 + soma["alocacao"]
    assert n4 == custo, "N4 must be the exact cost"
    return {
        "status": "AVALIADO",
        "niveis": {"N1": str(cat), "N2": str(n2), "N3": str(n3), "N4": str(n4)},
        "degraus": [
            {"bloco": "estrutural", "valor": str(est), "colunas": {c: str(soma[c]) for c in ESTRUTURAL}},
            {"bloco": "circunstancial", "valor": str(circ), "colunas": {c: str(soma[c]) for c in CIRCUNSTANCIAL}},
            {"bloco": "alocacao", "valor": str(soma["alocacao"]), "colunas": {"alocacao": str(soma["alocacao"])}},
        ],
        "razao": str(n4 / cat),
        "estado": _estado(n4 / cat),
    }
