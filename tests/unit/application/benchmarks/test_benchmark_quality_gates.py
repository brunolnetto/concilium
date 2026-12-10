from __future__ import annotations

import math
from fractions import Fraction
from types import SimpleNamespace

from concilium.application.benchmarks.report.report_builder import BenchmarkReportBuilder
from concilium.application.benchmarks.spec.spec_loader import ProjectSpec


def _exact_tool(**metrics):
    """Tool side as the exact view projects it (#221): exact strings + display floats."""
    exato = {
        k: (str(Fraction(str(v))) if isinstance(v, (int, float)) and math.isfinite(v) else None)
        for k, v in metrics.items()
        if k in ("custo_direto", "custo_indireto", "custo_total", "preco_venda")
    }
    return {"financeiro_exato": "AVALIADO", "preco_venda_fonte": "financeiro_exato", "exato": exato, **metrics}


def _fake_projection(**kwargs):
    defaults = {
        "ferramenta": {},
        "preco_venda_fonte": None,
        "ponto_equilibrio_ferramenta": None,
        "ferramenta_breakdown_direto": None,
        "ferramenta_breakdown_indireto": None,
        "actionable_insights": None,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


class TestBenchmarkQualityGates:
    def test_classify_delta_uses_expected_thresholds(self):
        builder = BenchmarkReportBuilder()

        assert builder._classify_delta(2.5) == ("IDEAL", "S0")
        assert builder._classify_delta(10.0) == ("ATENCAO", "S1")
        assert builder._classify_delta(20.0) == ("PREOCUPANTE", "S2")
        assert builder._classify_delta(35.0) == ("CRITICO", "S3")

    def test_build_emits_quality_gates_and_action_report(self, monkeypatch):
        builder = BenchmarkReportBuilder()
        spec = ProjectSpec(nome="Projeto Teste", slug="proj-teste", contexto_id="ctx")
        ref = {
            "resultado": {
                "benchmark_confronto_referencia": {
                    "custo_direto": 100.0,
                    "custo_indireto": 20.0,
                    "custo_total": 120.0,
                    "preco_venda": 130.0,
                }
            }
        }

        # custo_direto is now PU×Q (comparable to reference); instancial is diagnostic only
        fake_projection = _fake_projection(
            ferramenta=_exact_tool(
                custo_direto=120.0, custo_execucao_pool=55.0, custo_indireto=22.0, custo_total=142.0, preco_venda=150.0
            )
        )

        monkeypatch.setattr(
            "concilium.application.benchmarks.report.report_builder.BenchmarkProjection.from_canonical",
            lambda canonical: fake_projection,
        )

        report = builder.build(spec=spec, version="v1", results_log=[], ref=ref, canonical=object())

        assert report["status_final"] == "BLOQUEADO_COM_INVESTIGACAO"
        assert report["quality_gates"]["worst_severity"] == "S2"
        assert report["quality_gates"]["critical_metric_over_10pct"] is True
        assert len(report["action_report"]) >= 3

        metrics = {item["metric"] for item in report["action_report"]}
        assert {"custo_direto", "custo_indireto", "preco_venda"}.issubset(metrics)

        custo_direto_item = next(item for item in report["action_report"] if item["metric"] == "custo_direto")
        assert custo_direto_item["classe"] in ("ATENCAO", "PREOCUPANTE")
        assert custo_direto_item["severidade"] in ("S1", "S2")
        assert "consolidacao" in custo_direto_item["fase"]
        assert custo_direto_item["causa_categoria"] == "CATALOGO"

        preco_item = next(item for item in report["action_report"] if item["metric"] == "preco_venda")
        assert preco_item["causa_categoria"] == "PARAMETRIZACAO_BDI"
        assert preco_item["owner"] == "engenharia-bdi"

    def test_build_prefers_inference_pack_reference_projection(self, monkeypatch):
        builder = BenchmarkReportBuilder()
        spec = ProjectSpec(nome="Projeto Teste", slug="proj-teste", contexto_id="ctx")
        ref = {
            "resultado": {
                "benchmark_confronto_referencia": {
                    "custo_direto": 100.0,
                    "custo_indireto": 20.0,
                    "custo_total": 120.0,
                    "preco_venda": 130.0,
                }
            }
        }

        fake_projection = _fake_projection(
            ferramenta=_exact_tool(
                custo_direto=100.0, custo_execucao_pool=45.0, custo_indireto=20.0, custo_total=120.0, preco_venda=130.0
            )
        )
        monkeypatch.setattr(
            "concilium.application.benchmarks.report.report_builder.BenchmarkProjection.from_canonical",
            lambda canonical: fake_projection,
        )

        def _unexpected_extract(_):
            raise AssertionError("_extract_referencia_confronto should not run when inference_pack is provided")

        monkeypatch.setattr(
            "concilium.application.benchmarks.report.report_builder.BenchmarkReportBuilder._extract_referencia_confronto",
            staticmethod(_unexpected_extract),
        )

        inference_pack = SimpleNamespace(
            reference_projection={
                "custo_direto": 100.0,
                "custo_indireto": 20.0,
                "custo_total": 120.0,
                "preco_venda": 130.0,
            }
        )

        report = builder.build(
            spec=spec,
            version="v1",
            results_log=[],
            ref=ref,
            canonical=object(),
            inference_pack=inference_pack,
        )

        assert report["confronto"]["referencia"] == inference_pack.reference_projection


def test_report_without_reference_is_not_evaluated(monkeypatch):
    builder = BenchmarkReportBuilder()
    spec = ProjectSpec(nome="Projeto Teste", slug="proj-teste", contexto_id="ctx")
    projection = _fake_projection(ferramenta=_exact_tool(custo_direto=100.0, custo_indireto=20.0, preco_venda=130.0))
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkProjection.from_canonical",
        lambda canonical: projection,
    )

    report = builder.build(spec=spec, version="v1", results_log=[], ref=None, canonical=object())

    assert report["referencia_disponivel"] is False
    assert report["quality_gates"]["decision"] == "NOT_EVALUATED"
    assert report["quality_gates"]["reason_code"] == "REFERENCE_PROJECTION_UNAVAILABLE"
    assert report["status_final"] == "NOT_EVALUATED"


def test_report_without_usable_reference_projection_is_not_evaluated(monkeypatch):
    builder = BenchmarkReportBuilder()
    spec = ProjectSpec(nome="Projeto Teste", slug="proj-teste", contexto_id="ctx")
    projection = _fake_projection(ferramenta=_exact_tool(custo_direto=100.0, custo_indireto=20.0, preco_venda=130.0))
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkProjection.from_canonical",
        lambda canonical: projection,
    )
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkReportBuilder._extract_referencia_confronto",
        staticmethod(lambda _ref: None),
    )

    report = builder.build(spec=spec, version="v1", results_log=[], ref={"source": "reference"}, canonical=object())

    assert report["quality_gates"]["decision"] == "NOT_EVALUATED"
    assert report["quality_gates"]["reason_code"] == "REFERENCE_PROJECTION_UNAVAILABLE"
    assert "not evaluated" in report["quality_gates"]["reason"].lower()


def test_report_missing_required_comparable_metric_is_not_evaluated(monkeypatch):
    builder = BenchmarkReportBuilder()
    spec = ProjectSpec(nome="Projeto Teste", slug="proj-teste", contexto_id="ctx")
    projection = _fake_projection(ferramenta=_exact_tool(custo_direto=100.0, custo_indireto=20.0, preco_venda=130.0))
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkProjection.from_canonical",
        lambda canonical: projection,
    )
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkReportBuilder._extract_referencia_confronto",
        staticmethod(lambda _ref: {"custo_direto": 100.0, "custo_indireto": 20.0}),
    )

    report = builder.build(spec=spec, version="v1", results_log=[], ref={"source": "reference"}, canonical=object())

    assert report["quality_gates"]["decision"] == "NOT_EVALUATED"
    assert report["quality_gates"]["reason_code"] == "INSUFFICIENT_COMPARABLE_METRICS"
    assert report["quality_gates"]["missing_metrics"] == ["preco_venda"]
    assert report["status_final"] == "NOT_EVALUATED"


def test_complete_comparable_metrics_preserve_approval_decision(monkeypatch):
    builder = BenchmarkReportBuilder()
    spec = ProjectSpec(nome="Projeto Teste", slug="proj-teste", contexto_id="ctx")
    reference = {
        "custo_direto": 100.0,
        "custo_indireto": 20.0,
        "preco_venda": 130.0,
    }
    projection = _fake_projection(ferramenta=_exact_tool(**reference))
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkProjection.from_canonical",
        lambda canonical: projection,
    )
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkReportBuilder._extract_referencia_confronto",
        staticmethod(lambda _ref: reference),
    )

    report = builder.build(spec=spec, version="v1", results_log=[], ref={"source": "reference"}, canonical=object())

    assert set(report["confronto"]["deltas"]) == {"custo_direto", "custo_indireto", "preco_venda"}
    assert report["quality_gates"]["decision"] == "APROVADO"
    assert report["status_final"] == "APROVADO"


def test_zero_reference_denominator_is_not_evaluated(monkeypatch):
    builder = BenchmarkReportBuilder()
    spec = ProjectSpec(nome="Projeto Teste", slug="proj-teste", contexto_id="ctx")
    reference = {
        "custo_direto": 0.0,
        "custo_indireto": 20.0,
        "preco_venda": 130.0,
    }
    projection = _fake_projection(ferramenta=_exact_tool(custo_direto=15.0, custo_indireto=20.0, preco_venda=130.0))
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkProjection.from_canonical",
        lambda canonical: projection,
    )
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkReportBuilder._extract_referencia_confronto",
        staticmethod(lambda _ref: reference),
    )

    report = builder.build(spec=spec, version="v1", results_log=[], ref={"source": "reference"}, canonical=object())

    assert report["quality_gates"]["decision"] == "NOT_EVALUATED"
    assert report["quality_gates"]["reason_code"] == "INSUFFICIENT_COMPARABLE_METRICS"
    assert report["quality_gates"]["missing_metrics"] == ["custo_direto"]


def test_non_finite_reference_metric_is_not_evaluated(monkeypatch):
    builder = BenchmarkReportBuilder()
    spec = ProjectSpec(nome="Projeto Teste", slug="proj-teste", contexto_id="ctx")
    reference = {
        "custo_direto": float("nan"),
        "custo_indireto": 20.0,
        "preco_venda": 130.0,
    }
    projection = _fake_projection(ferramenta=_exact_tool(custo_direto=100.0, custo_indireto=20.0, preco_venda=130.0))
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkProjection.from_canonical",
        lambda canonical: projection,
    )
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkReportBuilder._extract_referencia_confronto",
        staticmethod(lambda _ref: reference),
    )

    report = builder.build(spec=spec, version="v1", results_log=[], ref={"source": "reference"}, canonical=object())

    assert "custo_direto" not in report["confronto"]["deltas"]
    assert report["quality_gates"]["decision"] == "NOT_EVALUATED"
    assert report["quality_gates"]["missing_metrics"] == ["custo_direto"]


def test_empty_reference_projection_and_empty_deltas_are_not_evaluated(monkeypatch):
    builder = BenchmarkReportBuilder()
    spec = ProjectSpec(nome="Projeto Teste", slug="proj-teste", contexto_id="ctx")
    projection = _fake_projection(ferramenta=_exact_tool(custo_direto=100.0, custo_indireto=20.0, preco_venda=130.0))
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkProjection.from_canonical",
        lambda canonical: projection,
    )
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkReportBuilder._extract_referencia_confronto",
        staticmethod(lambda _ref: {}),
    )

    report = builder.build(spec=spec, version="v1", results_log=[], ref={"source": "reference"}, canonical=object())

    assert report["confronto"]["deltas"] == {}
    assert report["quality_gates"]["decision"] == "NOT_EVALUATED"
    assert report["quality_gates"]["reason_code"] == "INSUFFICIENT_COMPARABLE_METRICS"
    assert report["quality_gates"]["missing_metrics"] == ["custo_direto", "custo_indireto", "preco_venda"]


def test_missing_tool_projection_is_not_evaluated(monkeypatch):
    builder = BenchmarkReportBuilder()
    spec = ProjectSpec(nome="Projeto Teste", slug="proj-teste", contexto_id="ctx")
    reference = {
        "custo_direto": 100.0,
        "custo_indireto": 20.0,
        "preco_venda": 130.0,
    }
    projection = _fake_projection(ferramenta={})
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkProjection.from_canonical",
        lambda canonical: projection,
    )
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkReportBuilder._extract_referencia_confronto",
        staticmethod(lambda _ref: reference),
    )

    report = builder.build(spec=spec, version="v1", results_log=[], ref={"source": "reference"}, canonical=object())

    assert "ferramenta" not in report["confronto"]
    assert report["quality_gates"]["decision"] == "NOT_EVALUATED"
    assert report["quality_gates"]["reason_code"] == "TOOL_PROJECTION_UNAVAILABLE"


# ── #221 Q17: the tool side comes only from the exact financial view ─────────


def _report_with(monkeypatch, ferramenta, reference):
    builder = BenchmarkReportBuilder()
    spec = ProjectSpec(nome="Projeto Teste", slug="proj-teste", contexto_id="ctx")
    monkeypatch.setattr(
        "concilium.application.benchmarks.report.report_builder.BenchmarkProjection.from_canonical",
        lambda canonical: _fake_projection(ferramenta=ferramenta),
    )
    ref = {"resultado": {"benchmark_confronto_referencia": reference}}
    return builder.build(spec=spec, version="v1", results_log=[], ref=ref, canonical=object())


def test_not_evaluated_exact_view_makes_the_gate_not_evaluated(monkeypatch):
    ferramenta = {
        "financeiro_exato": "NAO_AVALIADO",
        "motivos": ["Sem evidência exata de preço."],
        "preco_venda_fonte": "indisponivel",
        "exato": {"custo_direto": None, "custo_indireto": None, "custo_total": None, "preco_venda": None},
        "custo_direto": None,
        "custo_indireto": None,
        "custo_total": None,
        "preco_venda": None,
    }
    reference = {"custo_direto": 100.0, "custo_indireto": 20.0, "custo_total": 120.0, "preco_venda": 130.0}

    gates = _report_with(monkeypatch, ferramenta, reference)["quality_gates"]

    assert gates["decision"] == "NOT_EVALUATED"
    assert gates["reason_code"] == "EXACT_FINANCIAL_VIEW_NOT_EVALUATED"
    assert "Sem evidência exata de preço." in gates["reason"]


def test_display_floats_alone_never_produce_a_delta(monkeypatch):
    """A tool dict with floats but no exact strings (legacy shape) is not compared."""
    ferramenta = {"financeiro_exato": "AVALIADO", "custo_direto": 100.0, "custo_indireto": 20.0, "preco_venda": 130.0}
    reference = {"custo_direto": 100.0, "custo_indireto": 20.0, "custo_total": 120.0, "preco_venda": 130.0}

    report = _report_with(monkeypatch, ferramenta, reference)

    assert report["confronto"]["deltas"] == {}
    assert report["quality_gates"]["decision"] == "NOT_EVALUATED"


def test_classification_is_exact_at_the_5_percent_boundary(monkeypatch):
    ref = 66451872.72
    exactly_5_pct_above = str(Fraction(str(ref)) * Fraction(105, 100))
    tool = _exact_tool(custo_direto=1.0, custo_indireto=20.0, preco_venda=130.0)
    tool["exato"]["custo_direto"] = exactly_5_pct_above
    reference = {"custo_direto": ref, "custo_indireto": 20.0, "custo_total": 1.0, "preco_venda": 130.0}

    report = _report_with(monkeypatch, tool, reference)

    delta = report["confronto"]["deltas"]["custo_direto"]
    assert delta["percentual_exato"] == "5"
    item = next(i for i in report["action_report"] if i["metric"] == "custo_direto")
    assert (item["classe"], item["severidade"]) == ("IDEAL", "S0")


def test_projection_reads_the_exact_view_not_the_legacy_fields():
    from concilium.application.benchmarks.report.projection import BenchmarkProjection
    from tests.support.exact_financial import canonical, evaluated_resultado

    legacy = {"margem_pct": 0.99, "status_margem": "VERDE"}
    ferramenta = BenchmarkProjection.from_canonical(canonical(evaluated_resultado(legacy=legacy))).ferramenta

    assert ferramenta["financeiro_exato"] == "AVALIADO"
    assert ferramenta["exato"] == {
        "custo_direto": "25",
        "custo_indireto": "9",
        "custo_total": "51/2",
        "preco_venda": "159/5",
    }
    assert ferramenta["preco_venda_fonte"] == "financeiro_exato"
    assert "bdi_lucro_impostos" not in ferramenta and "margem_pct" not in ferramenta


def test_projection_without_exact_evidence_has_no_numbers():
    from concilium.application.benchmarks.report.projection import BenchmarkProjection
    from tests.support.exact_financial import canonical, unknown_resultado

    ferramenta = BenchmarkProjection.from_canonical(canonical(unknown_resultado())).ferramenta

    assert ferramenta["financeiro_exato"] == "NAO_AVALIADO" and ferramenta["motivos"]
    assert all(ferramenta[m] is None for m in ("custo_direto", "custo_indireto", "custo_total", "preco_venda"))
