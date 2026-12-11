"""Skill 06 (_precificacao) — entrada física do planejamento (P23 N53).

O planejamento não carrega preço: item, CPU, quantitativo, ρ_i e β_i. O custo de
catálogo por item é só o envelope exato do P21 (N22).
"""

from __future__ import annotations

from typing import Any

from concilium.domain.models.canonical import Planejamento, ValidacaoItem

# N53.3: chaves de preço que um override de item não aplica mais.
_CHAVES_DE_PRECO = ("preco_unitario", "preco_unitario_com_bdi")


def _build_planejamento_entry(item: Any, produtividade_catalogo: float, beta_praticabilidade: float) -> Planejamento:
    return Planejamento(
        item_id=item.item_id,
        cpu_id=item.cpu_id,
        quantitativo=item.quantitativo,
        produtividade_catalogo=produtividade_catalogo,
        beta_praticabilidade=beta_praticabilidade,
    )


def _avisar_override_de_preco_ignorado(item_id: str, item_override: Any, validacoes: list) -> None:
    """N53.3: um override de preço do item é ignorado com aviso, nunca em silêncio."""
    if not isinstance(item_override, dict):
        return
    chaves = [k for k in _CHAVES_DE_PRECO if k in item_override]
    if not chaves:
        return
    validacoes.append(
        ValidacaoItem(
            codigo="VAL-PLAN-OVR-IGNORADO",
            status="AVISO",
            mensagem=(
                f"Item '{item_id}': override {', '.join(chaves)} ignorado; o planejamento não carrega preço "
                "(P23 N53). O custo de catálogo do item é o envelope exato do P21."
            ),
        )
    )


def _resolve_produtividade_catalogo(cpu: dict, prod_lookup: dict, validacoes: list) -> float:
    """N53.2: ρ_i = `producao_horaria` da produção referenciada; 0.0 quando não positiva."""
    prod_id = cpu.get("producao_id_ref")
    producao = prod_lookup.get(prod_id) if prod_id else None
    rho = float((producao or {}).get("producao_horaria") or 0.0)
    if rho > 0:
        return rho
    validacoes.append(
        ValidacaoItem(
            codigo="VAL-PLAN-PROD-HORARIO",
            status="AVISO",
            mensagem=(
                f"CPU '{cpu.get('codigo')}': producao '{prod_id}' tem producao_horaria=0; "
                "ρ_i não avaliado (0)."
            ),
        )
    )
    return 0.0


def _resolve_beta_praticabilidade(item_id: str, sched_por_item: dict | None) -> float:
    """ADR-172: β_i = média de η_p (praticabilidade: clima×calendário×jornada, já calculada
    por semana em `DistribuicaoSemanal.eta_p`, skill 04) ponderada por `num_equipes`, só sobre
    semanas ativas do cronograma já construído deste item.

    1.0 (sem correção) quando o item não tem cronograma associado ou não há semanas ativas —
    nunca um valor inventado (mesma filosofia do `causa_dominante`, ADR-162 D1).
    """
    sa = (sched_por_item or {}).get(item_id)
    dist = getattr(sa, "distribuicao_semanal", None) if sa else None
    if not dist:
        return 1.0
    peso_total = 0.0
    soma_ponderada = 0.0
    for d in dist.values():
        num_equipes = float(getattr(d, "num_equipes", 0.0) or 0.0)
        if num_equipes <= 0:
            continue
        eta_p = float(getattr(d, "eta_p", 1.0) or 0.0)
        soma_ponderada += eta_p * num_equipes
        peso_total += num_equipes
    if peso_total <= 0:
        return 1.0
    beta = soma_ponderada / peso_total
    return beta if beta > 0 else 1.0
