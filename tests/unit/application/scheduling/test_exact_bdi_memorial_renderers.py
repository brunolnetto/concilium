"""N14 (#233): every reader of the BDI memorial shows the exact memorial or only the notice."""

from __future__ import annotations

import json
from types import SimpleNamespace

from openpyxl import Workbook

from concilium.application.runtime.deliverables.reports.memorial_bdi_markdown import render_memorial_bdi_markdown
from concilium.application.scheduling.exact_bdi_memorial import build_exact_bdi_memorial
from concilium.infrastructure.adapters.excel.sheets.memorial._bdi_exato import render_memorial_bdi_exato
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado


def _sheet_text(ws) -> str:
    return "\n".join(str(c.value) for row in ws.iter_rows() for c in row if c.value is not None)


def test_markdown_evaluated_shows_tcu_rates_ledger_and_gates() -> None:
    memorial = build_exact_bdi_memorial(canonical(evaluated_resultado()))
    md = render_memorial_bdi_markdown({"meta": {"projeto": "P"}, **memorial})
    assert "# Memorial de Cálculo do BDI — P" in md
    assert "TCU" in md
    assert "Equipamentos (serviços)" in md
    assert "Regulatório: PASS" in md
    assert "com BDI" not in md and "c/BDI" not in md


def test_markdown_not_evaluated_shows_no_number() -> None:
    md = render_memorial_bdi_markdown(build_exact_bdi_memorial(canonical(unknown_resultado())))
    assert "_não avaliado_" in md
    assert "R$" not in md and "%" not in md


def test_excel_evaluated_carries_exact_rationals() -> None:
    wb = Workbook()
    render_memorial_bdi_exato(wb, canonical(evaluated_resultado()))
    text = _sheet_text(wb["MEMORIAL.BDI"])
    assert "159/5" in text  # exact total price next to the display value
    assert "1/5" in text  # EQ beta exact
    assert "NÃO AVALIADO" not in text


def test_excel_not_evaluated_shows_only_notice() -> None:
    wb = Workbook()
    render_memorial_bdi_exato(wb, canonical(unknown_resultado()))
    ws = wb["MEMORIAL.BDI"]
    assert "NÃO AVALIADO" in _sheet_text(ws)
    assert not any(isinstance(c.value, (int, float)) for row in ws.iter_rows() for c in row)


def test_skill09_memorial_json_is_the_exact_memorial() -> None:
    from concilium.application.skills import load_skill_stage

    gerar = load_skill_stage("09-relatorio-e-artefatos", "_artefatos_bytes", "_gerar_memorial_json_bytes")
    projeto = SimpleNamespace(nome="P", id="p1")
    sem_resultado = SimpleNamespace(projeto=projeto, resultado=None)
    assert gerar(sem_resultado) is None
    can = canonical(evaluated_resultado(), projeto=projeto)
    payload = json.loads(gerar(can).decode("utf-8"))
    assert payload["status"] == "AVALIADO"
    assert payload["total"]["preco"] == "159/5"
    assert payload["meta"] == {"projeto": "P", "projeto_id": "p1"}
