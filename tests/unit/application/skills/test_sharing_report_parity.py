"""Parity: canonical, Skill 05 and the Markdown report against the N41 goldens (P23, #234)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import concilium.domain.models.canonical as canonical_models
from concilium.application.runtime.deliverables.reports.financial_report_markdown import (
    render_financial_report_markdown,
)
from concilium.domain.models.canonical import CanonicalModel
from tests.reference_formalism.sharing_report_reference import (
    MARKDOWN_SECTION,
    REMOVED_CODES,
    REMOVED_MODELS,
    REPORT_KEY,
)
from tests.support.cubo_canonical import _make_canonical

ROOT = Path(__file__).resolve().parents[4]
VECTOR = ROOT / "tests/reference_formalism/vectors/economic_sharing_report_v1.json"
SKILL05 = ROOT / "src/concilium/application/skills/manifests/05-equipes-e-alocacao"


def _cases(kind: str) -> list[dict]:
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


@pytest.mark.parametrize("case", _cases("read_canonical"), ids=lambda c: c["case_id"])
def test_canonical_reads_back_without_the_report(case: dict) -> None:
    base = _make_canonical(n_atividades=1).model_dump(mode="json")
    persisted = {**base, **{k: v for k, v in case["case"]["persisted"].items() if k != "versao"}}
    expected = {k: v for k, v in case["expected"].items() if k != "versao"}
    dumped = CanonicalModel.model_validate(persisted).model_dump(mode="json")
    assert REPORT_KEY not in dumped
    assert {k: dumped[k] for k in expected} == expected


def test_report_models_are_gone() -> None:
    assert REPORT_KEY not in CanonicalModel.model_fields
    assert not [name for name in REMOVED_MODELS if hasattr(canonical_models, name)]


@pytest.mark.parametrize("case", _cases("markdown"), ids=lambda c: c["case_id"])
def test_markdown_has_no_sharing_section(case: dict) -> None:
    markdown = render_financial_report_markdown(case["case"]["payload"])
    assert (MARKDOWN_SECTION in markdown) is case["expected"]


@pytest.mark.parametrize("case", _cases("codes"), ids=lambda c: c["case_id"])
def test_skill05_cannot_emit_the_removed_codes(case: dict) -> None:
    source = "\n".join(p.read_text(encoding="utf-8") for p in SKILL05.rglob("*.py"))
    emittable = [c for c in case["case"]["codes"] if c not in REMOVED_CODES or c in source]
    assert emittable == case["expected"]
