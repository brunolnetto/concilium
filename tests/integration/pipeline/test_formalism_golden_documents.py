"""#222 acceptance: on both golden RFPs the documents a run writes carry the exact
numbers the formalism certificate used — and no legacy cost, price or margin.

The certificate records the price (PRICE_PRESENT), the reconciled total cost
(FINANCIAL_COST_RECONCILIATION) and the profit-layer share (PROFITABILITY) as exact
rationals. Every document of the run must show those same rationals:

- ``relatorio.json`` → ``RESULTADO.exato``;
- ``relatorio.md`` and ``resumo_executivo.md`` (rendered from the run's ``relatorio.json``
  by the same renderers the deliverables side effects use; the default run does not
  write markdown) → the "Racional exato" column;
- ``resultado_planejamento.xlsx`` → the RESULTADO sheet "exato: …" notes.

The legacy analytics (break-even, bridge, cube, cash flow) render "não avaliado"
with their W4 rebuild issue. The BDI memorial is rebuilt (P23 N14, #233): it is
evaluated and reproduces the certified price. All runs are ``slow``.
"""

from __future__ import annotations

import importlib
import json
import re
from fractions import Fraction
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest

from concilium.application.scheduling.exact_break_even import build_exact_break_even
from concilium.application.scheduling.exact_financial_document import resultado_section
from tests.support.golden_pipeline import load_canonical, oracle_c_cat_envelope, run, scenario

pytestmark = pytest.mark.slow

GOLDEN = ("single_plant_sequence", "sharing_theta_standby_remob")


def _one(root: Path, name: str) -> Path:
    found = sorted(root.rglob(name))
    assert found, f"{name} not written by the golden run"
    return found[-1]


@pytest.fixture(scope="module", params=GOLDEN)
def golden(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    root = tmp_path_factory.mktemp(request.param)
    result, service = run(root, scenario(request.param))
    certificate = result["formalism_certificate"]
    assert (certificate["effective_decision"], certificate["project_go"]) == ("GO", True), certificate["reasons"]
    observed = {g["gate_id"]: g.get("observed") or {} for g in certificate["gates"]}
    return {
        "root": root,
        "canonical": load_canonical(result, service),
        "price": Fraction(observed["PRICE_PRESENT"]["operational_price"]),
        "cost": Fraction(observed["FINANCIAL_COST_RECONCILIATION"]["total"]),
        "share": Fraction(observed["PROFITABILITY"]["profit_layer_share"]),
        "scenario": request.param,
    }


def _assert_certificate_numbers(exato: dict[str, Any], golden: dict[str, Any]) -> None:
    assert Fraction(exato["preco"]) == golden["price"]
    assert Fraction(exato["custo_total"]) == golden["cost"]
    assert Fraction(exato["participacao_lucro_no_preco"]) == golden["share"]


def test_relatorio_json_resultado_is_the_certified_ledger(golden: dict[str, Any]) -> None:
    relatorio = json.loads(_one(golden["root"], "relatorio.json").read_text(encoding="utf-8"))
    resultado = relatorio["RESULTADO"]
    assert resultado["financeiro_exato"] == "AVALIADO"
    _assert_certificate_numbers(resultado["exato"], golden)
    assert resultado == resultado_section(golden["canonical"])
    for legado in ("preco_venda_total", "margem_pct", "status_margem", "resultado_bruto"):
        assert legado not in resultado
    pe = build_exact_break_even(golden["canonical"])  # #257 (P23 N24)
    assert relatorio["ponto_equilibrio"] == pe["itens"]
    assert relatorio["ponto_equilibrio_status"] == {k: v for k, v in pe.items() if k != "itens"}


def _markdown_exact(text: str, label: str) -> Fraction:
    match = re.search(rf"\| {re.escape(label)} \| [^|]+ \| `([^`]+)` \|", text)
    assert match, f"{label} not in document"
    return Fraction(match.group(1))


@pytest.mark.parametrize("document", ["relatorio.md", "resumo_executivo.md"])
def test_markdown_documents_print_the_certified_ledger(golden: dict[str, Any], document: str) -> None:
    from concilium.application.runtime.deliverables.reports.executive_summary import render_resumo_executivo
    from concilium.application.runtime.deliverables.reports.financial_report_markdown import (
        render_financial_report_markdown,
    )

    relatorio = json.loads(_one(golden["root"], "relatorio.json").read_text(encoding="utf-8"))
    render = render_financial_report_markdown if document == "relatorio.md" else render_resumo_executivo
    text = render(relatorio, golden["canonical"])
    assert _markdown_exact(text, "Preço de venda") == golden["price"]
    assert _markdown_exact(text, "Custo total") == golden["cost"]
    assert _markdown_exact(text, "Participação do lucro no preço") == golden["share"]
    for legado in ("Resultado bruto", "Margem bruta", "🟢", "🟡", "🔴"):
        assert legado not in text


def test_excel_resultado_sheet_prints_the_certified_ledger(golden: dict[str, Any]) -> None:
    from openpyxl import load_workbook

    wb = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes()))
    notes = {
        row[0].value: row[2].value
        for row in wb["RESULTADO"].iter_rows(min_col=1, max_col=3)
        if isinstance(row[2].value, str) and row[2].value.startswith("exato: ")
    }
    assert Fraction(notes["Preço de venda"].removeprefix("exato: ")) == golden["price"]
    assert Fraction(notes["Custo total"].removeprefix("exato: ")) == golden["cost"]
    assert Fraction(notes["Participação do lucro no preço"].removeprefix("exato: ")) == golden["share"]
    # EQUILIBRIO é exata (#257, N24) — ver test_break_even_documents_print_the_exact_view.


def test_canonical_resultado_is_exact_only_and_legacy_analytics_are_not_evaluated(golden: dict[str, Any]) -> None:
    """#223: the persisted canonical carries only exact P21 evidence and no legacy analytic."""
    from concilium.domain.models.canonical._canonical_model import LEGACY_FINANCIAL_ANALYTICS

    canonical = golden["canonical"]
    resultado = canonical.resultado
    assert resultado.financeiro_exato == "AVALIADO"
    assert resultado.motivo_nao_avaliado is None
    dumped = resultado.model_dump()
    for legado in ("venda", "custo", "margem_pct", "status_margem", "balanco_ponto_equilibrio"):
        assert legado not in dumped
    # N14-N18, N24-N26 and N28 (#226): every legacy analytic is rebuilt and derived on demand; none
    # is a canonical field any more and none is left NOT_EVALUATED pending a rebuild.
    assert not set(LEGACY_FINANCIAL_ANALYTICS) & set(canonical.model_dump())
    assert canonical.analises_nao_avaliadas == {}


def test_bdi_memorial_is_evaluated_and_reproduces_the_certified_price(golden: dict[str, Any]) -> None:
    """#233 (P23 N14): on the golden runs the exact BDI memorial is evaluated, every
    category reproduces its price through the TCU formula and the total is the
    certified price — in the canonical, in ``memorial_bdi.json`` and in MEMORIAL.BDI."""
    from openpyxl import load_workbook

    from concilium.application.scheduling.exact_bdi_memorial import build_exact_bdi_memorial

    memorial = build_exact_bdi_memorial(golden["canonical"])
    assert memorial["status"] == "AVALIADO", memorial.get("motivos")
    assert Fraction(memorial["total"]["preco"]) == golden["price"]
    assert Fraction(memorial["total"]["custo"]) == golden["cost"]
    for row in memorial["categorias"]:
        assert Fraction(row["preco"]) == Fraction(row["custo"]) * (1 + Fraction(row["bdi"]))

    written = json.loads(_one(golden["root"], "memorial_bdi.json").read_text(encoding="utf-8"))
    assert {k: v for k, v in written.items() if k != "meta"} == memorial

    wb = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes()))
    values = [c.value for row in wb["MEMORIAL.BDI"].iter_rows() for c in row if c.value is not None]
    assert memorial["total"]["preco"] in values
    assert not any(isinstance(v, str) and "NÃO AVALIADO" in v for v in values)


def test_abc_curve_is_evaluated_over_the_certified_direct_cost(golden: dict[str, Any]) -> None:
    """#230 (P23 N15): on the golden runs the exact ABC curve is evaluated, its items are
    the direct P20 postings and add up to the recorded direct cost, and ANALISE.CURVA_ABC
    prints them."""
    from openpyxl import load_workbook

    from concilium.application.scheduling.exact_abc_curve import build_exact_abc_curve
    from tests.reference_formalism.abc_curve_reference import curve

    canonical = golden["canonical"]
    resultado = canonical.resultado
    abc = build_exact_abc_curve(canonical)
    assert abc["status"] == "AVALIADO", abc.get("motivos")
    direct = Fraction(str(resultado.pricing_diagnostics["direct_cost"]))
    assert Fraction(abc["total_direto"]) == direct
    assert 0 < direct <= golden["cost"]
    assert Fraction(abc["itens"][-1]["acumulada"]) == 1
    assert {i["categoria"] for i in abc["itens"]} <= {"MO", "EQ", "MAT", "COMB"}

    postings = json.loads(json.dumps(resultado.p20_financial_reconciliation["postings"], default=str))
    assert abc == curve({"status": "AVALIADO"}, postings, resultado.pricing_diagnostics["direct_cost"])

    wb = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes()))
    values = [c.value for row in wb["ANALISE.CURVA_ABC"].iter_rows() for c in row if c.value is not None]
    assert {i["valor"] for i in abc["itens"]} <= set(values)
    assert not any(isinstance(v, str) and "NÃO AVALIADO" in v for v in values)


def test_s_curve_is_evaluated_and_reaches_the_certified_cost(golden: dict[str, Any]) -> None:
    """#231 (P23 N16): on the golden runs the exact cost S-curve is evaluated, ends at
    the certified total cost, matches the independent oracle, and ANALISE.S_CURVE,
    the cube face and scurve_custo.png are produced from it."""
    from openpyxl import load_workbook

    from concilium.application.scheduling.exact_s_curve import build_exact_s_curve, group_s_curve
    from tests.reference_formalism.s_curve_reference import curve, face

    canonical = golden["canonical"]
    resultado = canonical.resultado
    s_curve = build_exact_s_curve(canonical)
    assert s_curve["status"] == "AVALIADO", s_curve.get("motivos")
    assert Fraction(s_curve["total"]) == golden["cost"]
    assert Fraction(s_curve["semanas"][-1]["pct_acumulado"]) == 1

    p20 = json.loads(json.dumps(resultado.p20_financial_reconciliation, default=str))
    oracle = curve({
        "financeiro": {"status": "AVALIADO"},
        "weekly_balances": p20["weekly_balances"],
        "weekly_category_balances": p20["weekly_category_balances"],
        "direct_cost": resultado.pricing_diagnostics["direct_cost"],
        "total_cost": resultado.pricing_diagnostics["total_cost"],
    })
    assert s_curve == oracle
    for granularidade in ("semana", "mes", "trimestre"):
        assert group_s_curve(s_curve, granularidade, 300) == face(oracle, granularidade, 300)

    wb = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes()))
    values = [c.value for row in wb["ANALISE.S_CURVE"].iter_rows() for c in row if c.value is not None]
    assert s_curve["semanas"][-1]["acumulado"] in values
    assert not any(isinstance(v, str) and "NÃO AVALIADO" in v for v in values)


def test_cash_flow_is_evaluated_with_equal_installments_of_the_certified_price(golden: dict[str, Any]) -> None:
    """#231 (P23 N17): on the golden runs the exact cash flow is evaluated, revenue is the
    certified price in equal lagged installments, expense is the certified cost, it matches
    the independent oracle and ANALISE.FC_CAIXA prints it."""
    from openpyxl import load_workbook

    from concilium.application.scheduling.exact_cash_flow import build_exact_cash_flow
    from concilium.application.scheduling.exact_s_curve import build_exact_s_curve
    from tests.reference_formalism.cash_flow_reference import flow

    canonical = golden["canonical"]
    fluxo = build_exact_cash_flow(canonical)
    assert fluxo["status"] == "AVALIADO", fluxo.get("motivos")
    assert sum(Fraction(m["receita"]) for m in fluxo["meses"]) == golden["price"]
    assert sum(Fraction(m["despesa"]) for m in fluxo["meses"]) == golden["cost"]
    assert Fraction(fluxo["saldo_final"]) == golden["price"] - golden["cost"]
    assert fluxo == flow(build_exact_s_curve(canonical), canonical.resultado.pricing_diagnostics["operational_price"])

    wb = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes()))
    values = [c.value for row in wb["ANALISE.FC_CAIXA"].iter_rows() for c in row if c.value is not None]
    assert fluxo["parcela"] in values and fluxo["saldo_final"] in values
    assert not any(isinstance(v, str) and "NÃO AVALIADO" in v for v in values)


def test_cube_is_evaluated_and_decomposes_the_certified_price(golden: dict[str, Any]) -> None:
    """#232 (P23 N18): on the golden runs the exact cube is evaluated, its cells add up to
    the certified cost and price, it matches the independent oracle (cells and every face)
    and CUBO.COMP prints it."""
    from openpyxl import load_workbook

    from concilium.application.scheduling.exact_cube import CHART_FACES, FACES, build_exact_cube, cube_face
    from tests.reference_formalism.cube_reference import cells, face

    canonical = golden["canonical"]
    resultado = canonical.resultado
    cube = build_exact_cube(canonical)
    assert cube["status"] == "AVALIADO", cube.get("motivos")
    assert Fraction(cube["total_preco"]) == golden["price"]
    assert Fraction(cube["total_custo"]) == golden["cost"]

    p20 = json.loads(json.dumps(resultado.p20_financial_reconciliation, default=str))
    layers = json.loads(json.dumps(resultado.markup_layers, default=str))
    oracle = cells({
        "financeiro": {"status": "AVALIADO"},
        "event_attribution": p20["event_attribution"],
        "postings": p20["postings"],
        "by_category": layers["by_category"],
        "price": resultado.pricing_diagnostics["operational_price"],
        "total_cost": resultado.pricing_diagnostics["total_cost"],
    })
    assert cube == oracle
    for name in (*FACES, *CHART_FACES):
        assert cube_face(cube, name, "mes", 10_000) == face(oracle, name, "mes", 10_000), name

    wb = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes()))
    values = [c.value for row in wb["CUBO.COMP"].iter_rows() for c in row if c.value is not None]
    assert {linha["valor"] for linha in cube_face(cube, "categoria_componente")} <= set(values)
    assert not any(isinstance(v, str) and "NÃO AVALIADO" in v for v in values)


def test_pool_decomposition_is_exact_and_reconciles_with_the_ledger(golden: dict[str, Any]) -> None:
    """#232 (P23 N19): on the golden runs the exact pool decomposition is evaluated,
    matches the independent oracle (instances and faces), its active + idle cost is the
    contractual K of the P20 totals, and the pool PNGs are drawn from it — the savings
    face and PNG stay without a number (N19.5)."""
    from concilium.application.scheduling.exact_pool import build_exact_pool, pool_face
    from concilium.application.services.analytics.cubo_pool_projection import resolve_cubo_pool_projection
    from tests.reference_formalism.pool_reference import decompose
    from tests.reference_formalism.pool_reference import face as oracle_face

    canonical = golden["canonical"]
    resultado = canonical.resultado
    pool = build_exact_pool(canonical)
    assert pool["status"] == "AVALIADO", pool.get("motivos")

    p20 = json.loads(json.dumps(resultado.p20_financial_reconciliation, default=str))
    layers = json.loads(json.dumps(resultado.markup_layers, default=str))
    oracle = decompose({
        "financeiro": {"status": "AVALIADO"},
        "event_attribution": p20["event_attribution"],
        "postings": p20["postings"],
        "by_category": layers["by_category"],
        "price": resultado.pricing_diagnostics["operational_price"],
        "total_cost": resultado.pricing_diagnostics["total_cost"],
    })
    assert pool == oracle
    for name in ("custo_estado_componente", "instancia_ciclo_vida"):
        assert pool_face(pool, name, 10_000) == oracle_face(oracle, name, 10_000), name
    contractual = Fraction(pool["por_estado"]["ativo"]) + Fraction(pool["por_estado"]["ocioso"])
    assert contractual == Fraction(p20["totals"]["contractual_k"])
    instance_cost = sum(
        Fraction(e["amount"]) for e in p20["event_attribution"] if e["owner_scope"] == "INSTANCE"
    )
    assert Fraction(pool["total_pool"]) == instance_cost

    economia = resolve_cubo_pool_projection(canonical, face="economia_pool")
    assert economia["status"] == "NOT_EVALUATED" and economia["rows"] == []
    for png in ("pool_custo_estado.png", "pool_ciclo_vida.png"):
        assert _one(golden["root"], png).read_bytes().startswith(b"\x89PNG")
    assert not sorted(golden["root"].rglob("pool_economia.png"))


def test_activity_cost_view_is_exact_and_closes_with_the_ledger(golden: dict[str, Any]) -> None:
    """#256 (P23 N20): on the golden runs the exact per-activity cost view is evaluated,
    matches the independent oracle, and activities plus the non-activity cost are the
    certified total cost."""
    from concilium.application.scheduling.exact_activity_cost import build_exact_activity_costs
    from tests.reference_formalism.activity_cost_view_reference import evaluate

    canonical = golden["canonical"]
    view = build_exact_activity_costs(canonical)
    assert view["status"] == "AVALIADO", view.get("motivos")
    p20 = json.loads(json.dumps(canonical.resultado.p20_financial_reconciliation, default=str))
    p17 = json.loads(json.dumps(canonical.p17_cost_reconciliation, default=str))
    oracle = evaluate({
        "financeiro": {"status": "AVALIADO"},
        "event_attribution": p20["event_attribution"],
        "p17": p17,
        "p20_total": p20["totals"]["total"],
    })
    assert view == oracle
    assert Fraction(view["total"]) == golden["cost"]
    scheduled = {sa.activity_id for sa in canonical.cronograma.scheduled_activities}
    assert {r["atividade"] for r in view["atividades"]} == scheduled


def test_cost_criticality_is_exact(golden: dict[str, Any]) -> None:
    """#228 (P23 N21): on the golden runs the persisted Skill07 cost criticality is evaluated
    on the exact per-activity cost, matches the independent oracle and reads no legacy
    team cost (the classes do not move when the legacy team costs are scrambled)."""
    from concilium.application.scheduling.exact_activity_cost import build_exact_activity_costs
    from tests.reference_formalism.cost_criticality_reference import evaluate

    skill07 = importlib.import_module("concilium.application.skills.manifests.07-diagnostico-criticidade.skill")
    canonical = golden["canonical"]
    report = canonical.cost_criticality_report
    assert report is not None and report.status == "AVALIADO", report and report.motivos

    timings, _end, _start, proj_dur, _crit = skill07._analyze_schedule_timings(
        canonical.cronograma.scheduled_activities
    )
    oracle = evaluate({
        "custo": json.loads(json.dumps(build_exact_activity_costs(canonical), default=str)),
        "timings": {aid: t["duration"] for aid, t in timings.items()},
        "D": proj_dur,
        "constrangidas": [a.atividade_id for a in canonical.alocacoes if a.criticidade_recurso == "CONSTRANGIDO"],
    })
    got = [(p.atividade_id, p.classe, p.rank_lexicografico, p.escore_exato, p.custo.valor_exato)
           for p in report.atividades]
    assert got == [(r["atividade"], r["classe"], r["rank_lexicografico"], r["escore"], r["custo"]["valor"])
                   for r in oracle["atividades"]]

    scrambled = canonical.model_copy(update={
        "equipes_diretas": [e.model_copy(update={"custo_total": 1e12 * (i + 1), "custo_mao_obra_mensal": 1e9})
                            for i, e in enumerate(canonical.equipes_diretas)],
    })
    again = skill07._build_cost_criticality_report(scrambled, timings, proj_dur)
    assert [(p.atividade_id, p.classe) for p in again.atividades] == [(p.atividade_id, p.classe)
                                                                      for p in report.atividades]


def test_catalog_envelope_per_item_is_persisted_and_exact(golden: dict[str, Any]) -> None:
    """#255 (P23 N22): the result persists C^cat_i per EAP item; the reader closes it with the
    catalog benchmark, and every item equals the independent N2 oracle on the scenario's
    raw catalog records."""
    from concilium.application.scheduling.exact_catalog_envelope import read_catalog_envelope

    canonical = golden["canonical"]
    envelope = read_catalog_envelope(canonical)
    assert envelope["status"] == "AVALIADO", envelope.get("motivos")
    oracle = oracle_c_cat_envelope(scenario(golden["scenario"]))
    assert envelope["total"] == oracle["total"]
    assert {i["item"]: (i["contratual"], i["consumivel"], i["total"]) for i in envelope["itens"]} == {
        item: (v["K"], v["V"], v["total"]) for item, v in oracle["activities"].items()
    }
    assert [i["item"] for i in envelope["itens"]] == [e.item_id for e in canonical.eap]


def test_break_even_per_item_is_exact(golden: dict[str, Any]) -> None:
    """#257 (P23 N24): on the golden runs the per-item break-even is evaluated; each item's
    catalog side is the independent N2 oracle, its cost side the exact activity cost, the gap
    their difference, and the items' cost plus the cost outside activities is the certified
    cost. The MCP tool serves the same view."""
    from concilium.application.scheduling.exact_activity_cost import build_exact_activity_costs
    from tests.reference_formalism.break_even_reference import evaluate

    canonical = golden["canonical"]
    pe = build_exact_break_even(canonical)
    assert pe["status"] == "AVALIADO", pe.get("motivos")

    oracle_cat = oracle_c_cat_envelope(scenario(golden["scenario"]))["activities"]
    custo = build_exact_activity_costs(canonical)
    assert {r["item"]: r["catalogo"] for r in pe["itens"]} == {i: v["total"] for i, v in oracle_cat.items()}
    for row in pe["itens"]:
        assert Fraction(row["gap"]) == Fraction(row["custo"]) - Fraction(row["catalogo"])
    assert Fraction(pe["totais"]["custo"]) + Fraction(custo["fora_de_atividades"]) == golden["cost"]

    envelope = {"status": "AVALIADO", "itens": [{"item": i, "total": v["total"]} for i, v in oracle_cat.items()]}
    expected = evaluate({
        "custo": json.loads(json.dumps(custo)),
        "envelope": envelope,
        "eap": [{"item": e.item_id, "Q": str(e.quantitativo)} for e in canonical.eap],
        "atividades": [{"atividade": a.atividade_id, "eap_item_id": a.eap_item_id} for a in canonical.atividades],
    })
    # A decomposição (N25, #258) e o backtracking (N26, #259) são anexados pelo construtor.
    sem_anexos = {k: v for k, v in pe.items() if k not in ("backtracking", "ponte")}
    assert {**sem_anexos, "decomposicao": expected["decomposicao"]} == expected


def test_break_even_documents_print_the_exact_view(golden: dict[str, Any]) -> None:
    """#257 parte B: relatorio.json (PU em duas camadas exatas), aba EQUILIBRIO, relatório
    markdown e PDF mostram a visão exata do PE por item, nenhum valor legado."""
    from openpyxl import load_workbook

    from concilium.application.runtime.deliverables.reports.financial_report_markdown import (
        render_financial_report_markdown,
    )
    from concilium.application.runtime.deliverables.reports.financial_report_pdf import (
        render_financial_report_pdf,
    )
    from concilium.application.scheduling.exact_financial_view import format_money

    pe = build_exact_break_even(golden["canonical"])
    relatorio = json.loads(_one(golden["root"], "relatorio.json").read_text(encoding="utf-8"))
    assert relatorio["PRECO_UNITARIO_TRES_CAMADAS"] == [
        {k: r[k] for k in ("item", "quantidade", "pu_catalogo", "pu_operacional")} for r in pe["itens"]
    ]
    assert relatorio["PRECO_UNITARIO_TRES_CAMADAS_status"]["status"] == "AVALIADO"
    assert relatorio["analise_composicional"] == pe["decomposicao"]["itens"]  # N25 (#258)
    assert relatorio["analise_composicional_status"]["status"] == "AVALIADO"

    wb = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes()))
    rows = [[c.value for c in row] for row in wb["EQUILIBRIO"].iter_rows()]
    header = next(r for r in rows if r and r[0] == "Item")
    col_gap, col_r = header.index("Gap exato"), header.index("R exato")
    exatos = {r[0]: (r[col_gap], r[col_r]) for r in rows[rows.index(header) + 1 :] if r[0] and r[col_gap]}
    expected = {r["item"]: (r["gap"], r["razao"]) for r in pe["itens"]}
    expected["TOTAL"] = (pe["totais"]["gap"], pe["totais"]["razao"])
    assert exatos == expected

    text = render_financial_report_markdown(relatorio, golden["canonical"])
    secao = text.split("## Análise de Viabilidade (Ponto de Equilíbrio)")[1].split("\n---\n")[0]
    for r in pe["itens"]:
        valores = " | ".join(format_money(r[k]) for k in ("custo", "catalogo", "gap"))
        assert f"| {r['item']} | {valores} |" in secao
    assert "Não avaliado" not in secao.split("Decomposição")[0]
    for legado in ("custo_venda_cpu", "autônomo", "Operacional autônomo"):
        assert legado not in secao

    pdf = render_financial_report_pdf(relatorio, "golden")
    assert pdf is not None and pdf.startswith(b"%PDF")


def test_break_even_gap_decomposition_is_exact(golden: dict[str, Any]) -> None:
    """#258 (P23 N25): the gap of every item splits exactly into allocation, tariff, journey,
    calendar, weather, closure and consumables. The schedule's per-front rate witness is the
    scenario's catalog rho, and the independent oracle over the run's witnesses reproduces
    the decomposition."""
    from concilium.application.scheduling.exact_activity_cost import build_exact_activity_costs
    from tests.reference_formalism.break_even_decomposition_reference import ORDEM, evaluate
    from tests.support.golden_pipeline import catalog

    canonical = golden["canonical"]
    pe = build_exact_break_even(canonical)
    decomposicao = pe["decomposicao"]
    assert decomposicao["status"] == "AVALIADO", decomposicao.get("motivos")

    spec = scenario(golden["scenario"])
    records = catalog(spec)
    rho = {
        item["item_id"]: Fraction(str(next(
            p["producao_horaria"] for p in records["producoes"]
            if p["id"] == next(c for c in records["cpus"] if c["codigo"] == item["cpu_id"])["producao_id_ref"]
        )))
        for item in spec["eap"]
    }
    for sa in canonical.cronograma.scheduled_activities:
        assert Fraction(sa.produtividade_por_frente_exata) == rho[sa.activity_id]

    gaps = {r["item"]: Fraction(r["gap"]) for r in pe["itens"]}
    for row in decomposicao["itens"]:
        assert sum(Fraction(row[k]) for k in ORDEM) == gaps[row["item"]]

    regime = canonical.projeto.regime_trabalho
    prat = canonical.praticabilidade
    expected = evaluate({
        "custo": json.loads(json.dumps(build_exact_activity_costs(canonical))),
        "envelope_itens": canonical.resultado.catalog_envelope["itens"],
        "regime": {"dias_semana": regime.dias_semana, "horas_dia": regime.horas_dia,
                   "horas_improdutivas_dia": str(regime.horas_improdutivas_dia)},
        "cronograma": [
            {"atividade": sa.activity_id, "taxa": sa.produtividade_por_frente_exata, "semanas": [
                {"semana": wk, "m": c.num_equipes, "calendario": str(c.fator_calendario), "clima": str(c.fator_clima),
                 "jornada": str(c.fator_jornada)}
                for wk, c in sa.distribuicao_semanal.items()
            ]}
            for sa in canonical.cronograma.scheduled_activities
        ],
        "fontes": {
            "calendario": {k: str(v) for k, v in canonical.fator_calendario_semanal.items()},
            "clima_semanal": {k: str(v) for k, v in (prat.percentual_produtivo_semanal if prat else {}).items()},
            "clima_mensal": {k: str(v) for k, v in (prat.percentual_produtivo_mensal if prat else {}).items()},
        },
        "eap": [{"item": e.item_id, "Q": str(e.quantitativo)} for e in canonical.eap],
        "atividades": [{"atividade": a.atividade_id, "eap_item_id": a.eap_item_id} for a in canonical.atividades],
    })
    assert decomposicao == expected

    # Documentos: a tabela da decomposição sai no relatório markdown e na aba EQUILIBRIO.
    from openpyxl import load_workbook

    from concilium.application.runtime.deliverables.reports.financial_report_markdown import (
        render_financial_report_markdown,
    )
    from concilium.application.scheduling.exact_break_even_decomposition import (
        NOTA_BLOCOS,
        ROTULOS,
        ROTULOS_BLOCOS,
    )
    from concilium.application.scheduling.exact_financial_view import format_money

    # N25.5 (#281): os blocos somam o gap; o circunstancial é T^cat Σm − C^{cat,K} da obra.
    for row in decomposicao["itens"]:
        assert sum(Fraction(v) for v in row["blocos"].values()) == gaps[row["item"]]
    assert set(decomposicao["totais_blocos"]) == set(ROTULOS_BLOCOS)

    relatorio = json.loads(_one(golden["root"], "relatorio.json").read_text(encoding="utf-8"))
    text = render_financial_report_markdown(relatorio, canonical)
    tabela = text.split("### Decomposição do gap por causa (R$)")[1].split("\n---\n")[0]
    for row in decomposicao["itens"]:
        assert f"| {row['item']} | " + " | ".join(format_money(row[c]) for c in ORDEM) + " |" in tabela
        blocos = " | ".join(format_money(row["blocos"][b]) for b in ROTULOS_BLOCOS)
        assert f"| {row['item']} | {blocos} |" in tabela
    dominante = decomposicao["dominante"]
    assert f"Causa dominante: {ROTULOS[dominante] if dominante else 'nenhuma (gap não positivo)'}." in tabela
    assert NOTA_BLOCOS in tabela

    wb = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes()))
    linhas = [[c.value for c in r] for r in wb["EQUILIBRIO"].iter_rows()]
    inicio = next(i for i, r in enumerate(linhas) if r[0] == "DECOMPOSIÇÃO DO GAP (P23 N25) — R$")
    assert linhas[inicio + 1][: len(ORDEM) + 1] == ["Item", *(ROTULOS[c] for c in ORDEM)]
    total = next(r for r in linhas[inicio:] if r[0] == "TOTAL")
    # colunas de exibição (o xlsx guarda o float com menos dígitos): aproximação dos racionais
    assert total[1 : len(ORDEM) + 1] == pytest.approx([float(Fraction(decomposicao["totais"][c])) for c in ORDEM])
    inicio_blocos = next(i for i, r in enumerate(linhas) if i > inicio and r[0] == "Item" and r[1] == "Estrutural")
    assert linhas[inicio_blocos][:4] == ["Item", *ROTULOS_BLOCOS.values()]
    total_blocos = next(r for r in linhas[inicio_blocos:] if r[0] == "TOTAL")
    assert total_blocos[1:4] == pytest.approx(
        [float(Fraction(decomposicao["totais_blocos"][b])) for b in ROTULOS_BLOCOS]
    )


def test_break_even_backtracking_is_exact(golden: dict[str, Any]) -> None:
    """#259/#281 (P23 N26): every deficit item gets W* (front-weeks, a plan lever) that closes its
    exact gap, reproduced by the independent oracle over the run's data, with an exact roundtrip.
    No catalog inverse (rho*) is published anywhere (N26.2, N27)."""
    from concilium.application.scheduling.exact_activity_cost import build_exact_activity_costs
    from tests.reference_formalism.break_even_backtracking_reference import evaluate

    canonical = golden["canonical"]
    pe = build_exact_break_even(canonical)
    backtracking = pe["backtracking"]
    assert backtracking["status"] == "AVALIADO", backtracking.get("motivos")
    deficit = {r["item"] for r in pe["itens"] if Fraction(r["gap"]) > 0}
    assert {r["item"] for r in backtracking["itens"]} == deficit and deficit
    expected = evaluate({
        "custo": json.loads(json.dumps(build_exact_activity_costs(canonical))),
        "envelope_itens": canonical.resultado.catalog_envelope["itens"],
        "cronograma": [
            {"atividade": sa.activity_id,
             "semanas": [{"semana": wk, "m": c.num_equipes} for wk, c in sa.distribuicao_semanal.items()]}
            for sa in canonical.cronograma.scheduled_activities
        ],
        "eap": [{"item": e.item_id} for e in canonical.eap],
        "atividades": [{"atividade": a.atividade_id, "eap_item_id": a.eap_item_id} for a in canonical.atividades],
    })
    assert backtracking == expected
    for row in backtracking["itens"]:
        assert not {"rho", "rho_estrela", "fator_rho"} & set(row)

    from openpyxl import load_workbook

    from concilium.application.runtime.deliverables.reports.financial_report_markdown import (
        render_financial_report_markdown,
    )
    from concilium.application.scheduling.exact_break_even_backtracking import linhas_exibicao

    relatorio = json.loads(_one(golden["root"], "relatorio.json").read_text(encoding="utf-8"))
    assert relatorio["ponto_equilibrio_status"]["backtracking"] == backtracking
    text = render_financial_report_markdown(relatorio, canonical)
    secao = text.split("### Backtracking — o que fecharia o gap de cada item deficitário")[1].split("\n---\n")[0]
    for linha in linhas_exibicao(backtracking):
        assert "| " + " | ".join(linha) + " |" in secao
    assert "ρ*" not in text and "P23 N27" in secao
    wb = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes()))
    linhas = [[c.value for c in r] for r in wb["EQUILIBRIO"].iter_rows()]
    inicio = next(i for i, r in enumerate(linhas) if r[0] == "BACKTRACKING (P23 N26) — ITENS DEFICITÁRIOS")
    exatos = {r[0]: r[5] for r in linhas[inicio + 2 : inicio + 2 + len(backtracking["itens"])]}
    assert exatos == {r["item"]: r["frente_semanas_estrela"] or "inviável" for r in backtracking["itens"]}


def test_bridge_n1_n4_is_exact(golden: dict[str, Any]) -> None:
    """#226 (P23 N28): the bridge goes from the catalog cost (N1) through the structural and
    circumstantial blocks to the exact cost (N4), reproduced by the independent oracle over
    the run's items; markdown, REFERÊNCIA and the executive artifact carry it."""
    from openpyxl import load_workbook

    from concilium.application.runtime.deliverables.reports.financial_report_markdown import (
        render_financial_report_markdown,
    )
    from concilium.application.scheduling.exact_bridge import ROTULOS_NIVEIS, linhas_exibicao
    from tests.reference_formalism.bridge_reference import evaluate

    canonical = golden["canonical"]
    pe = build_exact_break_even(canonical)
    ponte = pe["ponte"]
    assert ponte["status"] == "AVALIADO", ponte.get("motivos")
    colunas = {r["item"]: r for r in pe["decomposicao"]["itens"]}
    expected = evaluate({
        "pe": {"status": pe["status"]},
        "decomposicao": {"status": pe["decomposicao"]["status"]},
        "itens": [{**colunas[r["item"]], "custo": r["custo"], "catalogo": r["catalogo"]} for r in pe["itens"]],
    })
    assert ponte == expected
    assert Fraction(ponte["niveis"]["N1"]) == Fraction(pe["totais"]["catalogo"])
    assert Fraction(ponte["niveis"]["N4"]) == Fraction(pe["totais"]["custo"])

    relatorio = json.loads(_one(golden["root"], "relatorio.json").read_text(encoding="utf-8"))
    assert relatorio["ponto_equilibrio_status"]["ponte"] == ponte
    text = render_financial_report_markdown(relatorio, canonical)
    secao = text.split("### Ponte N1→N4 — do catálogo ao custo exato (R$)")[1].split("\n---\n")[0]
    for rotulo, passo, valor in linhas_exibicao(ponte):
        assert f"| {rotulo} | {passo} | {valor} |" in secao

    wb = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes()))
    linhas = [[c.value for c in r] for r in wb["REFERÊNCIA"].iter_rows()]
    exatos = {r[0]: r[2] for r in linhas if r[0] in ROTULOS_NIVEIS.values()}
    assert exatos == {ROTULOS_NIVEIS[k]: v for k, v in ponte["niveis"].items()}

    artefatos = [
        json.loads(p.with_name(p.name.replace(".meta.json", ".json")).read_text(encoding="utf-8"))
        for p in golden["root"].rglob("*.meta.json")
        if json.loads(p.read_text(encoding="utf-8")).get("schema_name") == "BridgeWaterfall"
    ]
    assert artefatos, "BridgeWaterfall not persisted by the golden run"
    assert artefatos[-1]["niveis"] == ponte["niveis"] and artefatos[-1]["status"] == "AVALIADO"


def test_report_carries_no_legacy_instance_or_team_money(golden: dict[str, Any]) -> None:
    """#234 (W5): relatorio.json não serve dinheiro legado de instâncias, contratos e equipes."""
    from concilium.application.runtime.deliverables.reports.financial_report_pdf import _mob_row_values
    from concilium.domain.models.canonical._pool_recursos import (
        CAMPOS_DINHEIRO_LEGADO_INSTANCIA,
        CAMPOS_DINHEIRO_LEGADO_RESUMO,
    )

    relatorio = json.loads(_one(golden["root"], "relatorio.json").read_text(encoding="utf-8"))
    instancias = relatorio["instancias_recurso"]
    assert instancias and all(not (CAMPOS_DINHEIRO_LEGADO_INSTANCIA & set(i)) for i in instancias)
    assert all("semana_mobilizacao" in i and "semanas_off" in i for i in instancias)  # o físico fica
    resumos = relatorio["resumo_utilizacao_contratos"]
    assert resumos and all(not (CAMPOS_DINHEIRO_LEGADO_RESUMO & set(r)) for r in resumos)
    assert all("custo_total" not in r and "custo_fixo_total" not in r for r in relatorio["EQUIPE"])
    assert all(len(_mob_row_values(i)) == 6 for i in instancias)  # PDF: sem "Custo Mob+Desmob"


def test_workbook_team_sheets_carry_no_legacy_team_money(golden: dict[str, Any]) -> None:
    """#234 (P23 N38): as abas de equipe da planilha real são físicas; sem dinheiro legado."""
    from openpyxl import load_workbook

    from tests.reference_formalism.legacy_money_sheets_reference import COLUMNS

    wb = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes()))
    assert "TOTAL_DIRETO" not in wb.defined_names
    # P23 N49 (#234): the team no longer carries money at all (see test_teams_carry_no_float_money);
    # the sheets keep only the physical columns.
    for title, first in (("EQUIPE.DIRETO", "Item ID"), ("DIRETOS.DET", "Tipo"), ("MEMORIAL.MAO_OBRA", "Funcao ID"),
                         ("MEMORIAL.EQUIPAMENTOS", "Equip ID")):
        rows = [[c.value for c in row] for row in wb[title].iter_rows()]
        header = next(r for r in rows if r and r[0] == first)
        assert [v for v in header if v not in (None, "")] == COLUMNS[title]


def test_canonical_carries_no_instance_money_nor_partition(golden: dict[str, Any]) -> None:
    """#234 (P23 N39): instances keep the physical lifecycle only; contracts carry no partition."""
    from tests.reference_formalism.instance_money_reference import INSTANCE_MONEY

    canonical = golden["canonical"]
    instancias = [i.model_dump() for i in canonical.instancias_recurso]
    assert instancias and all(not set(INSTANCE_MONEY) & set(i) for i in instancias)
    assert any(i["semana_mobilizacao"] for i in instancias)  # the lifecycle is still there
    contratos = [c.model_dump() for c in canonical.contratos_recurso]
    assert contratos and all("particao_por_item" not in c for c in contratos)


def test_golden_types_declare_a_tariff_so_no_n40_warning(golden: dict[str, Any]) -> None:
    """#234 (P23 N40.3): every golden type has a P16 tariff, so the no-tariff rule never fires."""
    texts = [p.read_text(encoding="utf-8", errors="replace") for p in golden["root"].rglob("*") if p.is_file()]
    assert any("VAL-POOL-CONTRATO-OK" in t for t in texts)  # pool validations persisted: check not vacuous
    assert not any("VAL-POOL-SEM-TARIFA-P16" in t or "VAL-POOL-MOB-ZERO" in t for t in texts)


def test_no_sharing_opportunity_report(golden: dict[str, Any]) -> None:
    """#234 (P23 N41): neither the canonical nor any persisted document carries the ADR-078/133 report."""
    from tests.reference_formalism.sharing_report_reference import REMOVED_CODES, REPORT_KEY

    assert REPORT_KEY not in golden["canonical"].model_dump()
    texts = [p.read_text(encoding="utf-8", errors="replace") for p in golden["root"].rglob("*") if p.is_file()]
    assert any("VAL-POOL-CONTRATO-OK" in t for t in texts)  # validations persisted: check not vacuous
    assert not any(REPORT_KEY in t or any(code in t for code in REMOVED_CODES) for t in texts)


def test_no_float_indirect_stage(golden: dict[str, Any]) -> None:
    """#234 (P23 N43): no float indirects in the canonical, relatorio.json, workbook or validations."""
    from io import BytesIO

    from openpyxl import load_workbook

    from tests.reference_formalism.indirect_stage_reference import (
        DROPPED_CANONICAL_KEYS,
        KEPT_SHEET,
        REMOVED_CODES,
        REMOVED_REPORT_KEY,
        REMOVED_SHEETS,
    )

    assert not DROPPED_CANONICAL_KEYS & set(golden["canonical"].model_dump())
    relatorio = json.loads(_one(golden["root"], "relatorio.json").read_text(encoding="utf-8"))
    assert "RESULTADO" in relatorio and REMOVED_REPORT_KEY not in relatorio
    sheets = load_workbook(BytesIO(_one(golden["root"], "resultado_planejamento.xlsx").read_bytes())).sheetnames
    assert KEPT_SHEET in sheets and not set(REMOVED_SHEETS) & set(sheets)
    texts = [p.read_text(encoding="utf-8", errors="replace") for p in golden["root"].rglob("*") if p.is_file()]
    assert any("VAL-POOL-CONTRATO-OK" in t for t in texts)  # validations persisted: check not vacuous
    assert not any(code in t for t in texts for code in REMOVED_CODES)


def test_no_float_bdi_resolution(golden: dict[str, Any]) -> None:
    """#234 (P23 N44): no tabela_bdi_efetiva in the canonical, no float BDI validation persisted."""
    from tests.reference_formalism.legacy_bdi_reference import DROPPED_CANONICAL_KEY, REMOVED_CODES

    assert DROPPED_CANONICAL_KEY not in golden["canonical"].model_dump()
    texts = [p.read_text(encoding="utf-8", errors="replace") for p in golden["root"].rglob("*") if p.is_file()]
    assert any("VAL-POOL-CONTRATO-OK" in t for t in texts)  # validations persisted: check not vacuous
    assert not any(code in t for t in texts for code in REMOVED_CODES)


def test_no_float_pool_contract_money(golden: dict[str, Any]) -> None:
    """#234 (P23 N46): the persisted pool contract, chains, summaries and teams carry no float money."""
    from tests.reference_formalism.pool_contract_money_reference import DROPPED_KEYS

    dumped = golden["canonical"].model_dump()
    assert dumped.get("contratos_recurso"), "golden has no pool contract: check would be vacuous"
    for section, model in (
        ("contratos_recurso", "contract"),
        ("cadeias_perpetuacao", "chain"),
        ("resumo_utilizacao_contratos", "summary"),
        ("equipes_diretas", "team"),
    ):
        for row in dumped.get(section) or []:
            assert not set(DROPPED_KEYS[model]) & set(row), (section, row.get("contrato_id") or row.get("item_id"))
    # The Skill 04 campaign analysis, which also had "custo_standby_total", left with N47.
    keys = {f'"{k}"' for names in DROPPED_KEYS.values() for k in names}
    texts = [p.read_text(encoding="utf-8", errors="replace") for p in golden["root"].rglob("*.json") if p.is_file()]
    assert texts and not any(k in t for t in texts for k in keys)


def test_no_skill04_campaign_analysis(golden: dict[str, Any]) -> None:
    """#234 (P23 N47): no analise_campanhas, no VAL-CAMP-01; CAMPANHA.FROTA lists the pool instances."""
    from openpyxl import load_workbook

    from tests.reference_formalism.skill04_campaign_reference import DROPPED_CANONICAL_KEY, HEADER, REMOVED_CODE

    canonical = golden["canonical"]
    assert DROPPED_CANONICAL_KEY not in canonical.model_dump()
    texts = [p.read_text(encoding="utf-8", errors="replace") for p in golden["root"].rglob("*") if p.is_file()]
    assert any("VAL-POOL-CONTRATO-OK" in t for t in texts)  # validations persisted: check not vacuous
    assert not any(REMOVED_CODE in t or f'"{DROPPED_CANONICAL_KEY}"' in t for t in texts)
    ids = sorted(i.instancia_id for i in canonical.instancias_recurso)
    assert ids, "golden has no pool instance: check would be vacuous"
    sheets = []
    for path in golden["root"].rglob("*.xlsx"):
        wb = load_workbook(BytesIO(path.read_bytes()))
        if "CAMPANHA.FROTA" in wb.sheetnames:
            sheets.append([[c.value for c in row] for row in wb["CAMPANHA.FROTA"].iter_rows()])
    assert sheets, "no CAMPANHA.FROTA sheet in the golden deliverables"
    for rows in sheets:
        (header,) = [r for r in rows if r and r[0] == "Instancia"]
        assert [v for v in header if v not in (None, "")] == HEADER
        assert sorted(r[0] for r in rows[rows.index(header) + 1 :] if r and r[0]) == ids


def test_roster_cube_not_evaluated(golden: dict[str, Any]) -> None:
    """#234 (P23 N48): on the golden canonical every real-roster cube face is NOT_EVALUATED."""
    from concilium.application.services.analytics.cubo_roster_real_projection import (
        resolve_cubo_roster_real_projection,
    )
    from tests.reference_formalism.roster_cube_reference import FACES, REASON_CODE, evaluate

    for face in FACES:
        proj = resolve_cubo_roster_real_projection(golden["canonical"], face=face)
        expected = evaluate({"face": face})
        assert proj["status"] == expected["status"] == "NOT_EVALUATED"
        assert [m["code"] for m in proj["motivos"]] == [REASON_CODE]
        assert proj["rows"] == [] and proj["totais"] is None


def test_teams_carry_no_float_money(golden: dict[str, Any]) -> None:
    """#234 (P23 N49): the persisted teams are physical; no N49.1 money field, no ADR-107
    reconciliation; VAL-MOB-LEADTIME-01 has no R$; derived resource types carry no daily cost."""
    from tests.reference_formalism.team_money_reference import DROPPED, LEADTIME_CODE, SPM

    canonical = golden["canonical"]
    equipes = canonical.equipes_diretas
    assert equipes, "golden has no direct team: check would be vacuous"
    persisted = json.loads(_one(golden["root"], "canonical.json").read_text(encoding="utf-8"))
    for eq in persisted["equipes_diretas"]:
        assert not DROPPED["EquipeDireta"] & set(eq), eq["item_id"]
        assert all(not DROPPED["FuncaoEquipeDireta"] & set(f) for f in eq["funcoes"])
        assert all(not DROPPED["EquipamentoEquipeDireta"] & set(e) for e in eq["equipamentos"])
    for eq in equipes:
        cron = next(sa for sa in canonical.cronograma.scheduled_activities if sa.activity_id == eq.item_id)
        ativos = sum(1 for d in cron.distribuicao_semanal.values() if d.num_equipes > 0)
        assert eq.permanencia_efetiva_meses == round(ativos / SPM, 4)
    entries = [
        json.loads(line)
        for path in golden["root"].rglob("invocations.log")
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    skill05 = [e for e in entries if e.get("skill") == "05-equipes-e-alocacao"]
    assert skill05, "no Skill 05 invocation logged: check would be vacuous"
    codes = {v["codigo"] for e in skill05 for v in e.get("validacoes") or []}
    assert LEADTIME_CODE in codes and "VAL-PLANEJAMENTO-OVERRIDE" not in codes
    avisos = [a for e in skill05 for a in e.get("avisos") or [] if "leadtime_mob_semanas" in a]
    assert avisos and all("R$" not in a and "0 semanas de pré-ativação" in a for a in avisos)
    derived = [t for t in canonical.tipos_recurso if t.proveniencia == "DERIVADO_SKILL05"]
    assert derived and all("custo_unitario_dia" not in t.model_dump() for t in derived)  # N49.5 -> N52


def test_planning_record_is_physical(golden: dict[str, Any]) -> None:
    """#234 (P23 N53): the persisted plan has one physical record per EAP item and no catalog price."""
    from tests.reference_formalism.planning_record_reference import FIELDS

    persisted = json.loads(_one(golden["root"], "canonical.json").read_text(encoding="utf-8"))
    plan = persisted.get("planejamento") or []
    assert plan, "golden has no planning record: check would be vacuous"
    assert all(tuple(p) == FIELDS for p in plan)
    assert [p["item_id"] for p in plan] == [e["item_id"] for e in persisted["eap"]]
    assert all(p["produtividade_catalogo"] > 0 for p in plan)


def test_resource_types_and_pools_carry_no_float_money(golden: dict[str, Any]) -> None:
    """#234 (P23 N52): no persisted resource type has a daily cost and no pool an acquisition cost."""
    from tests.reference_formalism.resource_type_money_reference import DROPPED

    persisted = json.loads(_one(golden["root"], "canonical.json").read_text(encoding="utf-8"))
    tipos, pools = persisted.get("tipos_recurso") or [], persisted.get("recurso_pool") or []
    assert tipos and pools, "golden has no resource type or pool: check would be vacuous"
    assert all(not DROPPED["TipoRecurso"] & set(t) for t in tipos)
    assert all(not DROPPED["RecursoPool"] & set(p) for p in pools)


def test_fuel_consumption_is_declared_and_no_p_canonico(golden: dict[str, Any]) -> None:
    """#234 (P23 N50): no L/h derived from money and no P_canonico diagnostic in the logged runs;
    every persisted consumption is either declared (> 0) or not evaluated (null) with VAL-EQUIP-COMB-03."""
    from tests.reference_formalism.fuel_consumption_reference import REMOVED_CODES

    entries = [
        json.loads(line)
        for path in golden["root"].rglob("invocations.log")
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_skill = {e.get("skill") for e in entries}
    assert {"04-cronograma", "05-equipes-e-alocacao"} <= by_skill, by_skill
    codes = {v["codigo"] for e in entries for v in e.get("validacoes") or []}
    assert not codes & REMOVED_CODES
    assert codes & {"VAL-EQUIP-COMB-01", "VAL-EQUIP-COMB-02", "VAL-EQUIP-COMB-03"}, "no fuel check: vacuous"
    persisted = json.loads(_one(golden["root"], "canonical.json").read_text(encoding="utf-8"))
    equipamentos = [e for eq in persisted["equipes_diretas"] for e in eq["equipamentos"]]
    assert equipamentos, "golden has no team equipment: check would be vacuous"
    assert all(e.get("consumo_litros_hora") is None or e["consumo_litros_hora"] > 0 for e in equipamentos)
    if any(e.get("consumo_litros_hora") is None for e in equipamentos):
        assert "VAL-EQUIP-COMB-03" in codes



def test_lns_on_golden_activities_matches_the_oracle(golden: dict[str, Any]) -> None:
    """#314 (P23 N55): the LNS over the golden schedule's activities is the λ0-prioritised SSGS pass
    of the oracle, and nothing persisted carries a mobilisation cost."""
    from concilium.application.scheduling.lns_scheduler import LnsScheduler
    from concilium.application.scheduling.models import Activity, ActivityDAG, ResourcePool
    from tests.reference_formalism.lns_schedule_reference import evaluate

    raw = _one(golden["root"], "canonical.json").read_text(encoding="utf-8")
    assert "mob_cost" not in raw and "C_mob" not in raw
    persisted = json.loads(raw)
    sched = persisted["cronograma"]["scheduled_activities"]
    assert len(sched) >= 2, "golden schedule too small: check would be vacuous"
    eap_of = {a["atividade_id"]: a["eap_item_id"] for a in persisted["atividades"]}
    edges = [
        (eap_of[e["de"]], eap_of[e["para"]], str(e["completion_threshold_pct"]))
        for e in persisted["activity_dag"]["arestas"]
    ]
    assert edges, "golden DAG has no edge: check would be vacuous"
    demand = {s["activity_id"]: {r: int(q) for r, q in s["assigned_resources"].items()} for s in sched}
    capacity = {r: max(d.get(r, 0) for d in demand.values()) for r in {r for d in demand.values() for r in d}}
    first = sched[0]["activity_id"]
    case = {
        "kind": "lns_schedule",
        "activities": [{"id": s["activity_id"], "duration": s["duration_weeks"], "demand": demand[s["activity_id"]]}
                       for s in sched],
        "precedence": [{"from": a, "to": b, "threshold": t} for a, b, t in edges],
        "lambdas": [[["X", first, "R"], "1"]],
        "capacity": capacity,
    }
    acts = [Activity(activity_id=a["id"], description="", duration_weeks=a["duration"],
                     required_resources=a["demand"]) for a in case["activities"]]
    dag = ActivityDAG(activities=acts, precedence=[(a, b) for a, b, _ in edges],
                      thresholds={(a, b): float(t) for a, b, t in edges})
    out = LnsScheduler(initial_lambdas={("X", first, "R"): 1.0}).schedule(dag, ResourcePool(resources=capacity))
    expected = evaluate(case)
    assert expected["feasible"] and out.feasible
    assert out.makespan == expected["makespan"]
    assert {s.activity_id: s.start_week for s in out.scheduled_activities} == expected["starts"]


def test_golden_catalog_compositions_are_physically_intact(golden: dict[str, Any]) -> None:
    """#315 (P23 N56): the productions behind the golden plan pass the physical integrity check,
    equal to the oracle, with no PU computed."""
    from concilium.application.catalog.composition_integrity import verificar_composicao
    from tests.reference_formalism.composition_integrity_reference import evaluate
    from tests.support.golden_pipeline import catalog, scenario

    cat = catalog(scenario(golden["scenario"]))
    persisted = json.loads(_one(golden["root"], "canonical.json").read_text(encoding="utf-8"))
    cpu_ids = {p["cpu_id"] for p in persisted["planejamento"]}
    refs = {c.get("producao_id_ref") for c in cat["cpus"] if c["codigo"] in cpu_ids}
    producoes = [p for p in (cat.get("produtividades") or cat.get("producoes") or []) if p.get("id") in refs]
    assert producoes, "golden plan reaches no catalog production: check would be vacuous"
    result = verificar_composicao(producoes, cat["insumos"])
    assert result == evaluate({"kind": "composition_integrity", "producoes": producoes, "insumos": cat["insumos"]})
    assert result["ok"] and result["com_composicao"] >= 1


def test_p18_consumables_close_the_exact_scope(golden: dict[str, Any]) -> None:
    """#288 (P23 N57): on the golden run, every PER_DELIVERED_UNIT good of every activity consumes
    exactly coef·Q in total, week by week equal to the oracle's Q·q_w/Σq split."""
    from fractions import Fraction

    from concilium.application.scheduling.physical_consumption_rates import ConsumptionBasis
    from concilium.application.scheduling.skill04_consumption_preview import (
        book_skill04_planned_consumption_preview,
        build_activity_goods_from_catalog,
    )
    from concilium.application.scheduling.skill06_p18c_consumption_preview import build_skill05_exact_pool_ledger
    from tests.reference_formalism.exact_scope_consumption_reference import evaluate
    from tests.support.golden_pipeline import catalog, scenario

    canonical = golden["canonical"]
    goods = build_activity_goods_from_catalog(canonical, catalog(scenario(golden["scenario"])))
    p18 = book_skill04_planned_consumption_preview(canonical, build_skill05_exact_pool_ledger(canonical), goods)
    scope = {item.item_id: item.quantitativo for item in canonical.eap}
    checked = 0
    for activity in canonical.cronograma.scheduled_activities:
        for good_id, (priced, _) in goods[activity.activity_id].items():
            if priced.rate.basis != ConsumptionBasis.PER_DELIVERED_UNIT:
                continue
            case = {
                "kind": "exact_scope_consumption",
                "scope": str(scope[activity.activity_id]),
                "weeks": [[w, str(r.qtd_executada)] for w, r in sorted(activity.distribuicao_semanal.items())],
                "coef": str(priced.rate.physical_rate),
                "price": "1",
            }
            expected = evaluate(case)["consumed"]
            got = {
                e.week: str(e.measure.physical_quantity)
                for e in p18.consumption.evidence
                if e.activity_id == activity.activity_id and e.measure.good_id == good_id
            }
            assert got == expected
            total = sum((Fraction(v) for v in got.values()), Fraction(0))
            assert total == Fraction(case["coef"]) * Fraction(case["scope"])
            checked += 1
    assert checked, "golden has no delivered-unit consumable: check would be vacuous"
