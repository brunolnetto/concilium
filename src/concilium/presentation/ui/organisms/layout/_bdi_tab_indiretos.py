"""Streamlit UI — aba de BDI do projeto.

Mostra só a declaração exata de BDI (N9.1). O editor legado em float
(`bdi_aplicado`, `tabela_bdi`, `tax_scenario`) saiu em #234 (P23 N44/N45), e
também o editor de indiretos por categoria (N43).
"""

from __future__ import annotations

from ._bdi_exato_editor import render_bdi_exato


def render_bdi_tab(base_url: str, project: dict, actor: str) -> None:
    """Render the project BDI tab: the exact declaration only (N9.1)."""
    render_bdi_exato(base_url, project["project_id"], actor)
