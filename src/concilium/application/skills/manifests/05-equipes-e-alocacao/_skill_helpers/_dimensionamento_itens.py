"""Skill 05 — Equipes e Alocação (helpers A, parte extraída de _dimensionamento_equipe.py)."""

from __future__ import annotations

from typing import Any

from concilium.domain.models.canonical import (
    EquipamentoEquipeDireta,
    FuncaoEquipeDireta,
    ValidacaoItem,
)
from concilium.domain.models.catalog.producao import Producao
from concilium.domain.services.sinergia_equipe import (
    construir_producao_catalogo_para_sinergia,
    resolver_producao_efetiva,
)

from ._dimensionamento_custos import (  # ty: ignore[import-not-found]
    _best_alias_equip_attrs,
    _construir_equipamento,
    _fallback_cpu_comp,
    _getlist_d,
    _RepoCtx,
    _to_positive_float_or_none,
    _validar_comp_vazia,
)

# ADR-130 F3: chaves reconhecidas pelos modelos tipados de composição (extra="forbid").
# O catálogo bruto (dict) carrega chaves adicionais legadas por elemento (ex.:
# "consumo_litros_hora" em vez de "consumo_litros_hora_estimado") que não pertencem
# ao contrato de `EquipamentoEquipe`/`FuncaoEquipe` — descartadas aqui para permitir
# a reconstrução tipada usada apenas pela derivação de sinergia (não afeta o pipeline
# de custo, que continua dict-based e usa `comp` diretamente).
_FUNCAO_KEYS_SINERGIA = {"funcao_id", "num_pessoas", "horas_extras_pct", "papel"}
_EQUIP_KEYS_SINERGIA = {"equip_id", "num_unidades", "consumo_litros_hora_estimado"}
_MATERIAL_KEYS_SINERGIA = {"insumo_id", "consumo_por_hora", "unidade", "descricao"}


def _filtrar_itens_por_chaves(itens: list | None, chaves: set[str]) -> list[dict]:
    return [{k: v for k, v in item.items() if k in chaves} for item in itens or []]


def _sanitize_comp_para_sinergia(comp_raw: dict) -> dict:
    """Filtra `comp_raw` para as chaves aceitas pelos modelos tipados (ADR-130 F3)."""
    return {
        "funcoes": _filtrar_itens_por_chaves(comp_raw.get("funcoes", []), _FUNCAO_KEYS_SINERGIA),
        "equipamentos": _filtrar_itens_por_chaves(comp_raw.get("equipamentos", []), _EQUIP_KEYS_SINERGIA),
        "materiais": _filtrar_itens_por_chaves(comp_raw.get("materiais", []), _MATERIAL_KEYS_SINERGIA),
    }


def _build_producao_para_sinergia(prod: dict) -> Producao | None:
    """ADR-130 F3: constrói um `Producao` mínimo só para acionar `resolver_producao_efetiva`.

    O pipeline de skill-05 é inteiramente dict-based e nunca instancia `Producao` Pydantic
    hoje; campos de rastreabilidade (`qualidade`, `auditoria`, `condicoes_calibracao`) não
    existem no catálogo bruto e não são lidos por `resolver_producao_efetiva` — preenchidos
    com placeholders válidos apenas para satisfazer a validação do modelo. `origem.tipo`
    também é sintético (o valor real do catálogo, ex. "calibrado_agis_rfi", não pertence ao
    Literal do modelo) — isso não afeta VAL-SINERGIA-02/03, calculadas antes do branch de
    precedência D3 que olha `origem.tipo`.

    Retorna None quando `prod` não tem `grafo_sinergia` populado (a vasta maioria do
    catálogo hoje) ou quando os dados não validam — garante no-op silencioso.
    """
    return construir_producao_catalogo_para_sinergia(prod)


def _validar_sinergia_producao(prod: dict, validacoes: list) -> None:
    """ADR-130 F3: expõe VAL-SINERGIA-02/03 quando a Producao tem GrafoSinergiaEquipe.

    Nunca altera o `valor_horario`/custo usado no dimensionamento (D3/A3 — sobrescrita
    silenciosa rejeitada); apenas acrescenta validações informativas/avisos à lista já
    surfaced pelo skill-05. No-op (comportamento idêntico ao anterior) quando a Producao
    não tem `grafo_sinergia` — o caso da vasta maioria do catálogo hoje.
    """
    producao = _build_producao_para_sinergia(prod)
    if producao is None:
        return
    resolucao = resolver_producao_efetiva(producao)
    validacoes.extend(resolucao.validacoes)


def _promote_materiais_from_cpu(comp: dict, cpu: dict) -> dict:
    materiais = []
    for it in _getlist_d(cpu, "composicao_itens"):
        if not isinstance(it, dict):
            continue
        if str(it.get("categoria_custo") or "").upper() != "MATERIAL":
            continue
        insumo_id = it.get("insumo_id")
        if not insumo_id:
            continue
        materiais.append(
            {
                "insumo_id": insumo_id,
                "coeficiente": float(it.get("coeficiente") or 0.0),
                "fonte": "cpu.composicao_itens",
            }
        )
    return {**comp, "materiais": materiais} if materiais else comp


def _build_comp_para_item(cpu: dict, prod_lookup: dict, validacoes: list) -> dict:
    """Retorna composição (funcoes/equipamentos) para o CPU, com fallback legado ADR-053."""
    comp: dict = {}
    prod_id_ref = cpu.get("producao_id_ref")
    prod: dict = {}
    if prod_id_ref:
        # isinstance(..., dict): prod_lookup vem de catálogo/overlay resolvido sem validação de
        # schema (CatalogResolver) — uma entrada malformada (ex.: string em vez do dict de
        # Producao) não pode travar o dimensionamento inteiro, só essa referência específica.
        resolved = prod_lookup.get(prod_id_ref)
        prod = resolved if isinstance(resolved, dict) else {}
        comp = prod.get("composicao_padrao_equipe") or {}
    comp = _fallback_cpu_comp(comp, cpu, prod_id_ref, validacoes)
    if not comp.get("materiais"):
        comp = _promote_materiais_from_cpu(comp, cpu)
    _validar_comp_vazia(comp, cpu, prod_id_ref, validacoes)
    # ADR-130 F3: expõe VAL-SINERGIA-02/03 quando a Producao referenciada tem
    # GrafoSinergiaEquipe — no-op quando ausente (retrocompatibilidade total).
    _validar_sinergia_producao(prod, validacoes)
    return comp


def _build_funcao_missing_validacao(funcao_id: str, item_id: str) -> ValidacaoItem:
    return ValidacaoItem(
        codigo="VAL-EQUIP-FUNCAO",
        status="AVISO",
        mensagem=f"Função '{funcao_id}' não encontrada no catálogo (item {item_id}).",
    )


def _processar_funcoes_item(comp: dict, item_id: str, ctx: _RepoCtx, validacoes: list) -> list[FuncaoEquipeDireta]:
    """Funções físicas da composição: id, descrição e número de pessoas (P23 N49).

    #234: salário, encargos, horas extras e custo mensal saíram; a função não carrega dinheiro.
    O canônico representa a equipe física, então o coeficiente é arredondado (mínimo 1).
    """
    funcoes: list[FuncaoEquipeDireta] = []
    for f in comp.get("funcoes", []):
        insumo = ctx.repo.obter_insumo(f["funcao_id"])
        if not insumo:
            validacoes.append(_build_funcao_missing_validacao(f["funcao_id"], item_id))
            continue
        num_p_raw = float(f.get("num_pessoas", 1) or 1)
        funcoes.append(
            FuncaoEquipeDireta(
                funcao_id=insumo["codigo"], descricao=insumo["descricao"], num_pessoas=max(1, round(num_p_raw))
            )
        )
    return funcoes


def _build_comb_validacao(equip_id: str, val_comb_code: str) -> ValidacaoItem:
    """Returns a ValidacaoItem for the combustivel validation code."""
    if val_comb_code == "VAL-EQUIP-COMB-03":
        return ValidacaoItem(
            codigo=val_comb_code,
            status="AVISO",
            mensagem=f"Equipamento '{equip_id}': consumo_litros_hora não encontrado em nenhuma fonte; "
            f"consumo assumido 0",
        )
    if val_comb_code == "VAL-EQUIP-COMB-04":
        return ValidacaoItem(
            codigo=val_comb_code,
            status="OK",
            mensagem=f"Equipamento '{equip_id}': consumo derivado de decomposicao_equip.custo_diesel_h",
        )
    return ValidacaoItem(codigo=val_comb_code, status="OK", mensagem=None)


def _build_equip_missing_validacao(equip_id: str, item_id: str) -> ValidacaoItem:
    return ValidacaoItem(
        codigo="VAL-EQUIP-EQUIP",
        status="AVISO",
        mensagem=f"Equipamento '{equip_id}' não encontrado no catálogo (item {item_id}).",
    )


def _resolve_equip_attrs_and_tipo(ctx: _RepoCtx, e: dict, equip_custom: dict, insumo: dict) -> tuple[dict, Any]:
    """Enriquece atributos via alias (catálogos híbridos) e resolve o tipo de combustível."""
    # Enriquecimento robusto: quando o insumo principal não traz consumo/tipo,
    # tenta alias por codigo_planilha/descrição (catálogos híbridos AGIS/EQ-*).
    _attrs = insumo.get("atributos_especificos") or {}
    if _to_positive_float_or_none(_attrs.get("consumo_litros_hora")) is None:
        alias_attrs = _best_alias_equip_attrs(ctx, e.get("equip_id", ""), insumo.get("descricao", ""))
        if alias_attrs:
            _attrs = {**alias_attrs, **_attrs}
    tipo_combustivel = (
        equip_custom.get("tipo_combustivel")
        or e.get("tipo_combustivel")
        or _attrs.get("tipo_combustivel")
        or _attrs.get("combustivel")
    )
    return _attrs, tipo_combustivel


def _process_one_equipamento(
    e: dict, item_id: str, item_custom: dict, preco_diesel: float, ctx: _RepoCtx
) -> tuple[EquipamentoEquipeDireta | None, bool, list[ValidacaoItem]]:
    """Processa um equipamento da composição: (eq|None, refinado, validações) — P23 N49."""
    insumo = ctx.repo.obter_insumo(e["equip_id"])
    if not insumo:
        return None, False, [_build_equip_missing_validacao(e["equip_id"], item_id)]

    equip_custom = item_custom.get("equipamentos", {}).get(e["equip_id"], {})
    # Ignora overrides zerados: zero explícito não deve bloquear fallback de catálogo.
    consumo_proj = _to_positive_float_or_none(equip_custom.get("consumo_litros_hora"))
    if consumo_proj is None:
        consumo_proj = _to_positive_float_or_none(e.get("consumo_litros_hora"))
    consumo_cpu = _to_positive_float_or_none(e.get("consumo_litros_hora_estimado"))
    _attrs, tipo_combustivel = _resolve_equip_attrs_and_tipo(ctx, e, equip_custom, insumo)
    eq_mod, val_comb_code = _construir_equipamento(
        {**insumo, "atributos_especificos": _attrs},
        float(e.get("num_unidades", 1) or 1),
        preco_diesel,
        consumo_proj,
        consumo_cpu,
        tipo_combustivel_override=tipo_combustivel,
    )
    return eq_mod, consumo_proj is not None, [_build_comb_validacao(e["equip_id"], val_comb_code)]


def _processar_equipamentos_item(
    comp: dict, item_id: str, item_custom: dict, preco_diesel: float, ctx: _RepoCtx, validacoes: list
) -> tuple[list[EquipamentoEquipeDireta], str]:
    """Equipamentos físicos da composição e o modo de estimativa (ADR-030 D4)."""
    equips: list[EquipamentoEquipeDireta] = []
    modo_est = "inicial"
    for e in comp.get("equipamentos", []):
        eq_mod, refinado, novas_validacoes = _process_one_equipamento(e, item_id, item_custom, preco_diesel, ctx)
        validacoes.extend(novas_validacoes)
        if eq_mod is None:
            continue
        equips.append(eq_mod)
        if refinado:
            modo_est = "refinado"
    return equips, modo_est


def _validar_materiais_item(comp: dict, cpu: dict, validacoes: list) -> None:
    """Emite VAL-EQUIP-MAT-01/02 para inconsistências entre MaterialEquipe e composicao_itens."""
    # Ignora entradas promovidas automaticamente de cpu.composicao_itens — apenas MaterialEquipe explícitas.
    # isinstance(..., dict): dado de catálogo/overlay malformado (ex.: item solto como string
    # em vez de {insumo_id, categoria_custo, ...}) não pode travar o dimensionamento inteiro —
    # ver _promote_materiais_from_cpu, mesmo padrão.
    materiais_cpu_ids = {
        m["insumo_id"]
        for m in comp.get("materiais", [])
        if isinstance(m, dict) and m.get("fonte") != "cpu.composicao_itens"
    }
    itens_material_ids = {
        it["insumo_id"]
        for it in cpu.get("composicao_itens", [])
        if isinstance(it, dict) and it.get("categoria_custo") == "MATERIAL"
    }
    for mat_id in materiais_cpu_ids - itens_material_ids:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-EQUIP-MAT-01",
                status="AVISO",
                mensagem=f"CPU '{cpu['codigo']}': MaterialEquipe insumo_id='{mat_id}' não encontrado em composicao_itens",  # noqa: E501
            )
        )
    for mat_id in itens_material_ids - materiais_cpu_ids:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-EQUIP-MAT-02",
                status="AVISO",
                mensagem=f"CPU '{cpu['codigo']}': composicao_itens MATERIAL insumo_id='{mat_id}' sem cobertura em MaterialEquipe",  # noqa: E501
            )
        )


def _semanas_ativas(cron: Any) -> int:
    """Semanas do cronograma com ao menos uma frente ativa (base da permanência, ADR-172)."""
    dist = getattr(cron, "distribuicao_semanal", None) or {}
    return sum(1 for d in dist.values() if d.num_equipes > 0)
