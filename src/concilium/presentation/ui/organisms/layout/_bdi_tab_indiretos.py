"""Streamlit UI — aba de BDI do projeto.

Mostra a declaração exata de BDI (N9.1) e, à parte, o editor legado em float.
O editor de indiretos por categoria (ADM/TOP/LAB/QSMS/MOB), que gravava
`categorias_config` para o estágio de indiretos em float, saiu em #234 (P23 N43).
"""

from __future__ import annotations

import streamlit as st

from ...infra.api import api_call
from ._bdi_editor import render_bdi_editor
from ._bdi_exato_editor import render_bdi_exato


def render_bdi_tab(base_url: str, project: dict, actor: str) -> None:
    """Render the project BDI tab: the exact declaration first, the legacy editor apart.

    The exact declaration (N9.1) is the only project BDI the exact price reads.
    The float editor writes Skill06 overrides consumed by the legacy stage only;
    it is kept, labelled as legacy, and never writes the exact declaration.
    """
    project_id = project["project_id"]
    render_bdi_exato(base_url, project_id, actor)
    st.divider()
    with st.expander("Legado (ponto flutuante) — não usado pelo preço exato", expanded=False):
        st.warning(
            "Editor legado: grava fatores em ponto flutuante nos overrides do Skill 06 (bdi_aplicado, tabela_bdi, "
            "tax_scenario), lidos apenas pelo estágio legado. O preço exato ignora estes valores e eles nunca são "
            "convertidos para a declaração exata acima."
        )
        try:
            reference = api_call(
                method="GET",
                path=f"/api/projects/{project_id}/benchmark-reference",
                base_url=base_url,
                actor=actor,
            )
        except Exception:
            reference = {}
        render_bdi_editor(base_url, project_id, actor, reference)
