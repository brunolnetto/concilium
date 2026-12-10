"""Skill 10 — Adapter de Saída (gera JSON + Excel .xlsm) — linhas de EQUIPE (break-even) e INDIRETOS."""

from typing import Any

from concilium.domain.models.canonical import CanonicalModel


def _build_equipe_row(eq: Any) -> dict:
    """Linha EQUIPE: dados físicos e de custo próprio da equipe (#223).

    ``delta_pct``, ``status_pe`` e ``custo_venda_cpu`` vinham do ponto de equilíbrio legado
    e saíram; a análise composicional (gap custo de venda × operacional) é NOT_EVALUATED (#227).
    """
    return {
        "equipe_id": eq.equipe_id,
        "item_id": eq.item_id,
        "cpu_id": eq.cpu_id,
        "custo_fixo_total": round(eq.custo_fixo_mensal * (eq.permanencia_meses or 0.0), 2),
        "custo_total": eq.custo_total,
        "permanencia_meses": eq.permanencia_meses,
    }


def _build_equipe_rows(canonical_in: CanonicalModel) -> tuple[list[dict], list[dict]]:
    """(linhas EQUIPE, análise composicional). A análise composicional comparava o custo de
    venda do PE legado com o custo operacional — vazia até #227 (ver ``analise_composicional_status``)."""
    return [_build_equipe_row(eq) for eq in canonical_in.equipes_diretas], []


def _build_indireto_rows(canonical_in: CanonicalModel, inputs: dict[str, Any]) -> list[dict]:
    _ = inputs
    rows: list[dict] = []
    for ind in canonical_in.indiretos:
        rows.append(
            {
                "categoria": ind.categoria,
                "descricao": ind.descricao,
                "permanencia_meses": ind.permanencia_meses,
                "custo_total": ind.custo_total,
            }
        )
    return rows


