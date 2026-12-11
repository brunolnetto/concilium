"""Parity of production N28 (#226) with the independent oracle's vector."""

from __future__ import annotations

import json
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_break_even_decomposition import COLUNAS, blocos_de
from concilium.application.scheduling.exact_bridge import bridge_from, linhas_exibicao

VECTOR = Path(__file__).parents[4] / "tests/reference_formalism/vectors/economic_bridge_v1.json"


def _pe(case: dict) -> dict:
    """The N24 view with its N25 decomposition, assembled from the vector's raw items."""
    if case["pe"]["status"] != "AVALIADO":
        return dict(case["pe"])
    if case["decomposicao"]["status"] != "AVALIADO":
        return {"status": "AVALIADO", "totais": {}, "decomposicao": dict(case["decomposicao"])}
    itens = case["itens"]
    totais = {c: sum((Fraction(i[c]) for i in itens), Fraction(0)) for c in COLUNAS}
    return {
        "status": "AVALIADO",
        "totais": {
            "custo": str(sum(Fraction(i["custo"]) for i in itens)),
            "catalogo": str(sum(Fraction(i["catalogo"]) for i in itens)),
        },
        "decomposicao": {
            "status": "AVALIADO",
            "totais": {c: str(v) for c, v in totais.items()},
            "totais_blocos": {b: str(v) for b, v in blocos_de(totais).items()},
        },
    }


@pytest.mark.parametrize("case", json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"], ids=lambda c: c["case_id"])
def test_production_matches_the_oracle_vector(case: dict) -> None:
    assert bridge_from(_pe(deepcopy(case["case"]))) == case["expected"]


def test_display_rows_follow_the_levels() -> None:
    case = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"][0]
    ponte = bridge_from(_pe(deepcopy(case["case"])))
    linhas = linhas_exibicao(ponte)
    assert [linha[0][:2] for linha in linhas] == ["N1", "N2", "N3", "N4"]
    assert linhas[0][1] == "" and linhas[3][2] == "1.470,00"


def test_n4_must_be_the_exact_cost() -> None:
    case = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"][0]
    pe = _pe(deepcopy(case["case"]))
    pe["totais"]["custo"] = "1471"
    with pytest.raises(AssertionError, match="N4"):
        bridge_from(pe)
