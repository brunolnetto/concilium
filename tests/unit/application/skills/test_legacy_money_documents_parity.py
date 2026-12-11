"""Parity: production documents against the N36 goldens (P23, #234)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from concilium.application.runtime.deliverables.reports.financial_report_pdf import _build_mob_flowables
from concilium.domain.models.canonical._pool_recursos import (
    CAMPOS_DINHEIRO_LEGADO_INSTANCIA,
    CAMPOS_DINHEIRO_LEGADO_RESUMO,
)
from tests.reference_formalism.legacy_money_documents_reference import INSTANCE_MONEY, SUMMARY_MONEY

ROOT = Path(__file__).resolve().parents[4]
VECTOR = ROOT / "tests/reference_formalism/vectors/economic_legacy_money_documents_v1.json"
SKILLS = ROOT / "src/concilium/application/skills/manifests"


def _package(name: str, init: Path):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, init, submodule_search_locations=[str(init.parent)])
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def _cases(kind: str) -> list[dict]:
    return [c for c in json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"] if c["case"]["kind"] == kind]


def _served(record: dict, excluded: frozenset[str]) -> dict:
    # The production dump is model_dump(exclude=...); on a plain record that is this filter.
    return {k: v for k, v in record.items() if k not in excluded}


def test_production_field_sets_are_the_n36_sets() -> None:
    assert CAMPOS_DINHEIRO_LEGADO_INSTANCIA == frozenset(INSTANCE_MONEY)
    assert CAMPOS_DINHEIRO_LEGADO_RESUMO == frozenset(SUMMARY_MONEY)


@pytest.mark.parametrize("case", _cases("instance_record"), ids=lambda c: c["case_id"])
def test_instance_dump(case: dict) -> None:
    from concilium.domain.models.canonical import InstanciaRecurso

    record = case["case"]["record"]
    dumped = InstanciaRecurso(semana_entrada="2026-W19", semana_saida="2026-W23", **record).model_dump(
        exclude=set(CAMPOS_DINHEIRO_LEGADO_INSTANCIA)
    )
    assert {k: dumped[k] for k in case["expected"]} == case["expected"]
    assert not CAMPOS_DINHEIRO_LEGADO_INSTANCIA & set(dumped)
    assert _served(record, CAMPOS_DINHEIRO_LEGADO_INSTANCIA) == case["expected"]


@pytest.mark.parametrize("case", _cases("summary_record"), ids=lambda c: c["case_id"])
def test_summary_dump(case: dict) -> None:
    assert _served(case["case"]["record"], CAMPOS_DINHEIRO_LEGADO_RESUMO) == case["expected"]


@pytest.mark.parametrize("case", _cases("team_row"), ids=lambda c: c["case_id"])
def test_team_row(case: dict) -> None:
    helpers = _package("_n36_skill09_helpers", SKILLS / "09-relatorio-e-artefatos/_skill_helpers/__init__.py")
    canonical = SimpleNamespace(equipes_diretas=[SimpleNamespace(**case["case"]["team"])])
    if "expected_error" in case:
        with pytest.raises(AttributeError):
            helpers._build_equipe_rows(canonical)
    else:
        assert helpers._build_equipe_rows(canonical) == [case["expected"]]


@pytest.mark.parametrize("case", _cases("pdf_lifecycle_columns"), ids=lambda c: c["case_id"])
def test_pdf_lifecycle_columns(case: dict) -> None:
    captured: dict = {}

    class _Table:
        def __init__(self, data, colWidths):
            captured["data"], captured["widths"] = data, colWidths

        def setStyle(self, _style):
            return None

    rl = {
        "Paragraph": lambda text, _style=None: text,
        "Table": _Table,
        "TableStyle": lambda spec: spec,
        "KeepTogether": lambda items: items,
        "Spacer": lambda *_a: None,
        "colors": SimpleNamespace(white="white", HexColor=lambda v: v),
        "ParagraphStyle": lambda *_a, **_k: None,
        "mm": 1,
    }
    inst = {"instancia_id": "EQ-01", "tipo_id": "EQ", "custo_mob_instancia": 7.0, "custo_demob_instancia": 8.0}
    _build_mob_flowables([inst], {"base": {"Normal": None}, "h2": None}, rl, 100.0)
    header = [h.replace("<b>", "").replace("</b>", "") for h in captured["data"][0]]
    assert header == case["expected"]
    assert len(captured["data"][1]) == len(header) == len(captured["widths"])


@pytest.mark.parametrize("case", _cases("ratio_policy"), ids=lambda c: c["case_id"])
def test_ratio_policy(case: dict) -> None:
    from concilium.application.skills import _load

    _load("06-resultado-financeiro", "run_resultado_financeiro")
    skill = sys.modules["_concilium_skillpkg_06_resultado_financeiro.skill"]
    spec = case["case"]
    perfil = {"razao_indireto_direto_alvo": {"min": 0.1, "max": 0.2}} if spec["declared"] else {}
    equipes = [SimpleNamespace(custo_total=1.0)] if spec["has_teams"] else []
    # N43: the check moved from the removed float indirect stage into Skill 06 itself.
    item = skill._razao_indireto_direto_nao_avaliada(perfil, SimpleNamespace(equipes_diretas=equipes))
    validacoes = [item] if item is not None else []
    got = [
        {"codigo": v.codigo, "status": v.status, "marker": "NOT_EVALUATED"}
        for v in validacoes
        if "NOT_EVALUATED" in (v.mensagem or "")
    ]
    assert got == case["expected"] and len(validacoes) == len(got)
