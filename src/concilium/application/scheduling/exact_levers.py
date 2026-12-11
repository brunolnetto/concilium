"""Ranked exact levers over the counterfactual evaluator (P23 N31, #263).

A fixed, small candidate set (N31.1) is generated from the version's journey terms; the
identity is re-run once and each candidate is evaluated by N30. Evaluated candidates are
ranked gates-PASS first, then by the exact cost delta, then by candidate order; the
recommendation is the first one that meets the N29.2 target (gates PASS and a cost cut).
No candidate touches the catalog, BDI or markup layers (N27, N29.1). The engine is on demand:
each candidate costs one 04 → 06 re-run, so the run's documents only point to it (N31.5).

``candidatos`` and ``ranking_from`` are the pure part, checked against the independent
oracle's vector; ``evaluate_levers`` drives the re-runs.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from fractions import Fraction
from typing import Any

from concilium.application.scheduling.exact_counterfactual import (
    AVALIADO,
    FAIXAS_JORNADA,
    NOT_EVALUATED,
    Reexecucao,
    avaliar_alavanca,
    motivos_da_identidade,
    reexecutar_identidade,
)

SCHEMA = "concilium.p23.levers.v1"
DESLOCAMENTOS_DIAS = (28, -28, 56, -56, 91, -91)
MOTIVOS_SEM_RECOMENDACAO = {
    "SEM_REDUCAO_COM_GATES": "Há candidatos com gates P21 PASS, mas nenhum reduz o custo exato.",
    "GATES_NAO_ATENDIDOS": "Nenhum candidato passa nos gates P21.",
    "SEM_CANDIDATO_AVALIADO": "Nenhum candidato foi avaliado.",
}


def candidatos(projeto: Mapping[str, Any]) -> list[dict[str, Any]]:
    """N31.1: the fixed candidate list for the version's terms, in order."""
    h, d = projeto["horas_dia"], projeto["dias_semana"]
    saida: list[dict[str, Any]] = []
    for nome, valor in (("horas_dia", h + 1), ("horas_dia", h - 1), ("dias_semana", d + 1), ("dias_semana", d - 1)):
        minimo, maximo = FAIXAS_JORNADA[nome]
        if minimo <= valor <= maximo:
            saida.append({"tipo": "jornada", "parametros": {nome: valor}})
    saida += [{"tipo": "inicio", "parametros": {"deslocamento_dias": n}} for n in DESLOCAMENTOS_DIAS]
    return saida


def ranking_from(case: Mapping[str, Any]) -> dict[str, Any]:
    """N31.2–N31.3 over the N30 ``resultados`` of the candidates of ``case['projeto']``."""
    identidade = case["identidade"]
    if identidade["status"] != AVALIADO:
        return {"schema": SCHEMA, "status": NOT_EVALUATED, "motivos": list(identidade["motivos"])}
    avaliados: list[dict[str, Any]] = []
    nao_avaliados: list[dict[str, Any]] = []
    base = None
    for ordem, (alavanca, resultado) in enumerate(zip(candidatos(case["projeto"]), case["resultados"], strict=True)):
        if resultado["status"] != AVALIADO:
            nao_avaliados.append({"ordem": ordem, "alavanca": alavanca, "motivos": resultado["motivos"]})
            continue
        base = base or resultado["base"]
        avaliados.append({
            "ordem": ordem,
            "alavanca": resultado["alavanca"],
            "deltas": resultado["deltas"],
            "gates": resultado["cenario"]["gates"],
            "meta": resultado["meta"],
        })
    avaliados.sort(key=lambda c: (c["gates"] != "PASS", Fraction(c["deltas"]["custo"]), c["ordem"]))
    recomendada = next((c for c in avaliados if c["meta"]["atende_alvo"]), None)
    motivo = None
    if recomendada is None:
        if not avaliados:
            motivo = "SEM_CANDIDATO_AVALIADO"
        elif any(c["gates"] == "PASS" for c in avaliados):
            motivo = "SEM_REDUCAO_COM_GATES"
        else:
            motivo = "GATES_NAO_ATENDIDOS"
    return {
        "schema": SCHEMA,
        "status": AVALIADO,
        "base": base,
        "candidatos": avaliados,
        "nao_avaliados": nao_avaliados,
        "recomendada": recomendada,
        "motivo_sem_recomendacao": motivo,
    }


def evaluate_levers(canonical: Any, rerun: Callable[[Any], Reexecucao]) -> dict[str, Any]:
    """N31 over the persisted ``canonical``: one identity re-run, one scenario per candidate."""
    identidade = reexecutar_identidade(canonical, rerun)
    if not identidade.avaliavel:
        return ranking_from({
            "projeto": identidade.projeto,
            "identidade": {"status": NOT_EVALUATED, "motivos": motivos_da_identidade(canonical, identidade)},
            "resultados": [],
        })
    resultados: Sequence[dict[str, Any]] = [
        avaliar_alavanca(canonical, alavanca, identidade, rerun) for alavanca in candidatos(identidade.projeto)
    ]
    return ranking_from({
        "projeto": identidade.projeto,
        "identidade": {"status": AVALIADO, "motivos": []},
        "resultados": list(resultados),
    })
