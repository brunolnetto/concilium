"""Independent goldens for N25 (#258, #281): the exact decomposition of the break-even gap."""

from __future__ import annotations

import json
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

import pytest

from tests.reference_formalism.break_even_decomposition_reference import ORDEM, VERSION, evaluate

PATH = Path(__file__).parent / "vectors" / "economic_break_even_decomposition_v2.json"
BLOB_PINNED = "e9034ff20a9f3a68062fe3a9358a4d8b80204a6d"


def goldens() -> list[dict]:
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    assert doc["protocol"] == VERSION
    assert doc["formalism"]["baseline_blob"] == BLOB_PINNED
    return doc["vectors"]


@pytest.mark.parametrize("case", goldens(), ids=lambda c: c["case_id"])
def test_break_even_decomposition_goldens(case: dict) -> None:
    assert evaluate(deepcopy(case["case"])) == case["expected"]


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_columns_sum_to_the_gap(case: dict) -> None:
    """Telescoping identity of N25.3: the columns of each item sum to C_i - C^cat_i."""
    custo = {a["atividade"]: F(a["total"]) for a in case["case"]["custo"]["atividades"]}
    pai = {a["atividade"]: a["eap_item_id"] for a in case["case"]["atividades"]}
    for row in case["expected"]["itens"]:
        env = next(e for e in case["case"]["envelope_itens"] if e["item"] == row["item"])
        c_i = sum(v for a, v in custo.items() if pai.get(a, a) == row["item"])
        assert sum(F(row[k]) for k in ORDEM) == c_i - F(env["total"])


@pytest.mark.parametrize("case", [c for c in goldens() if c["expected"]["status"] == "AVALIADO"],
                         ids=lambda c: c["case_id"])
def test_blocks_by_closed_form(case: dict) -> None:
    """N25.5 from the raw rows, not from the columns: circumstantial = T^cat sum(m) - C^{cat,K};
    structural = S^K - T^cat sum(m) + C^V - C^{cat,V}; allocation = sum of standby/mob."""
    raw = case["case"]
    pai = {a["atividade"]: a["eap_item_id"] for a in raw["atividades"]}
    m_por_atividade = {c["atividade"]: sum(F(s["m"]) for s in c["semanas"]) for c in raw["cronograma"]}
    for row in case["expected"]["itens"]:
        env = next(e for e in raw["envelope_itens"] if e["item"] == row["item"])
        linhas = [a for a in raw["custo"]["atividades"] if pai.get(a["atividade"], a["atividade"]) == row["item"]]
        t_cat = F(env["taxa_contratual_horaria"]) * F(env["horas_semana"])
        soma_m = sum(m_por_atividade[a["atividade"]] for a in linhas)
        s_k = sum(F(a["contratual_ativo"]) for a in linhas)
        c_v = sum(F(v) for a in linhas for v in a["consumiveis"].values())
        blocos = {k: F(v) for k, v in row["blocos"].items()}
        assert blocos["circunstancial"] == t_cat * soma_m - F(env["contratual"])
        assert blocos["estrutural"] == s_k - t_cat * soma_m + c_v - F(env["consumivel"])
        assert blocos["alocacao"] == sum(F(a["standby_mobilizacao"]) for a in linhas)
        assert sum(blocos.values()) == sum(F(a["total"]) for a in linhas) - F(env["total"])
