"""Analytic cube charts package — one leaf module per face/PNG artifact."""

from __future__ import annotations

from collections.abc import Callable

from . import (
    area_tempo_componente,
    bar_atividade_componente,
    bar_categoria_componente,
    bar_combustivel_tipo_temporal,
    bar_diesel_temporal,
    bar_direto_atividade_temporal,
    bar_tempo_direto_categoria,
    bar_tempo_indireto_categoria,
    bar_tempo_natureza,
    estoque_temporal,
    linha_recursos_tempo,
    pool_ciclo_vida,
    pool_custo_estado,
    pool_utilizacao_temporal,
    scurve_custo,
)

# (build_fn, filename, aceita_graficos_dict)
# #222: só as faces físicas (quantidades, kL, slot-semanas, estoque). As faces em R$
# (custos por natureza/categoria/componente/atividade, curva S de custo, custo e
# economia de pool, ciclo de vida com custo) são calculadas sobre os campos
# financeiros legados e ficam "não avaliado" até a reconstrução exata (#232, #231).
_FACE_BUILDERS: list[tuple[Callable[..., bytes | None], str, bool]] = [
    (bar_diesel_temporal.build, "bar_diesel_temporal.png", False),
    (bar_combustivel_tipo_temporal.build, "bar_combustivel_tipo_temporal.png", False),
    (linha_recursos_tempo.build, "linha_recursos_tempo.png", True),
    (pool_utilizacao_temporal.build, "pool_utilizacao_temporal.png", False),
    (estoque_temporal.build, "estoque_temporal.png", False),
]

# face financeira sem testemunha exata → chave em exact_financial_document.ANALISES_SEM_TESTEMUNHA
FACES_NAO_AVALIADAS: dict[str, str] = {
    "pool_economia.png": "economia_pool",  # P23 N19.5
}


def _resolve_cubo(canonical):
    cubo = getattr(canonical, "cubo_analitico", None)
    if cubo is not None:
        return cubo
    try:
        from concilium.domain.services.analytics.cubo_analitico_builder import CuboAnaliticoBuilder

        return CuboAnaliticoBuilder().build(canonical)
    except Exception:
        return None


def _build_graficos_dict(relatorio):
    if isinstance(relatorio, dict):
        return relatorio.get("GRAFICOS", {})
    return {}


# Faces financeiras reconstruídas sobre os ledgers exatos: não dependem do cubo legado
# e só produzem gráfico quando a análise exata está AVALIADO.
_EXACT_FACE_BUILDERS: list[tuple[Callable[..., bytes | None], str]] = [
    (scurve_custo.build, "scurve_custo.png"),  # #231 (P23 N16)
    # #232 (P23 N18.4): faces monetárias do cubo exato
    (bar_tempo_natureza.build, "bar_tempo_natureza.png"),
    (bar_tempo_direto_categoria.build, "bar_tempo_direto_categoria.png"),
    (bar_tempo_indireto_categoria.build, "bar_tempo_indireto_categoria.png"),
    (area_tempo_componente.build, "area_tempo_componente.png"),
    (bar_categoria_componente.build, "bar_categoria_componente.png"),
    (bar_atividade_componente.build, "bar_atividade_componente.png"),
    (bar_direto_atividade_temporal.build, "bar_direto_atividade_temporal.png"),
    # #232 (P23 N19.4): decomposição exata do pool
    (pool_custo_estado.build, "pool_custo_estado.png"),
    (pool_ciclo_vida.build, "pool_ciclo_vida.png"),
]


def _build_exact_faces(canonical) -> dict[str, bytes]:
    result: dict[str, bytes] = {}
    for build_fn, fname in _EXACT_FACE_BUILDERS:
        png = build_fn(canonical, None)
        if png:
            result[fname] = png
    return result


def _build_faces(canonical, cubo, graficos_dict):
    result: dict[str, bytes] = {}
    for build_fn, fname, aceita_graficos in _FACE_BUILDERS:
        try:
            png = build_fn(canonical, cubo, graficos_dict) if aceita_graficos else build_fn(canonical, cubo)
            if png:
                result[fname] = png
        except Exception:
            pass
    return result


def build_all(
    relatorio: dict | None = None,
    canonical: object | None = None,
) -> dict[str, bytes]:
    """Build all analytic cube PNGs.

    Each face delegates to its own leaf module. Only physical faces are built
    (#222); the financial faces are listed in ``FACES_NAO_AVALIADAS``.
    """
    if canonical is None:
        return {}
    exatas = _build_exact_faces(canonical)
    cubo = _resolve_cubo(canonical)
    if cubo is None:
        return exatas
    graficos_dict = _build_graficos_dict(relatorio)
    # #222: sem fallback por relatório — ele lia subtotais de catálogo c/BDI e o PE legado.
    return {**_build_faces(canonical, cubo, graficos_dict), **exatas}


__all__ = ["FACES_NAO_AVALIADAS", "build_all"]
