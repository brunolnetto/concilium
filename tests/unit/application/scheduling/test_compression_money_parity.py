"""Parity: Skill09 schedule-compression money against the N37 goldens (P23, #234)."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import pytest

from concilium.application.scheduling.compression_analysis import (
    CompressionResult,
    KScaleResult,
    custo_semanal,
    dinheiro_kscale,
    tarifa_compressao,
)

VECTOR = Path(__file__).resolve().parents[4] / "tests/reference_formalism/vectors/economic_compression_money_v1.json"


def _cases(kind: str) -> list[dict]:
    return [c for c in json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"] if c["case"]["kind"] == kind]


def _kscale(case: dict) -> KScaleResult:
    spec = case["case"]
    result = KScaleResult(
        k=spec["k"], duration_new=spec["d_new"], makespan_new=0, delta_makespan=spec["delta"],
        delta_duration=1, gamma=0.0,
    )
    tarifa = tarifa_compressao(spec["tariff"])
    if tarifa is not None:
        extra, saving, roi, infinite = dinheiro_kscale(
            tarifa, spec["n"], spec["k"], spec["d_new"], spec["delta"], Fraction(spec["weekly"])
        )
        result.cost_extra, result.poupanca, result.roi, result.roi_infinito = extra, saving, roi, infinite
    return result


@pytest.mark.parametrize("case", [c for c in _cases("k_money") if "expected" in c], ids=lambda c: c["case_id"])
def test_k_money(case: dict) -> None:
    result, expected = _kscale(case), case["expected"]
    if expected["status"] == "NOT_EVALUATED":
        assert not result.avaliado and not result.viable
        return
    got = {
        "status": "AVALIADO",
        "custo_extra": str(result.cost_extra),
        "poupanca": str(result.poupanca),
        "roi": None if result.roi is None else str(result.roi),
        "roi_infinito": result.roi_infinito,
        "viable": result.viable,
    }
    assert got == expected


@pytest.mark.parametrize("case", [c for c in _cases("k_money") if "expected_error" in c], ids=lambda c: c["case_id"])
def test_k_money_rejects(case: dict) -> None:
    with pytest.raises(ValueError, match="exact decimal string"):
        tarifa_compressao(case["case"]["tariff"])


@pytest.mark.parametrize("case", _cases("best_k"), ids=lambda c: c["case_id"])
def test_best_k(case: dict) -> None:
    by_k = {}
    for option in case["case"]["options"]:
        roi = None if option["roi"] is None else Fraction(option["roi"])
        # viable is reproduced from the money: Δ=1 and a positive cost unless infinite.
        kr = KScaleResult(option["k"], 1, 0, 1 if option["viable"] else 0, 1, 0.0,
                          cost_extra=Fraction(0) if option["roi_infinito"] else Fraction(1),
                          poupanca=Fraction(0), roi=roi, roi_infinito=option["roi_infinito"])
        assert kr.viable is option["viable"]
        by_k[option["k"]] = kr
    result = CompressionResult("A", "R", 1, 2, 0, 10, 0.0, 0.0, 0.0, "PC", by_k=by_k)
    assert result.best_k == case["expected"]


@pytest.mark.parametrize("case", _cases("weekly_cost"), ids=lambda c: c["case_id"])
def test_weekly_cost(case: dict) -> None:
    produced = custo_semanal(Fraction(case["case"]["price"]), case["case"]["makespan"])
    assert (None if produced is None else str(produced)) == case["expected"]


def test_tariff_source_is_the_p16_witness_never_legacy_rates() -> None:
    import importlib.util
    import sys

    init = (
        Path(__file__).resolve().parents[4]
        / "src/concilium/application/skills/manifests/09-relatorio-e-artefatos/_skill_helpers/__init__.py"
    )
    name = "_n37_skill09_helpers"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, init, submodule_search_locations=[str(init.parent)])
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    build = sys.modules[name]._rcc_build_contratos_dict
    tariff = {"mobilize": "1", "demobilize": "2", "idle_week": "3", "active_week": "9"}
    com = type("C", (), {"tipo_id": "R", "custo_mob_unit": 1e9, "p16_global_assignment": {"tariff": tariff}})()
    sem = type("C", (), {"tipo_id": "S", "custo_mob_unit": 1e9, "p16_global_assignment": None})()
    assert build([com, sem]) == {"R": {"mobilize": "1", "demobilize": "2", "idle_week": "3"}}
