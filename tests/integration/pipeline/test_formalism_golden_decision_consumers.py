"""#221 acceptance: on both golden RFPs, every decision consumer reads the exact
numbers the formalism certificate used, and a not-evaluated project is never
approved, ranked or scored.

The certificate records the price (PRICE_PRESENT), the reconciled total cost
(FINANCIAL_COST_RECONCILIATION) and the profit-layer share (PROFITABILITY) as exact
rationals. Each consumer must expose those same rationals, never a legacy float:

- plan approval gate (``exact_financial_blockers``), Skill08 (``decide_replan``),
- scenarios best-scenario ranking (``extract_metricas`` + ``_enrich_ok_summary``),
- campaign EF vector and classification (``extrair_vetor_EF``/``classificar_EF``),
- benchmark confronto tool side (``build_ferramenta_exata``),
- cross-domain observability columns (``exact_financial_columns``).

All runs are ``slow`` (one real pipeline run per golden scenario).
"""

from __future__ import annotations

from fractions import Fraction
from types import SimpleNamespace
from typing import Any

import pytest

from concilium.application.benchmarks.report.projection import build_ferramenta_exata
from concilium.application.orchestrators.plano_approval_gate import exact_financial_blockers
from concilium.application.scenarios.runner import _enrich_ok_summary
from concilium.application.scenarios.runner_utils import extract_metricas
from concilium.application.scheduling.exact_financial_view import build_exact_financial_view
from concilium.application.services.campaign.campaign_service import classificar_EF, extrair_vetor_EF
from concilium.infrastructure.observability.cross_domain import exact_financial_columns
from tests.support.golden_pipeline import load_canonical, run, scenario

pytestmark = pytest.mark.slow

GOLDEN = ("single_plant_sequence", "sharing_theta_standby_remob")


def _decide_replan():
    import importlib

    return importlib.import_module(
        "concilium.application.skills.manifests.08-replanejamento-e-cenarios.skill"
    ).decide_replan


@pytest.fixture(scope="module", params=GOLDEN)
def golden(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    result, service = run(tmp_path_factory.mktemp(request.param), scenario(request.param))
    certificate = result["formalism_certificate"]
    assert (certificate["effective_decision"], certificate["project_go"]) == ("GO", True), certificate["reasons"]
    observed = {g["gate_id"]: g.get("observed") or {} for g in certificate["gates"]}
    return {
        "name": request.param,
        "canonical": load_canonical(result, service),
        "certificate": certificate,
        "price": Fraction(observed["PRICE_PRESENT"]["operational_price"]),
        "cost": Fraction(observed["FINANCIAL_COST_RECONCILIATION"]["total"]),
        "share": Fraction(observed["PROFITABILITY"]["profit_layer_share"]),
    }


def _not_evaluated(canonical: Any) -> Any:
    """Same project with its exact pricing evidence removed (the legacy fields stay)."""
    blind = canonical.model_copy(deep=True)
    blind.resultado.pricing_diagnostics = {}
    blind.resultado.pricing_gates = {}
    return blind


def test_exact_view_carries_the_certificate_numbers(golden: dict[str, Any]) -> None:
    view = build_exact_financial_view(golden["canonical"], golden["certificate"])
    assert view["status"] == "AVALIADO" and view["gates"]["status"] == "PASS"
    assert Fraction(view["price"]) == golden["price"]
    assert Fraction(view["cost"]["total"]) == golden["cost"]
    assert Fraction(view["profit_layer_share"]) == golden["share"]


def test_approval_and_skill08_decide_on_the_certificate_gates(golden: dict[str, Any]) -> None:
    canonical = golden["canonical"]
    assert exact_financial_blockers(canonical) == []
    decision = _decide_replan()(build_exact_financial_view(canonical))
    assert decision["replanejamento"] == "NAO_NECESSARIO"
    assert Fraction(decision["profit_layer_share"]) == golden["share"]

    blind = _not_evaluated(canonical)
    blockers = exact_financial_blockers(blind)
    assert len(blockers) == 1 and blockers[0].startswith("financeiro exato NAO_AVALIADO")
    assert _decide_replan()(build_exact_financial_view(blind))["replanejamento"] == "NAO_AVALIADO"


def test_best_scenario_is_ranked_on_the_certificate_share_and_price(golden: dict[str, Any]) -> None:
    canonical = golden["canonical"]
    evaluated = SimpleNamespace(
        config=SimpleNamespace(nome="golden", descricao=""), metricas=extract_metricas(canonical)
    )
    blind = SimpleNamespace(
        config=SimpleNamespace(nome="sem-evidencia", descricao=""),
        metricas=extract_metricas(_not_evaluated(canonical)),
    )
    view = evaluated.metricas["financeiro_exato"]
    assert Fraction(view["price"]) == golden["price"]
    assert Fraction(view["profit_layer_share"]) == golden["share"]

    summary: dict[str, Any] = {}
    _enrich_ok_summary(summary, [blind, evaluated])
    assert summary["melhor_cenario"] == "golden"
    assert summary["cenarios_elegiveis"] == ["golden"] and summary["cenarios_nao_avaliados"] == 1
    assert Fraction(summary["preco_min"]) == Fraction(summary["preco_max"]) == golden["price"]

    alone: dict[str, Any] = {}
    _enrich_ok_summary(alone, [blind])
    assert alone["melhor_cenario"] is None


def test_campaign_vector_uses_the_certificate_numbers(golden: dict[str, Any]) -> None:
    canonical_json = golden["canonical"].model_dump(mode="json")
    vector = extrair_vetor_EF(canonical_json, {})
    assert vector.financeiro_exato == "AVALIADO" and vector.gates_p21 == "PASS"
    assert Fraction(vector.exato["price"]) == golden["price"]
    assert Fraction(vector.exato["cost_total"]) == golden["cost"]
    assert Fraction(vector.exato["profit_layer_share"]) == golden["share"]
    assert classificar_EF(vector) != "NAO_AVALIADO"

    blind = extrair_vetor_EF(_not_evaluated(golden["canonical"]).model_dump(mode="json"), {})
    assert classificar_EF(blind) == "NAO_AVALIADO" and blind.exato == {} and blind.preco_venda is None


def test_benchmark_and_observability_use_the_certificate_numbers(golden: dict[str, Any]) -> None:
    canonical = golden["canonical"]
    tool = build_ferramenta_exata(canonical)
    assert tool["financeiro_exato"] == "AVALIADO"
    assert Fraction(tool["exato"]["preco_venda"]) == golden["price"]
    assert Fraction(tool["exato"]["custo_total"]) == golden["cost"]
    assert "margem_pct" not in tool

    columns = exact_financial_columns(canonical)
    assert columns["gates_p21"] == "PASS"
    assert Fraction(columns["profit_layer_share"]) == golden["share"]

    blind = _not_evaluated(canonical)
    assert build_ferramenta_exata(blind)["exato"]["preco_venda"] is None
    assert exact_financial_columns(blind)["financeiro_exato"] == "NAO_AVALIADO"
