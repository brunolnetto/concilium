"""Private helpers for spec_loader — Part B (eei/ea functions)."""

from __future__ import annotations

import re
import unicodedata
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


def _eei_normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return value.strip()


def _eei_normalize_unit(value: str) -> str:
    normalized = _eei_normalize_text(value).replace(" ", "")
    normalized = normalized.replace("metros", "m").replace("metro", "m")
    normalized = normalized.replace("quadrados", "2").replace("quadrado", "2")
    normalized = normalized.replace("cubicos", "3").replace("cubico", "3")
    return normalized


def _eei_unit_score_delta(item_unit: str, cpu_unit: str) -> float:
    if not item_unit or not cpu_unit:
        return 0.0
    return 0.35 if item_unit == cpu_unit else -0.25


def _eei_keyword_boost(item_desc: str, cpu_desc: str) -> float:
    bonus = 0.0
    if "dmt" in item_desc and "dmt" in cpu_desc:
        bonus += 0.25
    if "regulariz" in item_desc and "subleito" in item_desc and "subleito" in cpu_desc:
        bonus += 0.2
    return bonus


def _eei_score_cpu_match(
    item_desc: str,
    item_unit: str,
    item_tokens: set,
    cpu_desc: str,
    cpu_unit: str,
):
    cpu_tokens = set(cpu_desc.split())
    common = len(item_tokens & cpu_tokens)
    if common == 0:
        return None
    score = common / max(1, len(item_tokens))
    score += _eei_unit_score_delta(item_unit, cpu_unit)
    score += _eei_keyword_boost(item_desc, cpu_desc)
    return score


def _eei_best_cpu_in_catalog(
    item_desc: str,
    item_unit: str,
    item_tokens: set,
    cpus: list,
):
    best_cpu, best_score = None, -1.0
    for cpu in cpus:
        cpu_codigo = cpu.get("codigo")
        cpu_desc = _eei_normalize_text(str(cpu.get("descricao", "")))
        if not cpu_codigo or not cpu_desc:
            continue
        cpu_unit = _eei_normalize_unit(str(cpu.get("unidade", "")))
        score = _eei_score_cpu_match(item_desc, item_unit, item_tokens, cpu_desc, cpu_unit)
        if score is not None and score > best_score:
            best_score, best_cpu = score, cpu_codigo
    return best_cpu if best_score >= 0.45 else None


def _eei_find_best_match(item: dict, cpus: list, cpu_by_codigo: dict) -> None:
    cpu_id = item.get("cpu_id")
    if cpu_id and cpu_id in cpu_by_codigo:
        return
    item_desc = _eei_normalize_text(str(item.get("descricao", "")))
    item_unit = _eei_normalize_unit(str(item.get("unidade", "")))
    if not item_desc:
        return
    item_tokens = set(item_desc.split())
    best = _eei_best_cpu_in_catalog(item_desc, item_unit, item_tokens, cpus)
    if best:
        item["cpu_id"] = best


def _ea_normalize_itens_eap(itens_eap: list) -> list[dict]:
    """Normaliza itens de itens_eap para formato canonico de EAP."""
    normalized: list = []
    for i, item in enumerate(itens_eap, start=1):
        if not isinstance(item, dict):
            continue
        item_id = item.get("item_id")
        cpu_id = item.get("cpu_id")
        desc = item.get("descricao")
        unidade = item.get("unidade")
        quantitativo = item.get("quantitativo")
        if not all([item_id, cpu_id, desc, unidade, quantitativo]):
            continue
        ordem_raw = item.get("ordem")
        ordem = int(ordem_raw) if isinstance(ordem_raw, (int, float)) else i
        normalized.append(
            {
                "item_id": str(item_id),
                "ordem": ordem,
                "cpu_id": str(cpu_id),
                "descricao": str(desc),
                "unidade": str(unidade),
                "quantitativo": float(quantitativo),
            }
        )
    return normalized

