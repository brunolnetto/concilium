"""Projeções (faces) do Cubo de Roster Real — ADR-174, sem dinheiro em float (P23 N48, #234).

O cubo calculava, em ponto flutuante, o custo direto/indireto/total de cada indivíduo e ativo
real do roster por semana (salário, encargos, benefícios, aluguel). Não há livro exato para o
roster real, e o catálogo é imutável; pela norma da W5, nada é estimado no lugar. Toda face
responde ``NOT_EVALUATED`` com motivo, no mesmo formato de projeção dos outros cubos
(``{face, granularidade, unit_type, chart_hint, columns[], rows[], narrativa[], totais}``).
"""

from __future__ import annotations

from typing import Any

_FACES: dict[str, dict] = {
    "resumo_por_instancia": {
        "label": "Resumo por instância",
        "natureza": "causal",
        "unit_type": "currency",
        "chart_hint": "table",
    },
    "resumo_por_grupo": {
        "label": "Resumo por grupo (função/tipo de equipamento)",
        "natureza": "causal",
        "unit_type": "currency",
        "chart_hint": "bar",
    },
    "resumo_por_categoria": {
        "label": "Resumo por categoria (MO/Equipamento)",
        "natureza": "causal",
        "unit_type": "currency",
        "chart_hint": "bar",
    },
    "custo_temporal": {
        "label": "Custo no tempo",
        "natureza": "fisica",
        "unit_type": "currency",
        "chart_hint": "line",
    },
}

_GRANULARIDADES = ["semana", "mes", "trimestre", "ano"]

MOTIVO_SEM_LIVRO_EXATO: dict[str, Any] = {
    "code": "ROSTER_SEM_LIVRO_EXATO",
    "message": (
        "Custo do roster real: não há livro exato para indivíduos e ativos reais; o custo em "
        "ponto flutuante (salário, encargos, benefícios, aluguel) saiu e nada é estimado no "
        "lugar (P23 N48)."
    ),
    "detail": None,
}


def cubo_roster_real_projection_contract() -> dict:
    """Contrato navegável: faces disponíveis × granularidades (ADR-174)."""
    return {
        "version": "adr174-v1",
        "status": "NOT_EVALUATED",
        "motivos": [dict(MOTIVO_SEM_LIVRO_EXATO)],
        "faces": {
            name: {
                "label": m["label"],
                "natureza": m["natureza"],
                "unit_type": m["unit_type"],
                "chart_hint": m["chart_hint"],
            }
            for name, m in _FACES.items()
        },
        "granularidades": _GRANULARIDADES,
        "naturezas": ["fisica", "causal"],
        "default_face": "resumo_por_instancia",
        "default_granularidade": "mes",
    }


def resolve_cubo_roster_real_projection(
    canonical_in: Any,
    roster_mo: list | None = None,
    roster_eq: list | None = None,
    catalogo: dict[str, Any] | None = None,
    *,
    face: str = "resumo_por_instancia",
    granularidade: str = "mes",
    top_n: int = 300,
    categoria: str | None = None,
    grupo_id: str | None = None,
    instancia_id: str | None = None,
    gerado_em: str = "",
) -> dict:
    """Resolve uma face do cubo de roster real: sempre ``NOT_EVALUATED`` (P23 N48).

    Os argumentos de entrada (canônico, roster, catálogo) são aceitos pela assinatura
    pública, mas nada é lido deles: não há valor exato a projetar.
    """
    del canonical_in, roster_mo, roster_eq, catalogo, gerado_em
    if face not in _FACES:
        face = "resumo_por_instancia"
    meta = _FACES[face]
    motivo = dict(MOTIVO_SEM_LIVRO_EXATO)
    return {
        "version": "adr174-v1",
        "face": face,
        "natureza": meta["natureza"],
        "granularidade": granularidade if granularidade in _GRANULARIDADES else "mes",
        "unit_type": meta["unit_type"],
        "chart_hint": meta["chart_hint"],
        "status": "NOT_EVALUATED",
        "motivos": [motivo],
        "columns": [],
        "rows": [],
        "narrativa": [motivo["message"]],
        "operator_meta": {"status": "NOT_EVALUATED", "motivos": [motivo]},
        "totais": None,
        "invariantes_ok": True,
        "filtros_aplicados": {
            "categoria": categoria,
            "grupo_id": grupo_id,
            "instancia_id": instancia_id,
            "top_n": top_n,
        },
    }
