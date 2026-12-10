"""Faces monetárias do cubo sobre o cubo exato (P23 N18.4, #232).

Mantém os ids de coluna das faces legadas (``valor_rs``, ``componente_bdi``...) para a UI,
acrescentando o valor exato (``valor_exato``). Os filtros da API aceitam o vocabulário
legado e são convertidos aos códigos exatos.
"""

from __future__ import annotations

from typing import Any

from ._bdi_pool import FACE_UNIT_TYPES, FaceGranularity

# face -> (coluna da 1ª chave, coluna da 2ª chave, papel da 2ª chave, chart hint)
_FACE_LAYOUT: dict[str, tuple[tuple[str, str, str], tuple[str, str, str], str]] = {
    "tempo_natureza": (("periodo", "Período", "x"), ("natureza", "Natureza", "series"), "bar_stacked"),
    "tempo_componente": (("periodo", "Período", "x"), ("componente_bdi", "Componente", "series"), "line"),
    "categoria_componente": (("categoria", "Categoria", "y"), ("componente_bdi", "Componente", "x"), "heatmap"),
    "atividade_componente": (("atividade_id", "Atividade", "y"), ("componente_bdi", "Componente", "x"), "heatmap"),
    "direto_temporal_categoria": (
        ("periodo", "Período", "x"),
        ("categoria_direto", "Categoria Direta", "series"),
        "bar_stacked",
    ),
    "indireto_temporal_categoria": (
        ("periodo", "Período", "x"),
        ("categoria_indireto", "Natureza do Evento Indireto", "series"),
        "bar_stacked",
    ),
    "direto_atividade_temporal": (("periodo", "Período", "x"), ("atividade_id", "Atividade", "series"), "bar_stacked"),
}
EXACT_CUBE_FACES = frozenset(_FACE_LAYOUT)

# Vocabulário legado dos filtros da API/UI -> códigos exatos (N18.4).
_CATEGORIA_ALIASES = {
    "mao_obra": "MO",
    "equipamento": "EQ",
    "material": "MAT",
    "diesel": "COMB",
    "combustivel": "COMB",
    "indireto": "IND",
}
_COMPONENTE_ALIASES = {
    "custo_direto": "custo",
    "overhead_r": "overhead_rsg",
    "overhead_cr": "overhead_rsg",
    "margem_l": "lucro",
}


def exact_categoria(value: str | None) -> str | None:
    if value is None:
        return None
    return _CATEGORIA_ALIASES.get(value, value)


def exact_componente(value: str | None) -> str | None:
    if value is None:
        return None
    if value in _COMPONENTE_ALIASES:
        return _COMPONENTE_ALIASES[value]
    if value.startswith("tributo_"):
        return f"tributo:{value.removeprefix('tributo_').upper()}"
    return value


def resolve_exact_cube_rows(
    canonical: Any,
    face: str,
    granularidade: FaceGranularity,
    top_n: int,
    *,
    categoria: str | None = None,
    componente: str | None = None,
    atividade_id: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, str]], str, str, dict[str, Any]]:
    """Linhas de uma face monetária do cubo exato; sem linhas fora do estado ``AVALIADO``."""
    from concilium.application.scheduling.exact_cube import build_exact_cube, cube_face
    from concilium.application.scheduling.exact_financial_view import display_float

    first, second, chart_hint = _FACE_LAYOUT[face]
    columns = [
        {"id": first[0], "label": first[1], "dtype": "str", "role": first[2]},
        {"id": second[0], "label": second[1], "dtype": "str", "role": second[2]},
        {"id": "valor_rs", "label": "Valor (R$)", "dtype": "float", "role": "value"},
        {"id": "valor_exato", "label": "Valor exato", "dtype": "str", "role": "label"},
    ]
    cube = build_exact_cube(canonical)
    if cube["status"] != "AVALIADO":
        return [], columns, chart_hint, FACE_UNIT_TYPES[face], {"status": cube["status"], "motivos": cube["motivos"]}
    linhas = cube_face(
        cube,
        face,
        granularidade,
        top_n,
        categoria=exact_categoria(categoria),
        componente=exact_componente(componente),
        atividade=atividade_id,
    )
    rows = []
    for linha in linhas:
        a, b = list(linha)[:2]
        rows.append({
            first[0]: linha[a],
            second[0]: linha[b],
            "valor_rs": display_float(linha["valor"]),
            "valor_exato": linha["valor"],
        })
    meta = {"status": "AVALIADO", "total_custo": cube["total_custo"], "total_preco": cube["total_preco"]}
    return rows, columns, chart_hint, FACE_UNIT_TYPES[face], meta
