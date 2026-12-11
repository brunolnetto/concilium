from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any


@dataclass
class BenchmarkInferenceTraceEntry:
    field: str
    source_path: str
    rule_id: str
    fallback_applied: bool = False


@dataclass
class BenchmarkInferencePack:
    benchmark_mode: bool
    benchmark_inference_policy_version: str = "v2"
    skill_inputs: dict[str, dict[str, Any]] = field(default_factory=dict)
    reference_projection: dict[str, Any] | None = None
    trace: list[BenchmarkInferenceTraceEntry] = field(default_factory=list)


class BenchmarkInferenceService:
    @staticmethod
    def derive(reference: dict[str, Any] | None) -> BenchmarkInferencePack:
        # NEP-030: injeção mínima honesta.
        # benchmark_mode=True injetado APENAS no skill-09 (relatório de comparação).
        # Skill-09: ativa confronto com referência e suprime seções de produção pura.
        # Skill-08 (consolidação financeira): executa em modo de produção normal —
        #   usa bdi_rates.get("indireto") do perfil, como em produção. Injetar
        #   benchmark_mode aqui era circular e causava divergências no consolidado.
        # Skill-06: executa em modo de produção normal — sem fork de comportamento.
        # bdi_indireto_efetivo NÃO é mais injetado (era circular: garantia que o resultado
        # fechasse com a referência independente da qualidade do algoritmo).
        pack = BenchmarkInferencePack(
            benchmark_mode=True,
            skill_inputs={
                "09-relatorio-e-artefatos": {"benchmark_mode": True},
            },
            reference_projection=None,
            trace=[
                BenchmarkInferenceTraceEntry(
                    field="benchmark_mode",
                    source_path="policy.default — NEP-030: skill-09 only",
                    rule_id="INF-BENCH-001",
                )
            ],
        )

        if reference is not None and not isinstance(reference, dict):
            return pack

        # NEP-030 D2: _derive_bdi_indireto_efetivo removida da cadeia de injeção.
        # Era um resíduo circular: (venda_ref - Σ com_bdi) / custo_indir - 1.
        # Skill-08 agora usa bdi_rates.get("indireto") do perfil, como em produção.
        pack.trace.append(
            BenchmarkInferenceTraceEntry(
                field="bdi_indireto_efetivo",
                source_path="NEP-030: removed — skill-08 uses profile rate",
                rule_id="INF-BENCH-030-D2",
            )
        )

        if reference is None:
            return pack

        ref_proj, ref_trace = BenchmarkInferenceService._extract_reference_projection(reference)
        pack.reference_projection = ref_proj
        pack.trace.extend(ref_trace)
        if isinstance(ref_proj, dict):
            # reference_projection: apenas para comparação final em skill-09.
            # Nenhum campo é usado em cálculos de skills 06/08.
            pack.skill_inputs.setdefault("09-relatorio-e-artefatos", {})["benchmark_reference_projection"] = ref_proj

        return pack

    @staticmethod
    def apply_to_skill_inputs(
        skill_inputs: dict[str, dict[str, Any]],
        pack: BenchmarkInferencePack,
    ) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = deepcopy(skill_inputs)
        for skill_id, additions in (pack.skill_inputs or {}).items():
            cur = out.get(skill_id)
            if not isinstance(cur, dict):
                cur = {}
            cur.update(additions)
            out[skill_id] = cur
        return out

    @staticmethod
    def _extract_reference_projection(
        ref: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, list[BenchmarkInferenceTraceEntry]]:
        """Os quatro totais do orçamento externo (`resultado.benchmark_confronto_referencia`).

        #234 (P23 N51, D3/D7): é a única fonte. A soma de subtotais do planejamento em float
        (INF-BENCH-101) e o snapshot `resultado.canonical` (INF-BENCH-103) saíram com o dinheiro
        da referência; sem os totais não há projeção.
        """
        raw_resultado = ref.get("resultado")
        resultado = raw_resultado if isinstance(raw_resultado, dict) else {}
        confronto_ref = resultado.get("benchmark_confronto_referencia")
        if not isinstance(confronto_ref, dict):
            return None, []
        out = {key: confronto_ref.get(key) for key in ("custo_direto", "custo_indireto", "custo_total", "preco_venda")}
        entry = BenchmarkInferenceTraceEntry(
            field="reference_projection",
            source_path="resultado.benchmark_confronto_referencia",
            rule_id="INF-BENCH-102",
        )
        return out, [entry]
