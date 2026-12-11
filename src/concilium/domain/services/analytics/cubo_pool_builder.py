"""Builder do Cubo de Pool Instancial — ADR-086 Fase 2.

Materializa as células físicas (instância × semana × estado) a partir das estruturas já
decididas pelo ADR-085 (``InstanciaRecurso``: ciclo de vida, segmentos prod/idle) e
``RecursoContrato`` (span). #234: só contagens físicas; nenhum custo em float é distribuído
pelas células (o dinheiro do pool é o exato, P23 N19).
"""

from __future__ import annotations

from typing import Any

from concilium.domain.models.analytics.cubo_pool import CelulaPoolInstancial, CuboPoolInstancial
from concilium.domain.services.planning.week_sequence import enumerar_semanas


def _get_projeto_id(canonical_in):
    proj = getattr(canonical_in, "projeto", None)
    if proj is None:
        return ""
    return str(getattr(proj, "nome", "") or getattr(proj, "id", "") or "")


def _make_prod_map(inst) -> dict[str, str]:
    prod_map: dict[str, str] = {}
    for seg in getattr(inst, "segmentos_atividade", None) or []:
        for wk in enumerar_semanas(seg.semana_inicio, seg.semana_fim):
            prod_map[wk] = seg.activity_id
    return prod_map


def _make_idle_set(inst) -> set[str]:
    idle_set: set[str] = set()
    for seg in getattr(inst, "segmentos_idle", None) or []:
        for wk in enumerar_semanas(seg.semana_inicio, seg.semana_fim):
            idle_set.add(wk)
    return idle_set


def _get_span(inst, contrato, prod_map, idle_set) -> list[str]:
    span = enumerar_semanas(contrato.semana_inicio, contrato.semana_fim)
    if not span:
        span = sorted(set(prod_map) | idle_set, key=lambda w: w)
    return span


def _append_week_cells(out, wk, inst, contrato, prod_map, idle_set):
    if wk in prod_map:
        out.append(
            CelulaPoolInstancial(
                contrato_id=contrato.contrato_id,
                tipo_id=inst.tipo_id,
                instancia_numero=inst.numero,
                semana_iso=wk,
                estado="prod",
                atividade_id=prod_map[wk],
            )
        )
    elif wk in idle_set:
        out.append(
            CelulaPoolInstancial(
                contrato_id=contrato.contrato_id,
                tipo_id=inst.tipo_id,
                instancia_numero=inst.numero,
                semana_iso=wk,
                estado="idle",
                atividade_id=None,
            )
        )
    else:
        out.append(
            CelulaPoolInstancial(
                contrato_id=contrato.contrato_id,
                tipo_id=inst.tipo_id,
                instancia_numero=inst.numero,
                semana_iso=wk,
                estado="off",
                atividade_id=None,
            )
        )


class CuboPoolInstancialBuilder:
    def build(self, canonical_in: Any, *, gerado_em: str = "") -> CuboPoolInstancial:
        projeto_id = _get_projeto_id(canonical_in)
        contratos = list(getattr(canonical_in, "contratos_recurso", None) or [])
        instancias = list(getattr(canonical_in, "instancias_recurso", None) or [])
        contrato_por_id = {c.contrato_id: c for c in contratos}
        celulas = self._build_celulas(instancias, contrato_por_id)
        return CuboPoolInstancial(
            projeto_id=projeto_id,
            gerado_em=gerado_em,
            celulas=tuple(celulas),
        )

    def _build_celulas(self, instancias, contrato_por_id) -> list:
        celulas: list[CelulaPoolInstancial] = []
        for inst in instancias:
            contrato = contrato_por_id.get(inst.contrato_id)
            if contrato is None:
                continue
            celulas.extend(self._celulas_da_instancia(inst, contrato))
        return celulas

    def _celulas_da_instancia(self, inst: Any, contrato: Any) -> list[CelulaPoolInstancial]:
        prod_map = _make_prod_map(inst)
        idle_set = _make_idle_set(inst)
        span = _get_span(inst, contrato, prod_map, idle_set)
        out: list[CelulaPoolInstancial] = []
        for wk in span:
            _append_week_cells(out, wk, inst, contrato, prod_map, idle_set)
        return out
