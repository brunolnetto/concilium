"""Parity: the Skill 06 planning record and its readers against the N53 goldens (P23, #234)."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from concilium.application.skills import load_skill_stage
from concilium.domain.models.canonical import Planejamento
from tests.reference_formalism.planning_record_reference import DROPPED, FIELDS

VECTOR = Path(__file__).resolve().parents[4] / "tests/reference_formalism/vectors/economic_planning_record_v1.json"
RUN = load_skill_stage("06-resultado-financeiro", "_precificacao", "run_precificacao_unitaria")
REPORT = importlib.import_module(
    "concilium.application.skills.manifests.09-relatorio-e-artefatos._skill_helpers._planejamento"
)


def _cases(kind: str) -> list[dict]:
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


def _approx(entry: dict | None) -> dict | None:
    return None if entry is None else {k: (pytest.approx(v) if isinstance(v, float) else v) for k, v in entry.items()}


@pytest.mark.parametrize("case", _cases("read_record"), ids=lambda c: c["case_id"])
def test_old_record_reads_without_price(case: dict) -> None:
    assert Planejamento.model_validate(case["case"]["persisted"]).model_dump(mode="json") == case["expected"]


def _canonical(case: dict) -> SimpleNamespace:
    item = case["item"]
    weeks = {i: SimpleNamespace(num_equipes=n, eta_p=eta) for i, (n, eta) in enumerate(case.get("weeks") or [])}
    activities = [SimpleNamespace(activity_id=item["item_id"], distribuicao_semanal=weeks)] if weeks else []
    return SimpleNamespace(
        eap=[SimpleNamespace(**item)],
        cronograma=SimpleNamespace(scheduled_activities=activities),
        model_copy=lambda update: SimpleNamespace(**update),
    )


@pytest.mark.parametrize("case", _cases("plan_item"), ids=lambda c: c["case_id"])
def test_skill06_planning_record(case: dict) -> None:
    spec = case["case"]
    catalogo = {
        "cpus": [{"codigo": code, **cpu} for code, cpu in spec["cpus"].items()],
        "produtividades": [{"id": pid, **prod} for pid, prod in spec["productions"].items()],
    }
    inputs = {"planejamento_item_overrides": spec["overrides"]} if spec.get("overrides") else {}
    result = RUN(_canonical(spec), inputs, catalogo, {})
    entries = [p.model_dump(mode="json") for p in result.canonical.planejamento]
    assert entries == ([] if case["expected"]["entry"] is None else [_approx(case["expected"]["entry"])])
    assert [v.codigo for v in result.validacoes] == case["expected"]["codes"]


@pytest.mark.parametrize("case", _cases("report_row"), ids=lambda c: c["case_id"])
def test_skill09_planning_row(case: dict) -> None:
    spec = case["case"]
    row = REPORT._build_planejamento_row(
        Planejamento(**spec["record"]), SimpleNamespace(**spec["eap"]), {}, has_criticidade=False
    )
    assert row == case["expected"]


def test_model_fields_are_the_physical_record() -> None:
    assert tuple(Planejamento.model_fields) == FIELDS
    assert not DROPPED & set(Planejamento.model_fields)


def test_excel_planning_sheets_carry_no_price() -> None:
    from openpyxl import Workbook

    from concilium.infrastructure.adapters.excel.sheets.operacional import render_planejamento_ml

    canonical = SimpleNamespace(
        cost_criticality_report=None,
        eap=[SimpleNamespace(item_id="eap-01", ordem=1, descricao="Escavação", unidade="m3")],
        planejamento=[Planejamento(item_id="eap-01", cpu_id="CPU-A", quantitativo=250.0, produtividade_catalogo=4.0)],
    )
    wb = Workbook()
    assert render_planejamento_ml(wb, canonical) is None
    ws = wb["PLANEJAMENTO"]
    assert [c.value for c in ws[2]] == ["Item ID", "Descrição", "Un.", "Quantitativo", "ρ_i catálogo (un/h)", "β_i"]
    assert [c.value for c in ws[3]] == ["eap-01", "Escavação", "m3", 250.0, 4.0, 1.0]
    assert "TOTAL_SEM_BDI" not in wb.defined_names
