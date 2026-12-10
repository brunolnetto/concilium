from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from concilium.application.services.concilium_service import ConciliumDependencies, ConciliumService
from tests.unit.domain.models.test_cubo_analitico import _make_canonical


class _ProjectServiceStub:
    def __init__(self, canonical):
        self._canonical = canonical

    def get_last_canonical(self, project_id: str):
        assert project_id == "proj-123"
        return self._canonical


def _make_service(canonical) -> ConciliumService:
    deps = ConciliumDependencies(
        input_builder=SimpleNamespace(_config_root=Path(".")),
        repository=SimpleNamespace(),
        project_service=_ProjectServiceStub(canonical),
        override_service=SimpleNamespace(),
        pipeline_service=SimpleNamespace(),
        audit_service=SimpleNamespace(),
        benchmarks_root=Path("."),
    )
    return ConciliumService(deps)


def test_projection_contract_matrix_has_iteration2_faces():
    matrix = ConciliumService.get_cubo_projection_contract()

    assert "faces" in matrix
    assert "abc_curva" in matrix["faces"]
    assert "s_curve_custo" in matrix["faces"]
    assert "recursos_ativos_tempo" in matrix["faces"]


def test_projection_rejects_measure_profile_incompatible_with_face():
    canonical = _make_canonical(n_atividades=2, with_schedule=True)
    service = _make_service(canonical)

    with pytest.raises(ValueError, match="Measure profile inválido para a face"):
        service.get_cubo_analitico_projection(
            "proj-123",
            face="tempo_natureza",
            measure_profile="abc_custo_direto",
            aggregation_mode="pareto",
        )


def test_projection_rejects_aggregation_mode_incompatible_with_face():
    """Covers the false branch distinct from measure_profile: a globally
    valid aggregation_mode ("cumulative") that isn't allowed for the
    requested face, while the measure_profile itself is valid for that face."""
    canonical = _make_canonical(n_atividades=2, with_schedule=True)
    service = _make_service(canonical)

    with pytest.raises(ValueError, match="Aggregation mode inválido para a face"):
        service.get_cubo_analitico_projection(
            "proj-123",
            face="recursos_ativos_tempo",
            measure_profile="recursos_ativos",
            aggregation_mode="cumulative",
        )


def test_diesel_face_builds_the_physical_cube():
    """diesel_temporal (litros) é a única face ainda servida pelo cubo físico legado."""
    canonical = _make_canonical(n_atividades=2, with_schedule=True)
    payload = _make_service(canonical).get_cubo_analitico_projection("proj-123", face="diesel_temporal")
    assert isinstance(payload["rows"], list)
    assert set(payload["totais"]) == {"total_consumo_diesel_L"}


@pytest.mark.parametrize("face", ["tempo_natureza", "tempo_componente", "categoria_componente", "atividade_componente"])
def test_monetary_faces_are_the_exact_cube(monkeypatch, face):
    """#232 (P23 N18.4): faces em R$ vêm do cubo exato; o cubo legado nunca é construído."""
    from concilium.domain.services.analytics.cubo_analitico_builder import CuboAnaliticoBuilder
    from tests.support.exact_financial import canonical as exact_canonical
    from tests.support.exact_financial import evaluated_resultado, unknown_resultado

    def _boom(*args, **kwargs):
        raise AssertionError("o cubo legado não pode ser construído para uma face monetária")

    monkeypatch.setattr(CuboAnaliticoBuilder, "build", _boom)
    payload = _make_service(exact_canonical(evaluated_resultado())).get_cubo_analitico_projection(
        "proj-123", face=face
    )
    assert payload["status"] == "AVALIADO" and payload["rows"]
    assert all("valor_exato" in row for row in payload["rows"])
    payload = _make_service(exact_canonical(unknown_resultado())).get_cubo_analitico_projection(
        "proj-123", face=face
    )
    assert payload["status"] == "NOT_EVALUATED" and payload["rows"] == [] and payload["motivos"]
    assert "totais" not in payload


def test_contract_marks_face_status():
    faces = ConciliumService.get_cubo_projection_contract()["faces"]
    avaliadas = {f for f, spec in faces.items() if spec["status"] == "AVALIADO"}
    assert avaliadas == set(faces)  # #232: todas as faces avaliadas (físicas ou exatas)


def test_abc_face_is_the_exact_curve_without_the_legacy_cube(monkeypatch):
    """#230 (P23 N15.4): a face ABC vem dos lançamentos exatos; nunca do cubo legado."""
    from concilium.domain.services.analytics.cubo_analitico_builder import CuboAnaliticoBuilder
    from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

    def _boom(*args, **kwargs):
        raise AssertionError("o cubo legado não pode ser construído para a face ABC")

    monkeypatch.setattr(CuboAnaliticoBuilder, "build", _boom)
    payload = _make_service(canonical(evaluated_resultado())).get_cubo_analitico_projection(
        "proj-123", face="abc_curva"
    )
    assert payload["status"] == "AVALIADO" and payload["motivos"] == []
    assert [r["valor_exato"] for r in payload["rows"]] == ["14", "5/2"]
    payload = _make_service(canonical(unknown_resultado())).get_cubo_analitico_projection(
        "proj-123", face="abc_curva"
    )
    assert payload["status"] == "NOT_EVALUATED" and payload["rows"] == [] and payload["motivos"]
    assert "totais" not in payload


def test_projection_recursos_ativos_tempo_supports_count_distinct_mode():
    canonical = _make_canonical(n_atividades=2, with_schedule=True)
    service = _make_service(canonical)

    payload = service.get_cubo_analitico_projection(
        "proj-123",
        face="recursos_ativos_tempo",
        granularidade="mes",
        measure_profile="recursos_ativos",
        aggregation_mode="count_distinct",
    )

    assert payload["unit_type"] == "count"
    assert payload["aggregation_mode"] == "count_distinct"
    assert payload["rows"]
    assert {"periodo", "n_equipes_totais", "n_equipamentos_unicos"}.issubset(payload["rows"][0].keys())
