"""Skill 05 — Equipes e Alocação (helpers A, parte extraída de _dimensionamento_equipe.py)."""

from __future__ import annotations

import unicodedata

from concilium.domain.models.canonical import (
    EquipamentoEquipeDireta,
    ValidacaoItem,
)


class _RepoCtx:
    """Contexto para lookups rápidos durante dimensionamento."""

    def __init__(self, repo, jurisdicao_id, overrides, data_base):
        self.repo = repo
        self.jurisdicao_id = jurisdicao_id
        self.overrides = overrides or {}
        self.data_base = data_base


def _getfloat_d(d: dict, key: str) -> float:
    return float(d.get(key) or 0.0)


def _getlist_d(d: dict, key: str) -> list:
    return d.get(key) or []


def _resolve_preco(ctx: _RepoCtx, codigo: str, fallback: float = 0.0) -> float:
    preco, _fonte = ctx.repo.resolver_preco(
        codigo,
        jurisdicao_id=ctx.jurisdicao_id,
        overrides=ctx.overrides,
        data_referencia=ctx.data_base,
    )
    return float(preco or fallback)


def _comp_is_empty(comp: dict) -> bool:
    """Returns True if comp has no funcoes and no equipamentos."""
    return not comp.get("funcoes") and not comp.get("equipamentos")


def _cpu_comp_is_valid(cpu_comp) -> bool:
    """Returns True if cpu_comp is a non-empty dict with funcoes or equipamentos."""
    return bool(cpu_comp and isinstance(cpu_comp, dict) and (cpu_comp.get("funcoes") or cpu_comp.get("equipamentos")))


def _fallback_cpu_comp(comp: dict, cpu: dict, prod_id_ref, validacoes: list) -> dict:
    """Aplica fallback legado ADR-053: lê composição direto do CPU se produtividade vazia."""
    if not isinstance(comp, dict) or _comp_is_empty(comp):
        cpu_comp = cpu.get("composicao_padrao_equipe")
        if _cpu_comp_is_valid(cpu_comp) and isinstance(cpu_comp, dict):
            validacoes.append(
                ValidacaoItem(
                    codigo="VAL-EQUIP-LEGADO-053",
                    status="AVISO",
                    mensagem=(
                        f"CPU '{cpu.get('codigo', '?')}': composicao_padrao_equipe lida diretamente do CPU "
                        f"(legado ADR-053). Migre o catálogo para Produtividade via producao_id_ref."
                    ),
                )
            )
            comp = cpu_comp
    if not isinstance(comp, dict):
        comp = {}
    return comp


def _consumo_from_decomposicao(decomposicao: dict, preco_diesel: float) -> float:
    """Deriva consumo L/h a partir da decomposição de custo do equipamento."""
    custo_diesel_h = float(decomposicao.get("custo_diesel_h", 0.0) or 0.0)
    if custo_diesel_h > 0 and preco_diesel > 0:
        return custo_diesel_h / preco_diesel
    return 0.0


def _to_positive_float_or_none(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f > 0.0 else None


def _normalize_text_key(txt: str) -> str:
    base = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join("".join(ch if ch.isalnum() else " " for ch in base).lower().split())


def _score_desc_overlap(desc_key: str, desc_i: str) -> float:
    """Pontua a sobreposição textual entre a descrição buscada e a do insumo candidato."""
    if not (desc_key and desc_i):
        return 0.0
    if desc_i == desc_key:
        return 40.0
    a = set(desc_key.split())
    b = set(desc_i.split())
    inter = len(a & b)
    union = len(a | b) or 1
    return 25.0 * (inter / union)


def _score_alias_candidate(ins: dict, equip_id: str, desc_key: str) -> tuple[float, dict] | None:
    """Pontua um insumo candidato a alias; retorna None se não elegível (não-equipamento ou sem consumo)."""
    if str(ins.get("tipo") or "").upper() != "EQUIPAMENTO":
        return None
    attrs = ins.get("atributos_especificos") or {}
    consumo = _to_positive_float_or_none(attrs.get("consumo_litros_hora"))
    if consumo is None:
        return None

    score = 0.0
    cod_plan = str(attrs.get("codigo_planilha") or "").upper().strip()
    if cod_plan and cod_plan == str(equip_id or "").upper().strip():
        score += 50.0
    desc_i = _normalize_text_key(ins.get("descricao") or "")
    score += _score_desc_overlap(desc_key, desc_i)
    return score, attrs


def _best_alias_equip_attrs(ctx: _RepoCtx, equip_id: str, descricao: str) -> dict:
    """Busca atributos de consumo em aliases quando o código principal está incompleto."""
    try:
        insumos_all = list(getattr(ctx.repo, "_insumos", {}).values())
    except Exception:
        return {}

    desc_key = _normalize_text_key(descricao)
    best_score = -1.0
    best_attrs: dict = {}
    for ins in insumos_all:
        result = _score_alias_candidate(ins, equip_id, desc_key)
        if result is None:
            continue
        score, attrs = result
        if score > best_score:
            best_score = score
            best_attrs = attrs
    return best_attrs if best_score >= 35.0 else {}


def _resolve_consumo_equip(atrib: dict, consumo_override_proj, consumo_override_cpu, preco_diesel: float) -> tuple:
    """Resolve consumo de combustível e código de validação (ADR-030 D1)."""
    consumo_insumo = _to_positive_float_or_none(atrib.get("consumo_litros_hora")) or 0.0
    decomposicao = atrib.get("decomposicao_equip") or {}
    consumo_decomposicao = _consumo_from_decomposicao(decomposicao, preco_diesel) if decomposicao else 0.0
    if consumo_override_proj is not None:
        # None = "sem override"; 0.0 = "sem combustível neste contexto" (override explícito)
        return float(consumo_override_proj), "VAL-EQUIP-COMB-01"
    if _to_positive_float_or_none(consumo_override_cpu) is not None:
        return consumo_override_cpu, "VAL-EQUIP-COMB-01"
    if consumo_insumo > 0:
        return consumo_insumo, "VAL-EQUIP-COMB-02"
    if consumo_decomposicao > 0:
        return consumo_decomposicao, "VAL-EQUIP-COMB-04"
    return 0.0, "VAL-EQUIP-COMB-03"


def _resolve_tipo_combustivel(atrib: dict, tipo_combustivel_override, consumo: float) -> str:
    """Resolve o rótulo do tipo de combustível, com fallback 'Diesel S10' quando há consumo."""
    tipo_comb = str(
        tipo_combustivel_override or atrib.get("tipo_combustivel") or atrib.get("combustivel") or ""
    ).strip()
    if not tipo_comb and (consumo and consumo > 0):
        tipo_comb = "Diesel S10"
    return tipo_comb


def _construir_equipamento(
    insumo: dict,
    num_unidades: float,
    preco_diesel: float,
    consumo_override_proj=None,
    consumo_override_cpu=None,
    tipo_combustivel_override=None,
) -> tuple[EquipamentoEquipeDireta, str]:
    """Equipamento físico da equipe: unidades, consumo L/h e combustível (P23 N49).

    #234: o aluguel, a manutenção e o diesel em R$ saíram; o equipamento não carrega dinheiro.
    """
    atrib = insumo.get("atributos_especificos") or {}
    consumo, val_code = _resolve_consumo_equip(atrib, consumo_override_proj, consumo_override_cpu, preco_diesel)
    tipo_comb = _resolve_tipo_combustivel(atrib, tipo_combustivel_override, consumo)
    return (
        EquipamentoEquipeDireta(
            equip_id=insumo["codigo"],
            descricao=insumo["descricao"],
            num_unidades=max(1, round(float(num_unidades))),
            consumo_litros_hora=consumo if consumo > 0 else None,
            tipo_combustivel=tipo_comb or None,
        ),
        val_code,
    )


def _validar_comp_vazia(comp: dict, cpu: dict, prod_id_ref, validacoes: list) -> None:
    """Adiciona aviso se composição permanece vazia após todos os fallbacks."""
    if not comp.get("funcoes") and not comp.get("equipamentos"):
        if prod_id_ref:
            validacoes.append(
                ValidacaoItem(
                    codigo="VAL-EQUIP-DADOS-01",
                    status="AVISO",
                    mensagem=f"CPU '{cpu['codigo']}' com producao_id_ref='{prod_id_ref}' sem composicao_padrao_equipe na produtividade.",  # noqa: E501
                )
            )
        else:
            validacoes.append(
                ValidacaoItem(
                    codigo="VAL-EQUIP-DADOS-02",
                    status="AVISO",
                    mensagem=f"CPU '{cpu['codigo']}' sem producao_id_ref.",
                )
            )


