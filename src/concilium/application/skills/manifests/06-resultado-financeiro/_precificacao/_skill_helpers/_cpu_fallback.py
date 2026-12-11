"""Skill 06 (_precificacao) — registro físico do planejamento.

Resolução de CPU (com CPU sintética) e da produção referenciada.
"""

from __future__ import annotations

from typing import Any

from concilium.domain.models.canonical import (
    ValidacaoItem,
)

from ._cpu_helpers import _create_synthetic_cpu  # ty: ignore[import-not-found]


def _resolve_cpu_com_fallback(item: Any, cpu_lookup: dict, validacoes: list, erros_eap: list) -> dict | None:
    """Resolve o CPU do item, criando um CPU sintético quando não encontrado no catálogo.

    ADR-108: Fallback para CPUs sintetizados não encontrados no catálogo — cria CPU
    sintético com composição padrão para permitir pipeline continuar.
    """
    cpu = cpu_lookup.get(item.cpu_id)
    if cpu is not None:
        return cpu

    if not item.cpu_id.startswith("CPU-"):
        erros_eap.append(item.cpu_id)
        return None

    cpu = _create_synthetic_cpu(item.cpu_id, validacoes)
    if not cpu:
        erros_eap.append(item.cpu_id)
        return None

    validacoes.append(
        ValidacaoItem(
            codigo="VAL-CPU-SINTETICO",
            status="AVISO",
            mensagem=(
                f"CPU '{item.cpu_id}' não encontrado em catálogo. Usando CPU sintético com producao_id_ref padrão."
            ),
        )
    )
    return cpu


def _validar_producao_id_ref(cpu: dict, prod_lookup: dict, validacoes: list) -> bool:
    """Valida que o CPU tem producao_id_ref e que ela existe em prod_lookup."""
    prod_id_ref = cpu.get("producao_id_ref")
    if not prod_id_ref:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-PLAN-PROD-REF-01", status="ERRO", mensagem=f"CPU '{cpu.get('codigo')}' sem producao_id_ref."
            )
        )
        return False
    if prod_lookup.get(prod_id_ref) is None:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-PLAN-PROD-REF-02",
                status="ERRO",
                mensagem=f"CPU '{cpu.get('codigo')}' referencia producao_id_ref inexistente: {prod_id_ref}.",
            )
        )
        return False
    return True

