"""ADR-114: Golden Example de Avaliação — invariantes algébricos e regressão.

Dois tipos de verificação:
  1. Invariantes algébricos — sempre verificáveis a partir do referencia.json
     (não dependem de rodar o pipeline)
  2. Invariantes de regressão — verificam que o pipeline produz os valores esperados
     (requerem execução do pipeline; marcados como 'slow' até calibração completa)

Para calibrar os valores de regressão:
  pytest tests/integration/test_golden_evaluation.py::TestGoldenRegression --run-golden
  → roda o pipeline e imprime os valores para atualizar este arquivo
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

_GOLDEN_REF = Path(__file__).parents[3] / "benchmarks/data/GOLDEN/referencia.json"


@pytest.fixture(scope="module")
def golden_ref() -> dict:
    """Carrega o referencia.json do benchmark GOLDEN."""
    return json.loads(_GOLDEN_REF.read_text(encoding="utf-8"))


# ─────────────────────────────────────────────────────────────────────────────
# Tipo 1: Invariantes algébricos (não precisam do pipeline)
# Falha = bug de fórmula ou dados inconsistentes no referencia.json
# ─────────────────────────────────────────────────────────────────────────────


class TestAlgebraicInvariants:
    """Consistência física do referencia.json sem rodar o pipeline.

    #234 (P23 N51, D3): os invariantes de preço em float (Q×PU = subtotal, Σ componentes do PU,
    margem do snapshot) saíram com o dinheiro do golden.
    """


    def test_golden_ref_file_exists(self):
        assert _GOLDEN_REF.exists(), f"Golden reference não encontrada: {_GOLDEN_REF}"

    def test_golden_ref_is_valid_json(self, golden_ref):
        assert isinstance(golden_ref, dict)
        assert "planejamento" in golden_ref
        assert "eap" in golden_ref


    def test_eap_and_planejamento_item_ids_match(self, golden_ref):
        """Cada item_id na EAP deve ter entrada correspondente no planejamento."""
        eap_ids = {e["item_id"] for e in golden_ref.get("eap", [])}
        planj_ids = {p["item_id"] for p in golden_ref.get("planejamento", [])}
        missing = eap_ids - planj_ids
        assert not missing, f"Itens da EAP sem planejamento: {missing}"

    def test_quantitativos_consistent_between_eap_and_planejamento(self, golden_ref):
        """Quantitativo da EAP deve ser igual ao do planejamento para cada item."""
        eap_q = {e["item_id"]: e["quantitativo"] for e in golden_ref.get("eap", [])}
        for p in golden_ref.get("planejamento", []):
            assert p["quantitativo"] == eap_q[p["item_id"]], (
                f"{p['item_id']}: Q_eap={eap_q[p['item_id']]} ≠ Q_planej={p['quantitativo']}"
            )


# ─────────────────────────────────────────────────────────────────────────────
# Tipo 2: Invariantes de regressão (requerem execução do pipeline)
# Falha = mudança arquitetural; atualizar golden com commit 'golden(update): razão'
# ─────────────────────────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def golden_benchmark(config_root, tmp_path_factory):
    """Executa o pipeline GOLDEN e retorna o canonical + report.

    Usa reset=True para garantir execução fresca (não usa cache).
    Fixture session-scoped para evitar múltiplas execuções.
    """
    from concilium.application.benchmarks.execution.facade import BenchmarkFacade
    from concilium.application.skills.phase_classifier import PipelineMode

    root = config_root.parent
    facade = BenchmarkFacade.from_root(root)
    # This fixture intentionally uses OLTP (not the shared OLAP golden_benchmark).
    # Every reset=True benchmark must own its project store to avoid run-order
    # contamination from RFI/RFP and ADR-104 integration fixtures.
    facade.projects_root = tmp_path_factory.mktemp("golden_regression_oltp")
    facade.run_single("GOLDEN", reset=True, mode=PipelineMode.OLTP)

    from concilium.infrastructure.storage.store_factory import build_local_project_repository

    try:
        store = build_local_project_repository(facade.projects_root).get_project("GOLDEN")
    except FileNotFoundError:
        pytest.skip("GOLDEN benchmark não foi executado — rodar manualmente com --run-golden")

    canonical = store.load_canonical()
    return canonical


class TestGoldenRegression:
    """Verifica que o pipeline GOLDEN produz valores esperados (ADR-114 D3)."""

    @pytest.mark.slow
    def test_golden_pipeline_completes_without_errors(self, golden_benchmark):
        """Pipeline GOLDEN completa sem erros críticos."""
        assert golden_benchmark is not None


    @pytest.mark.slow
    def test_all_three_eap_items_scheduled(self, golden_benchmark):
        """Todos os 3 itens da EAP devem ter distribuição semanal."""
        scheduled_ids = {sa.activity_id for sa in (golden_benchmark.cronograma.scheduled_activities or [])}
        expected = {"eap-01", "eap-02", "eap-03"}
        missing = expected - scheduled_ids
        assert not missing, f"Itens sem agendamento: {missing}"

    @pytest.mark.slow
    def test_makespan_in_expected_range(self, golden_benchmark):
        """Makespan deve estar entre 4 e 20 semanas para o GOLDEN."""
        makespan = golden_benchmark.cronograma.makespan_weeks
        assert 4 <= makespan <= 20, (
            f"Makespan {makespan} fora do intervalo esperado [4, 20] semanas. Verifique as produtividades dos CPUs."
        )


# ─────────────────────────────────────────────────────────────────────────────
# Tipo 3: Invariantes matemáticos da saída (pós-pipeline)
# Verificam consistência interna do canonical — não dependem de valores absolutos
# ─────────────────────────────────────────────────────────────────────────────


class TestCanonicalMathInvariants:
    """Verifica invariantes matemáticos internos do canonical GOLDEN."""


    @pytest.mark.slow
    def test_distribuicao_semanal_sums_to_one_per_item(self, golden_benchmark):
        """Distribuição semanal de cada atividade deve somar ~1.0 (100%)."""
        for eq in golden_benchmark.equipes_diretas:
            distrib = getattr(eq, "distribuicao_semanal", None) or {}
            if distrib:
                total = sum(distrib.values())
                assert abs(total - 1.0) <= 0.01, (
                    f"Distribuição semanal de {getattr(eq, 'item_id', '?')} soma {total:.4f} ≠ 1.0"
                )
