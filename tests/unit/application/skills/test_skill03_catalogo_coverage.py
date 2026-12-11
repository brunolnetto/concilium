"""Coverage tests for missing lines in skill 03-catalogo-de-recursos/skill.py.

Missing lines covered:
  _build_pool_from_specs: fallback to pools_existentes when pool is empty
(#234, P23 N52: _resolve_custo_unit_from_repo saiu)
"""

import importlib.util
import uuid
from pathlib import Path

_SKILL_PATH = Path("src/concilium/application/skills/manifests/03-catalogo-de-recursos/skill.py")

spec = importlib.util.spec_from_file_location("skill03", _SKILL_PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

_build_pool_from_specs = mod._build_pool_from_specs


# ---------------------------------------------------------------------------
# _resolve_custo_unit_from_repo
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# _build_pool_from_specs — line 156
# ---------------------------------------------------------------------------


def _make_pool_entry(tipo_id: str, projeto_id: str):
    """Create a minimal RecursoPool-like object via the domain model."""
    from concilium.domain.models.canonical import RecursoPool

    return RecursoPool(
        id=str(uuid.uuid4()),
        tipo_id=tipo_id,
        projeto_id=projeto_id,
        quantidade_total=3,
        quantidade_disponivel=3,
    )


class TestBuildPoolFromSpecsLine156:
    """Line 156: pool_inicial is empty and pools_existentes is non-empty.

    Expected: pool is populated from pools_existentes.values() instead of
    generating one-per-tipo fallback entries.
    """

    def test_fallback_to_pools_existentes_when_pool_inicial_empty(self):
        projeto_id = str(uuid.uuid4())
        existing1 = _make_pool_entry("EQUIP-A", projeto_id)
        existing2 = _make_pool_entry("EQUIP-B", projeto_id)
        pools_existentes = {existing1.id: existing1, existing2.id: existing2}

        tipos_por_id = {}  # no types known — pool_inicial is empty, not relevant
        validacoes = []

        result = _build_pool_from_specs(
            pool_inicial=[],
            tipos_por_id=tipos_por_id,
            pools_existentes=pools_existentes,
            projeto_id=projeto_id,
            validacoes=validacoes,
        )

        assert len(result) == 2
        result_ids = {p.id for p in result}
        assert existing1.id in result_ids
        assert existing2.id in result_ids
        assert validacoes == []

    def test_fallback_to_pools_existentes_preferred_over_per_tipo_default(self):
        """When pools_existentes is non-empty, line 156 is taken (not 158-167)."""
        projeto_id = str(uuid.uuid4())
        existing = _make_pool_entry("EQUIP-Z", projeto_id)
        pools_existentes = {existing.id: existing}

        from concilium.domain.models.canonical import TipoRecurso

        tipo = TipoRecurso(id="EQUIP-Z", nome="Equipamento Z", categoria="EQUIPAMENTO")
        tipos_por_id = {"EQUIP-Z": tipo}
        validacoes = []

        result = _build_pool_from_specs(
            pool_inicial=[],
            tipos_por_id=tipos_por_id,
            pools_existentes=pools_existentes,
            projeto_id=projeto_id,
            validacoes=validacoes,
        )

        # Must return the existing pool (id preserved), not a newly generated one
        assert len(result) == 1
        assert result[0].id == existing.id
        assert result[0].quantidade_total == 3

    def test_per_tipo_fallback_when_pools_existentes_empty(self):
        """Else branch (lines 158-167): pools_existentes is empty — one pool per tipo."""
        projeto_id = str(uuid.uuid4())

        from concilium.domain.models.canonical import TipoRecurso

        tipo_a = TipoRecurso(id="A", nome="A", categoria="EQUIPAMENTO")
        tipo_b = TipoRecurso(id="B", nome="B", categoria="MATERIAL")
        tipos_por_id = {"A": tipo_a, "B": tipo_b}
        validacoes = []

        result = _build_pool_from_specs(
            pool_inicial=[],
            tipos_por_id=tipos_por_id,
            pools_existentes={},
            projeto_id=projeto_id,
            validacoes=validacoes,
        )

        assert len(result) == 2
        tipo_ids = {p.tipo_id for p in result}
        assert tipo_ids == {"A", "B"}
        for p in result:
            assert p.quantidade_total == 1
