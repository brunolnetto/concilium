"""Coverage sweep 11 — files below 90%:

- _indiretos/_skill_helpers_a.py (88%) — missing: 38, 122-124, 132, 137, 170, 202-203, 216-217, 242->exit
- mixins/catalog.py (88%) — missing: 49->53, 52, 85-110, 123-124, 167->162, 215-216, 230-231, 237-238,
                                       248->251, 255->251, 259->255, 264-265, 280
- recursos.py (89%) — missing: 77, 271-295
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from unittest.mock import MagicMock

_ROOT = Path(__file__).resolve().parents[4]

def _load_ind_helpers_a():
    path = (
        _ROOT
        / "src/concilium/application/skills/manifests"
        / "06-resultado-financeiro/_indiretos/_skill_helpers/_dimensionamento.py"
    )
    spec = importlib.util.spec_from_file_location("ind_helpers_a_sw11", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── recursos.py (excel sheets) ────────────────────────────────────────────────


class TestRenderCalendarioOperacional:
    def test_item_not_dict_nor_model_uses_empty_row_data(self):
        """Line 77: item is neither model_dump-able nor dict → row_data = {}."""
        from openpyxl import Workbook

        from concilium.infrastructure.adapters.excel.sheets.recursos import render_calendario_operacional

        wb = Workbook()
        canonical = MagicMock()
        # a plain string is neither a model nor a dict
        canonical.calendario_operacional = ["plain_string"]
        canonical.cronograma = None

        render_calendario_operacional(wb, canonical)
        ws = wb["CALENDARIO.OP"]
        # semana = str({}.get("semana_iso", "")) == ""
        assert ws.cell(row=5, column=1).value == ""

