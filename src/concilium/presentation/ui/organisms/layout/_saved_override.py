"""Camada de apresentação — layout Streamlit (parte extraída de layout.py)."""

from __future__ import annotations

import json

import streamlit as st

from ...helpers.helpers import (
    collect_skill_candidates,
    extract_skill_base_inputs,
    set_path,
)
from ...infra.api import api_call
from ...molecules.components import (
    render_mapping_table,
    render_numeric_override_editor,
)


def _render_numeric_override_section(
    project_id: str, reference: dict, current: dict, base_url: str, actor: str
) -> None:
    """Renders the numeric override editor section."""
    st.divider()
    st.subheader("Override numérico rápido")
    skill_options = collect_skill_candidates(reference, current)
    numeric_skill_id = st.selectbox(
        "Skill para edição simplificada", options=skill_options, key=f"numeric-override-skill-{project_id}"
    )
    base_inputs = extract_skill_base_inputs(reference, numeric_skill_id)
    current_inputs = current.get(numeric_skill_id, {}) if isinstance(current.get(numeric_skill_id), dict) else {}
    with st.expander(f"Composição base - {numeric_skill_id}", expanded=False):
        if base_inputs:
            render_mapping_table("Base de referência", base_inputs)
        else:
            st.info("Sem composição base encontrada para este skill na referência.")
    numeric_rows = render_numeric_override_editor(project_id, numeric_skill_id, base_inputs, current_inputs)
    if numeric_rows:
        if st.button("Salvar override numérico", key=f"save-numeric-{project_id}", type="primary"):
            new_inputs = json.loads(json.dumps(base_inputs)) if isinstance(base_inputs, dict) else {}
            for row in numeric_rows:
                dotted = str(row.get("campo") or "")
                if not dotted:
                    continue
                set_path(new_inputs, dotted, float(row.get("novo_valor") or 0.0))
            result = api_call(
                method="POST",
                path=f"/api/projects/{project_id}/overrides",
                base_url=base_url,
                payload={"skill_id": numeric_skill_id, "inputs": new_inputs},
                actor=actor,
            )
            st.success(f"Override numérico salvo para {numeric_skill_id}")
            render_mapping_table("Overrides atualizados", result)


def _render_remove_override_section(project_id: str, current: dict, base_url: str, actor: str) -> None:
    """Renders the quick-remove override section."""
    st.divider()
    st.caption("Remoção rápida de override por skill")
    removable_skills = sorted([k for k, v in current.items() if isinstance(v, dict)])
    if not removable_skills:
        st.info("Nenhum override explícito para remover no momento.")
        return
    remove_skill_id = st.selectbox(
        "Skill para remover override", options=removable_skills, key=f"remove-override-skill-{project_id}"
    )
    if st.button("Remover override da skill selecionada", key=f"remove-override-btn-{project_id}", type="secondary"):
        result = api_call(
            method="DELETE",
            path=f"/api/projects/{project_id}/overrides/{remove_skill_id}",
            base_url=base_url,
            actor=actor,
        )
        st.success("Override removido")
        render_mapping_table("Override atualizado", result)


def render_saved_override(base_url: str, project_id: str, actor: str) -> None:
    """Render saved overrides editor."""
    st.subheader("4) Overrides salvos")
    try:
        current = api_call(method="GET", path=f"/api/projects/{project_id}/overrides", base_url=base_url, actor=actor)
    except Exception as exc:
        st.error(f"Falha ao carregar overrides: {exc}")
        return
    st.caption("Overrides atualmente salvos")
    render_mapping_table("Overrides atuais", current)
    if not any(isinstance(v, dict) for v in current.values()):
        st.info("Sem override explícito salvo. Abaixo você pode editar diretamente a composição base por skill.")
    try:
        reference = api_call(
            method="GET", path=f"/api/projects/{project_id}/benchmark-reference", base_url=base_url, actor=actor
        )
    except Exception:
        reference = {}
    _render_numeric_override_section(project_id, reference, current, base_url, actor)
    _render_remove_override_section(project_id, current, base_url, actor)


