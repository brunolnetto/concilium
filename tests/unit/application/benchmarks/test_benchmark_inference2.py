"""Extended coverage tests for BenchmarkInferenceService.

Targets the scenarios specified in the task brief to push coverage from
~61% toward 80%+.  No I/O, no fixtures — pure unit tests.
"""

from __future__ import annotations

from concilium.application.benchmarks.inference import (
    BenchmarkInferencePack,
    BenchmarkInferenceService,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rule_ids(pack: BenchmarkInferencePack) -> list[str]:
    return [e.rule_id for e in pack.trace]


# ---------------------------------------------------------------------------
# derive(None) — baseline pack
# ---------------------------------------------------------------------------


def test_derive_none_returns_benchmark_mode_true() -> None:
    pack = BenchmarkInferenceService.derive(None)
    assert pack.benchmark_mode is True


def test_derive_none_skill_inputs_only_skill09() -> None:
    pack = BenchmarkInferenceService.derive(None)
    assert set(pack.skill_inputs.keys()) == {"09-relatorio-e-artefatos"}
    assert pack.skill_inputs["09-relatorio-e-artefatos"].get("benchmark_mode") is True


def test_derive_none_reference_projection_is_none() -> None:
    pack = BenchmarkInferenceService.derive(None)
    assert pack.reference_projection is None


def test_derive_none_has_two_trace_entries() -> None:
    pack = BenchmarkInferenceService.derive(None)
    assert len(pack.trace) == 2


def test_derive_none_trace_contains_inf_bench_001() -> None:
    pack = BenchmarkInferenceService.derive(None)
    assert "INF-BENCH-001" in _rule_ids(pack)


def test_derive_none_trace_contains_inf_bench_030_d2() -> None:
    pack = BenchmarkInferenceService.derive(None)
    assert "INF-BENCH-030-D2" in _rule_ids(pack)


# ---------------------------------------------------------------------------
# derive({}) — empty dict (non-dict guard falls through, reference extracted)
# ---------------------------------------------------------------------------


def test_derive_empty_dict_is_dict_so_extract_runs() -> None:
    """An empty dict is still a dict, so the extraction branch runs."""
    pack = BenchmarkInferenceService.derive({})
    # reference_projection should be None (nothing in the empty dict)
    assert pack.reference_projection is None


def test_derive_empty_dict_trace_has_030_d2() -> None:
    pack = BenchmarkInferenceService.derive({})
    assert "INF-BENCH-030-D2" in _rule_ids(pack)


def test_derive_non_dict_bypasses_extraction() -> None:
    """Passing a list (non-dict) should take the early-return path."""
    pack = BenchmarkInferenceService.derive("not-a-dict")  # type: ignore[arg-type]
    assert pack.reference_projection is None
    # Only INF-BENCH-001 present; INF-BENCH-030-D2 is NOT added
    assert "INF-BENCH-030-D2" not in _rule_ids(pack)
    assert len(pack.trace) == 1


# ---------------------------------------------------------------------------
# derive(ref) with resultado.benchmark_confronto_referencia — INF-BENCH-102
# ---------------------------------------------------------------------------


def _ref_with_confronto(
    custo_direto: float = 95.0,
    custo_indireto: float = 30.0,
    custo_total: float = 125.0,
    preco_venda: float = 140.0,
) -> dict:
    return {
        "resultado": {
            "benchmark_confronto_referencia": {
                "custo_direto": custo_direto,
                "custo_indireto": custo_indireto,
                "custo_total": custo_total,
                "preco_venda": preco_venda,
            }
        }
    }


def test_derive_confronto_inf_bench_102_in_trace() -> None:
    pack = BenchmarkInferenceService.derive(_ref_with_confronto())
    assert "INF-BENCH-102" in _rule_ids(pack)


def test_derive_confronto_reference_projection_not_none() -> None:
    pack = BenchmarkInferenceService.derive(_ref_with_confronto())
    assert isinstance(pack.reference_projection, dict)


def test_derive_confronto_benchmark_reference_projection_in_skill09() -> None:
    pack = BenchmarkInferenceService.derive(_ref_with_confronto())
    skill09 = pack.skill_inputs.get("09-relatorio-e-artefatos", {})
    assert "benchmark_reference_projection" in skill09
    assert isinstance(skill09["benchmark_reference_projection"], dict)


def test_derive_confronto_custo_direto_not_overridden_without_planejamento() -> None:
    """Without planejamento_detalhado, custo_direto comes straight from confronto."""
    pack = BenchmarkInferenceService.derive(_ref_with_confronto(custo_direto=95.0))
    assert pack.reference_projection["custo_direto"] == 95.0


def test_derive_confronto_preco_venda_preserved() -> None:
    pack = BenchmarkInferenceService.derive(_ref_with_confronto(preco_venda=200.0))
    assert pack.reference_projection["preco_venda"] == 200.0


# ---------------------------------------------------------------------------
# derive(ref) with resultado.canonical — INF-BENCH-103
# ---------------------------------------------------------------------------


def _ref_with_canonical(
    direto_equipes: float = 80.0,
    total_custo: float = 110.0,
    total_com_bdi: float = 130.0,
    indireto_salarios: float = 20.0,
    indireto_equipamentos: float = 10.0,
) -> dict:
    return {
        "resultado": {
            "canonical": {
                "custo": {
                    "direto_equipes": direto_equipes,
                    "total": total_custo,
                    "indireto_salarios": indireto_salarios,
                    "indireto_equipamentos": indireto_equipamentos,
                },
                "venda": {
                    "total_com_bdi": total_com_bdi,
                },
            }
        }
    }


# ---------------------------------------------------------------------------
# _sum_planejamento_subtotal
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# _sum_indireto
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# apply_to_skill_inputs
# ---------------------------------------------------------------------------


def test_apply_to_skill_inputs_does_not_mutate_original() -> None:
    pack = BenchmarkInferenceService.derive(_ref_with_confronto())
    original = {"09-relatorio-e-artefatos": {"existing_key": "existing_value"}}
    original_copy = {"09-relatorio-e-artefatos": {"existing_key": "existing_value"}}
    BenchmarkInferenceService.apply_to_skill_inputs(original, pack)
    assert original == original_copy


def test_apply_to_skill_inputs_merges_pack_into_existing() -> None:
    pack = BenchmarkInferenceService.derive(_ref_with_confronto())
    base = {"09-relatorio-e-artefatos": {"my_flag": True}}
    merged = BenchmarkInferenceService.apply_to_skill_inputs(base, pack)
    skill09 = merged["09-relatorio-e-artefatos"]
    assert skill09["my_flag"] is True
    assert skill09.get("benchmark_mode") is True


def test_apply_to_skill_inputs_creates_skill_key_when_absent() -> None:
    """When the pack introduces a skill key not in base, it is created."""
    pack = BenchmarkInferenceService.derive(None)
    merged = BenchmarkInferenceService.apply_to_skill_inputs({}, pack)
    assert "09-relatorio-e-artefatos" in merged
    assert merged["09-relatorio-e-artefatos"]["benchmark_mode"] is True


def test_apply_to_skill_inputs_empty_pack_returns_copy() -> None:
    from concilium.application.benchmarks.inference import BenchmarkInferencePack

    empty_pack = BenchmarkInferencePack(benchmark_mode=True, skill_inputs={})
    base = {"some-skill": {"x": 1}}
    merged = BenchmarkInferenceService.apply_to_skill_inputs(base, empty_pack)
    assert merged == base
    assert merged is not base  # deep copy


# ---------------------------------------------------------------------------
# _derive_bdi_indireto_efetivo — edge cases returning None
# ---------------------------------------------------------------------------


