"""Skill 06 (_precificacao) — Planejamento e BDI.

Validações de encargos e overrides de preço de catálogo (só sem BDI, #223).
"""

from __future__ import annotations

from typing import Any

from concilium.domain.models.canonical import (
    ValidacaoItem,
)


def _validate_encargos_separacao(
    cpu_codigo: str,
    cpu: dict,
    insumo_lookup: dict,
    validacoes: list,
) -> None:
    """NEP-031 L5: valida separação entre encargos trabalhistas (α) e BDI de MO.

    Arquitetura correta (dois mecanismos complementares sem sobreposição):
      α (skill-05): converte salário mensal em custo real do trabalhador para a empresa
                    (INSS, FGTS, férias, 13°, SESI, SENAI, etc.)
                    Fórmula: custo_unit = salario × (1 + α)
                    Valores: α_CLT ≈ 1.777, α_mensalista ≈ 1.060, α_PJ ≈ 0.06

      BDI_MO (skill-06): markup do serviço sobre o custo direto de MO
                         (administração central, seguros, risco, lucro, tributos)
                         Fórmula: preco_venda = custo_direto × (1 + BDI_MO)

    RISCO de dupla contagem: se um insumo de MO em composicao_itens tem
    preco_unitario já incluindo encargos (ex: R$/h "all-in" de prestador),
    e o mesmo insumo é processado com BDI_MO pelo skill-06 E também pelo
    skill-05 com α → o custo da mão de obra seria contabilizado duas vezes.

    Heurística de detecção: insumo em composicao_itens com categoria_custo=MAO_OBRA
    e preco_unitario > limiar de salário típico + encargos CLT sugere que encargos
    já estão embutidos (limiar: R$100/h → ~R$16.000/mês para 160h mensais).
    """
    _LIMIAR_PU_MO_H = 100.0  # R$/h — acima disso, encargos provavelmente já incluídos
    for ci in cpu.get("composicao_itens") or []:
        cat = (ci.get("categoria_custo") or "").upper()
        if cat not in {"MAO_OBRA", "MO", "MAO DE OBRA", "MÃO_OBRA"}:
            continue
        iid = ci.get("insumo_id", "")
        ins = insumo_lookup.get(iid)
        if ins is None:
            continue
        preco = float(ins.get("preco_unitario", 0.0) or 0.0)
        unidade = (ins.get("unidade") or "").lower()
        if unidade == "h" and preco > _LIMIAR_PU_MO_H:
            validacoes.append(
                ValidacaoItem(
                    codigo="VAL-PLAN-ENCARGOS-DUPLA",
                    status="AVISO",
                    mensagem=(
                        f"CPU '{cpu_codigo}': insumo '{iid}' tem categoria_custo=MAO_OBRA "
                        f"e preco_unitario={preco:.2f} R$/h (> {_LIMIAR_PU_MO_H} R$/h). "
                        "Possível inclusão de encargos no preço unitário — verifique se "
                        "alpha (encargos trabalhistas de skill-05) não será aplicado em duplicata. "
                        "Se o preço já inclui encargos, defina atributos_especificos.custo_com_encargos "
                        "no insumo para evitar dupla contagem."
                    ),
                )
            )


def _apply_sem_bdi_override(item_id: str, item_override: Any, preco_cat: dict, validacoes: list) -> None:
    override_sem = item_override.get("preco_unitario") if isinstance(item_override, dict) else None
    if not isinstance(override_sem, dict):
        return
    for cat in ("material", "diesel", "mao_obra", "equipamentos"):
        if cat in override_sem:
            try:
                preco_cat[cat] = float(override_sem[cat])
            except Exception:
                pass
    validacoes.append(
        ValidacaoItem(
            codigo="VAL-PLAN-OVR-ITEM",
            status="INFO",
            mensagem=f"Item '{item_id}': preço unitário sem BDI calibrado por referência.",
        )
    )


def _recusar_override_com_bdi(item_id: str, item_override: Any, validacoes: list) -> None:
    """#223 fatia C: preço de catálogo é só sem BDI. Um override ``preco_unitario_com_bdi``
    é recusado (ERRO) — nunca aplicado nem ignorado em silêncio. O BDI entra só no preço
    exato do P21, pelas camadas de markup declaradas."""
    if isinstance(item_override, dict) and "preco_unitario_com_bdi" in item_override:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-PLAN-OVR-COM-BDI-RECUSADO",
                status="ERRO",
                mensagem=(
                    f"Item '{item_id}': planejamento_item_overrides.preco_unitario_com_bdi não é aceito — "
                    "preços de catálogo são só sem BDI; declare o BDI nas camadas de markup do preço exato "
                    "(P21) e, se preciso, calibre preco_unitario (sem BDI)."
                ),
            )
        )
