"""Parity of production N30 (#262) with the independent oracle's vector, and the driver's guards."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from concilium.application.scheduling.exact_counterfactual import (
    Reexecucao,
    _ProjetoSomenteLeitura,
    counterfactual_from,
    evaluate_counterfactual,
    religar_declaracao_p21,
)

VECTOR = Path(__file__).parents[4] / "tests/reference_formalism/vectors/economic_counterfactual_v1.json"
CASES = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["case_id"])
def test_production_matches_the_oracle_vector(case: dict) -> None:
    assert counterfactual_from(deepcopy(case["case"])) == case["expected"]


def test_read_only_project_refuses_writes_and_pins_the_version() -> None:
    calls: list[str] = []
    project = SimpleNamespace(read_json=lambda path, default: calls.append(path) or default,
                              write_json=lambda *a: calls.append("WRITE"), current_version=lambda: "v9")
    view = _ProjetoSomenteLeitura(project, "v1")
    assert view.current_version() == "v1"
    assert view.read_json("x.json", 3) == 3
    with pytest.raises(PermissionError):
        view.write_json("x.json", {})
    with pytest.raises(PermissionError):
        _ = view.save_canonical
    assert calls == ["x.json"]


def test_invalid_lever_does_not_rerun() -> None:
    def rerun(_canonical):  # pragma: no cover - must not be called
        raise AssertionError("re-run for an invalid lever")

    canonical = SimpleNamespace(projeto=SimpleNamespace(
        regime_trabalho=SimpleNamespace(horas_dia=8, dias_semana=6),
        data_inicio=__import__("datetime").date(2026, 5, 4), data_termino=__import__("datetime").date(2027, 1, 31)))
    out = evaluate_counterfactual(canonical, {"tipo": "tarifa", "parametros": {}}, rerun)
    assert out["status"] == "NOT_EVALUATED" and out["motivos"][0]["code"] == "ALAVANCA_SEM_TRANSFORMACAO"


def test_identity_rerun_error_stops_before_the_scenario() -> None:
    import datetime as dt

    canonical = SimpleNamespace(projeto=SimpleNamespace(
        regime_trabalho=SimpleNamespace(horas_dia=8, dias_semana=6),
        data_inicio=dt.date(2026, 5, 4), data_termino=dt.date(2027, 1, 31)))
    seen: list[object] = []

    def rerun(c):
        seen.append(c)
        return Reexecucao(c, ["04-cronograma: boom"], "derivada")

    out = evaluate_counterfactual(canonical, {"tipo": "jornada", "parametros": {"horas_dia": 9}}, rerun)
    assert seen == [canonical]
    assert out["motivos"] == [{"code": "CENARIO_COM_ERRO", "message": out["motivos"][0]["message"],
                               "detail": "identidade: 04-cronograma: boom"}]


def test_rebinding_without_declaration_is_derived() -> None:
    inputs, how = religar_declaracao_p21({"x": 1}, None, {})
    assert (inputs, how) == ({"x": 1}, "derivada")
    inputs, how = religar_declaracao_p21({"p21_pricing_evidence": "bad"}, None, {})
    assert how == "invalida" and inputs["p21_pricing_evidence"] == "bad"
