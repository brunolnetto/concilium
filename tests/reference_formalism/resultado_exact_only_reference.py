"""Independent oracle: the exact-only result and the not-evaluated legacy analytics (N12, #223).

Written from the N12 tables of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production
code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-resultado-exact-only/1"


class ResultadoError(ValueError):
    """Input outside the N12 contract."""


# N12.1/N12.2: the only keys a result keeps after reading.
RESULTADO_KEYS = frozenset({
    "financeiro_exato",
    "motivo_nao_avaliado",
    "validacoes",
    "metricas_realizadas_p11",
    "pricing_diagnostics",
    "pricing_gates",
    "markup_layers",
    "pricing_authority",
    "p20_financial_reconciliation",
    "catalog_envelope",
})

# N12.3: field -> (empty value, rebuild issue).
LEGACY_ANALYTICS: dict[str, tuple[Any, str]] = {
    "ponto_equilibrio": ([], "#227"),
    "bridge_analysis": (None, "#226"),
    "diagnostico_pe": (None, "#227"),
    "backtracking_pe": (None, "#227"),
}

# N12.3 rows whose rebuild has landed: the persisted legacy field is still dropped on
# read, but the analytic is derived on demand from the exact result (no block recorded).
REBUILT_ANALYTICS: dict[str, str] = {
    "memorial_calculo_bdi": "N14",
    "curva_abc_insumo": "N15",
    "s_curve": "N16",
    "cubo_analitico": "N18",
}

# N12.4: cube faces.
PHYSICAL_FACES = frozenset({"diesel_temporal", "recursos_ativos_tempo"})
# Every monetary face has been rebuilt (N15.4, N16.4, N18.4); none is left pending.
MONETARY_FACES: dict[str, str] = {}


def exact_state(pricing_diagnostics: dict[str, Any]) -> dict[str, Any]:
    """N12.1: (financeiro_exato, motivo_nao_avaliado) from the recorded P21 diagnostics."""
    if pricing_diagnostics.get("status") == "UNKNOWN":
        return {"financeiro_exato": "NAO_AVALIADO", "motivo_nao_avaliado": pricing_diagnostics.get("reason")}
    if pricing_diagnostics.get("operational_price"):
        return {"financeiro_exato": "AVALIADO", "motivo_nao_avaliado": None}
    raise ResultadoError("neither UNKNOWN nor an exact operational price")


def read_resultado(persisted: dict[str, Any]) -> dict[str, Any]:
    """N12.2: keys kept when a persisted result is read (legacy keys dropped, never converted)."""
    return {k: v for k, v in persisted.items() if k in RESULTADO_KEYS}


def read_analytic(field: str, persisted: Any) -> dict[str, Any]:
    """N12.3: a legacy analytic is read empty with its NOT_EVALUATED rebuild issue."""
    if field in REBUILT_ANALYTICS:
        _ = persisted  # the legacy value is dropped; the rebuilt analytic is never persisted
        return {"value": None, "status": "DERIVED_ON_DEMAND", "norm": REBUILT_ANALYTICS[field]}
    if field not in LEGACY_ANALYTICS:
        raise ResultadoError(f"not a legacy analytic: {field}")
    _ = persisted  # never read: whatever was persisted, no number survives
    empty, issue = LEGACY_ANALYTICS[field]
    return {"value": empty, "status": "NOT_EVALUATED", "rebuild_issue": issue}


# N12.4 faces whose rebuild has landed: evaluated per request from the exact result.
REBUILT_FACES: dict[str, str] = {
    "abc_curva": "N15",
    "s_curve_custo": "N16",
    "tempo_natureza": "N18",
    "tempo_componente": "N18",
    "categoria_componente": "N18",
    "atividade_componente": "N18",
}


def cube_face(face: str) -> dict[str, Any]:
    """N12.4: evaluation state of a cube projection face."""
    if face in PHYSICAL_FACES:
        return {"status": "AVALIADO"}
    if face in REBUILT_FACES:
        return {"status": "AVALIADO", "norm": REBUILT_FACES[face]}
    if face in MONETARY_FACES:
        return {"status": "NOT_EVALUATED", "rebuild_issue": MONETARY_FACES[face], "rows": [], "totais": None}
    raise ResultadoError(f"unsupported cube face: {face}")


def evaluate(case: dict[str, Any]) -> Any:
    kind = case["kind"]
    if kind == "exact_state":
        return exact_state(case["pricing_diagnostics"])
    if kind == "read_resultado":
        return read_resultado(case["persisted"])
    if kind == "read_analytic":
        return read_analytic(case["field"], case.get("persisted"))
    if kind == "cube_face":
        return cube_face(case["face"])
    raise ResultadoError(f"unknown case kind: {kind}")
