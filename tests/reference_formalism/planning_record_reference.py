"""Independent oracle for P23 N53 (#234): the physical planning record, no float catalog price.

Written from the clause text only; stdlib only, nothing imported from ``concilium``.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-planning-record/1"
FIELDS = ("item_id", "cpu_id", "quantitativo", "produtividade_catalogo", "beta_praticabilidade")
DROPPED = frozenset(
    {"preco_unitario", "subtotal", "precificacao_via_fallback_composicao", "bdi", "preco_unitario_com_bdi"}
)
PRICE_OVERRIDE_KEYS = ("preco_unitario", "preco_unitario_com_bdi")
SYNTHETIC_PRODUCTION = "CPU-TERRA-ATI-003-PROD-001"
REPORT_ROW_KEYS = ("item_id", "cpu_id", "descricao", "unidade", "quantitativo")


class PlanningRecordError(ValueError):
    """Input outside the N53 contract."""


def read(persisted: dict[str, Any]) -> dict[str, Any]:
    """N53.1: a persisted planning record without the dropped keys; nothing converted."""
    return {k: v for k, v in persisted.items() if k not in DROPPED}


def _beta(weeks: list[list[float]] | None) -> float:
    active = [(n, eta) for n, eta in (weeks or []) if n > 0]
    weight = sum(n for n, _ in active)
    if weight <= 0:
        return 1.0
    beta = sum(n * eta for n, eta in active) / weight
    return beta if beta > 0 else 1.0


def plan_item(case: dict[str, Any]) -> dict[str, Any]:
    """N53.2/N53.3 for one EAP item: the entry (or None) and the validation codes in order."""
    item = case["item"]
    codes: list[str] = []
    override = (case.get("overrides") or {}).get(item["item_id"])
    if isinstance(override, dict) and any(k in override for k in PRICE_OVERRIDE_KEYS):
        codes.append("VAL-PLAN-OVR-IGNORADO")
    cpu = case["cpus"].get(item["cpu_id"])
    if cpu is None:
        if not item["cpu_id"].startswith("CPU-"):
            return {"entry": None, "codes": [*codes, "VAL-EAP-01"]}
        cpu = {"producao_id_ref": SYNTHETIC_PRODUCTION}
        codes.append("VAL-CPU-SINTETICO")
    ref = cpu.get("producao_id_ref")
    if not ref:
        return {"entry": None, "codes": [*codes, "VAL-PLAN-PROD-REF-01"]}
    production = case["productions"].get(ref)
    if production is None:
        return {"entry": None, "codes": [*codes, "VAL-PLAN-PROD-REF-02"]}
    rate = production.get("producao_horaria")
    if rate is None:
        rate = production.get("valor_horario")
    rho = float(rate or 0)
    if rho <= 0:
        rho = 0.0
        codes.append("VAL-PLAN-PROD-HORARIO")
    beta = _beta(case.get("weeks")) if rho > 0 else 1.0
    entry = {"item_id": item["item_id"], "cpu_id": item["cpu_id"], "quantitativo": item["quantitativo"],
             "produtividade_catalogo": rho, "beta_praticabilidade": beta}
    return {"entry": entry, "codes": codes}


def report_row(case: dict[str, Any]) -> dict[str, Any]:
    """N53.5: the Skill 09 PLANEJAMENTO row is physical."""
    record, eap = case["record"], case["eap"]
    return {"item_id": record["item_id"], "cpu_id": record["cpu_id"], "descricao": eap["descricao"],
            "unidade": eap["unidade"], "quantitativo": record["quantitativo"]}


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "read_record":
        return read(case["persisted"])
    if kind == "plan_item":
        return plan_item(case)
    if kind == "report_row":
        return report_row(case)
    raise PlanningRecordError(f"unknown case kind {kind!r}")
