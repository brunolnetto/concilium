"""Skill 06 (_precificacao) — preço unitário de catálogo.

Calcula o preço unitário de catálogo (só sem BDI, #223) por item da EAP, decomposto em
4 categorias: material, diesel, mão de obra, equipamentos. O BDI entra só no preço exato
do P21, pelas camadas de markup declaradas; a resolução e a validação das alíquotas de
BDI em float (`bdi_aplicado`, `tax_scenario`, `tabela_bdi`, alíquotas da jurisdição sobre
`DEFAULT_BDI_TABELA`, VAL-POL-BDI e VAL-BDI-*) saíram em #234 (P23 N44).
"""

from __future__ import annotations

from typing import Any

from concilium.application.skills.base import SkillResult
from concilium.domain.models.canonical import (
    CanonicalModel,
    Planejamento,
    ValidacaoItem,
)
from concilium.infrastructure.repositories.insumo import RepositorioInsumo

from ._skill_helpers import (  # ty: ignore[import-not-found]
    _build_equipe_lookup,
    _build_lookups,
    _build_sched_por_item,
    _process_eap_item,
)


def _extract_overrides(inputs: dict[str, Any]) -> dict | None:
    val = inputs.get("insumos_override")
    if isinstance(val, dict):
        return val
    return None


def _as_bool(value: Any) -> bool:
    """Converte entradas heterogêneas em bool sem tratar 'false' como True."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "t", "yes", "y", "on"}:
            return True
        if normalized in {"0", "false", "f", "no", "n", "off", ""}:
            return False
    return False


def _resolve_preco_diesel_regional_ou_constante(inputs: dict[str, Any]) -> float:
    """ADR-129 D2/D3: preço de diesel por proximidade geográfica/UF, opt-in.

    Ativa a resolução regional (município mais próximo -> UF -> `FuelPriceClient`)
    **somente** quando `inputs["raio_cotacao_km"]` é explicitamente informado —
    mesmo campo de opt-in de `Escopo.raio_cotacao_km` (D5). Sem ele, o
    comportamento é idêntico ao anterior à ADR-129 (constante nacional), sem
    nenhuma chamada de rede automática em pipelines existentes (ADR-129 §Riscos:
    "não introduzir chamadas de rede automáticas... sem decisão explícita").

    Qualquer falha na resolução regional (API externa indisponível, timeout,
    dataset de município sem cobertura) já cai para `PRECO_DIESEL_REFERENCIA`
    dentro de `resolver_preco_diesel_uf` — nunca propaga exceção para o pipeline.
    """
    from concilium.domain.constants import PRECO_DIESEL_REFERENCIA

    raio_cotacao_km = inputs.get("raio_cotacao_km")
    if raio_cotacao_km is None:
        return PRECO_DIESEL_REFERENCIA

    from concilium.application.services.catalog.geo_diesel_resolver import resolver_preco_diesel
    from concilium.infrastructure.clients.fuel import FuelPriceClient
    from concilium.infrastructure.clients.municipios import MunicipioReferenceClient

    preco, _fonte = resolver_preco_diesel(
        raio_cotacao_km=float(raio_cotacao_km),
        coordenadas_lat=float(inputs.get("coordenadas_lat", 0.0)),
        coordenadas_lng=float(inputs.get("coordenadas_lng", 0.0)),
        jurisdicao_id=inputs.get("jurisdicao_id"),
        municipio_client=MunicipioReferenceClient(),
        fuel_client=FuelPriceClient(),
    )
    return preco


def _resolve_preco_diesel_catalogo(inputs: dict[str, Any], catalogo: dict[str, Any]) -> float:
    if "preco_diesel" in inputs:
        preco_diesel = float(inputs["preco_diesel"])
    else:
        preco_diesel = _resolve_preco_diesel_regional_ou_constante(inputs)

    for _ins in catalogo.get("insumos", []):
        if _ins.get("codigo") in ("MA-DIESEL-S10", "DIESEL-S10"):
            preco_diesel = float(_ins.get("preco_unitario", preco_diesel) or preco_diesel)
            break
    return preco_diesel


def _process_eap_items(
    canonical_in: CanonicalModel,
    lookups: tuple[dict, dict, dict],
    equipe_lookup: dict,
    planejamento_item_overrides: Any,
    repo: RepositorioInsumo,
    jurisdicao_id: str | None,
    overrides: dict | None,
    data_base: Any,
    validacoes: list[ValidacaoItem],
    benchmark_mode: bool,
    preco_diesel: float,
    alpha_clt: float,
    alpha_mensalista: float,
    catalog_session: object | None,
) -> tuple[list[Planejamento], list[str], set[str], set[str]]:
    cpu_lookup, insumo_lookup, prod_lookup = lookups
    plan_out: list[Planejamento] = []
    erros_eap: list[str] = []
    erros_insumo: set[str] = set()
    equip_sem_decomp: set[str] = set()
    # ADR-172: cronograma já construído (06 depende de 05, que depende de 04) — β_i lê
    # η_p (praticabilidade) já calculado por semana, sem re-rodar nada.
    sched_por_item = _build_sched_por_item(canonical_in)

    for item in canonical_in.eap:
        _process_eap_item(
            item,
            cpu_lookup,
            insumo_lookup,
            prod_lookup,
            equipe_lookup,
            planejamento_item_overrides,
            repo,
            jurisdicao_id,
            overrides,
            data_base,
            plan_out,
            erros_eap,
            erros_insumo,
            equip_sem_decomp,
            validacoes,
            benchmark_mode,
            preco_diesel=preco_diesel,
            alpha_clt=alpha_clt,
            alpha_mensalista=alpha_mensalista,
            catalog_session=catalog_session,  # ADR-100
            sched_por_item=sched_por_item,
        )

    return plan_out, erros_eap, erros_insumo, equip_sem_decomp


def _registrar_validacoes_pos_processamento(
    benchmark_mode: bool,
    erros_eap: list[str],
    erros_insumo: set[str],
    equip_sem_decomp: set[str],
    validacoes: list[ValidacaoItem],
) -> None:
    if benchmark_mode:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-PLAN-BENCHMARK",
                status="INFO",
                mensagem="Modo benchmark: precificacao mantida no baseline de catalogo (ADR-038 desabilitada).",
            )
        )

    if erros_eap:
        validacoes.append(
            ValidacaoItem(codigo="VAL-EAP-01", status="ERRO", mensagem=f"CPUs não encontradas: {', '.join(erros_eap)}")
        )
    if erros_insumo:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-PLAN-INSUMO",
                status="ERRO",
                mensagem=f"Insumos da CPU não encontrados no catálogo: {', '.join(erros_insumo)}",
            )
        )
    if equip_sem_decomp:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-EQUIP-DECOMP",
                status="AVISO",
                mensagem=(
                    f"Insumos EQUIPAMENTO sem decomposicao_equip: {', '.join(sorted(equip_sem_decomp))}."
                    " Mantendo custo na categoria equipamentos."
                    " Enriqueça o catálogo com DecomposicaoEquipamento para BDI auditável (ADR-023 §D3)."
                ),
            )
        )


def run_precificacao_unitaria(
    canonical_in: CanonicalModel,
    inputs: dict[str, Any],
    catalogo: dict[str, Any],
    perfil: dict[str, Any],
    catalog_session: object | None = None,  # ADR-100
) -> SkillResult:
    """Popula seção 'planejamento' do canônico."""
    validacoes: list[ValidacaoItem] = []

    if not canonical_in.eap:
        validacoes.append(ValidacaoItem(codigo="VAL-PLAN-PRECONDICAO", status="ERRO", mensagem="EAP vazia"))
        return SkillResult(canonical_in, validacoes)

    lookups = _build_lookups(catalogo)
    repo = RepositorioInsumo(catalogo)
    data_base = canonical_in.projeto.data_base_orcamento
    overrides = _extract_overrides(inputs)
    jurisdicao_id = inputs.get("jurisdicao_id")

    # NEP-032: parâmetros para precificação bottom-up (diesel + encargos)
    from concilium.domain.constants import ENCARGOS_CLT, ENCARGOS_MENSALISTA

    preco_diesel = _resolve_preco_diesel_catalogo(inputs, catalogo)
    alpha_clt = float(inputs.get("percentual_encargos", ENCARGOS_CLT))
    alpha_mensalista = float(inputs.get("percentual_encargos_mensalista", ENCARGOS_MENSALISTA))

    planejamento_item_overrides = inputs.get("planejamento_item_overrides", {})
    benchmark_mode = _as_bool(inputs.get("benchmark_mode")) or _as_bool(inputs.get("modo_benchmark"))

    equipe_lookup = _build_equipe_lookup(canonical_in)

    plan_out, erros_eap, erros_insumo, equip_sem_decomp = _process_eap_items(
        canonical_in,
        lookups,
        equipe_lookup,
        planejamento_item_overrides,
        repo,
        jurisdicao_id,
        overrides,
        data_base,
        validacoes,
        benchmark_mode,
        preco_diesel,
        alpha_clt,
        alpha_mensalista,
        catalog_session,
    )

    _registrar_validacoes_pos_processamento(benchmark_mode, erros_eap, erros_insumo, equip_sem_decomp, validacoes)

    novo = canonical_in.model_copy(update={"planejamento": plan_out})
    return SkillResult(novo, validacoes)
