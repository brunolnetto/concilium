"""Skill 10 — Adapter de Saída (gera JSON + Excel .xlsm) — seção GRAFICOS.

Mão de obra, equipamentos, cronograma, painel de equilíbrio.
"""

from typing import Any

from concilium.domain.models.canonical import CanonicalModel


def _bgs_get_equipe(act, equipes_diretas: list):
    """Finds the equipe_direta matching act.activity_id."""
    return next((item for item in equipes_diretas if item.item_id == act.activity_id), None)


def _bgs_gantt_task(act, weeks: list, eap_by_item_id: dict) -> dict:
    """Builds a gantt task dict from a scheduled activity."""
    from datetime import date as _date

    eap_item = eap_by_item_id.get(act.activity_id)
    year_str, week_str = weeks[0].split("-W")
    # Derive EAP level from item_id structure (e.g. "eap-1_0" -> level 1)
    parts = act.activity_id.replace("eap-", "").split("_")
    level = max(0, len(parts) - 1)
    # Collect typed predecessor IDs
    predecessores = []
    if eap_item is not None:
        for p in eap_item.predecessores_tipados():
            predecessores.append({"item_id": p.item_id, "tipo": p.tipo, "lag": p.lag})
    return {
        "item_id": act.activity_id,
        "name": eap_item.descricao if eap_item else act.activity_id,
        "start": _date.fromisocalendar(int(year_str), int(week_str), 1).isoformat(),
        "duration_days": len(weeks) * 7,
        "level": level,
        "predecessores": predecessores,
    }


def _bgs_min_units(eq) -> float:
    """Computes min num_unidades across equipamentos (>0), default 1."""
    if not eq.equipamentos:
        return 1
    return min((e.num_unidades for e in eq.equipamentos if (e.num_unidades or 0) > 0), default=1)


def _bgs_accumulate_equip_by_id(equip_by_id: dict, eq, wk: str, fator: float) -> None:
    """Acumula, por equipamento identificado, a quantidade alocada na semana `wk`."""
    for e in eq.equipamentos:
        eid = e.descricao or e.equip_id or "?"
        equip_by_id.setdefault(eid, {})
        equip_by_id[eid][wk] = equip_by_id[eid].get(wk, 0.0) + fator * float(e.num_unidades or 0.0)


def _bgs_accumulate_mo_by_funcao(mo_by_funcao: dict, eq, wk: str, fator: float) -> None:
    """Acumula, por função normalizada, a quantidade de pessoas alocadas na semana `wk`."""
    for f in eq.funcoes:
        fid = _bgs_normalize_funcao_label(f.descricao or f.funcao_id or "?")
        mo_by_funcao.setdefault(fid, {})
        mo_by_funcao[fid][wk] = mo_by_funcao[fid].get(wk, 0.0) + fator * float(f.num_pessoas or 0.0)


def _bgs_accumulate_week(
    wk: str,
    dist,
    eq,
    equip_totals: dict,
    mo_totals: dict,
    min_units: float,
    equip_by_id: dict | None = None,
    mo_by_funcao: dict | None = None,
) -> None:
    """Accumulates weekly equipment and labour totals from a distribution entry."""
    n = float(getattr(dist, "num_equipes", 0) or 0.0)
    if n <= 0:
        return
    fator = n / min_units
    equip_totals[wk] = equip_totals.get(wk, 0.0) + sum(fator * float(e.num_unidades or 0.0) for e in eq.equipamentos)
    mo_totals[wk] = mo_totals.get(wk, 0.0) + sum(fator * float(f.num_pessoas or 0.0) for f in eq.funcoes)
    if equip_by_id is not None:
        _bgs_accumulate_equip_by_id(equip_by_id, eq, wk, fator)
    if mo_by_funcao is not None:
        _bgs_accumulate_mo_by_funcao(mo_by_funcao, eq, wk, fator)


def _bgs_normalize_funcao_label(label: str) -> str:
    """Agrupa variantes diurno/noturno sob a função-base para leitura operacional."""
    txt = str(label or "?").strip()
    if not txt:
        return "?"
    if "(" not in txt or not txt.endswith(")"):
        return txt
    base, _, suffix = txt.rpartition("(")
    suffix_norm = suffix[:-1].strip().lower()
    if suffix_norm.startswith("diurno") or suffix_norm.startswith("noturno"):
        return base.rstrip(" ,-—")
    return txt


def _bgs_series_section(totals: dict, wks: list, by_group: dict | None, by_group_key: str) -> dict:
    """Constrói uma seção {labels, values, [by_group_key]} de série semanal para o gráfico."""
    section: dict = {
        "labels": [str(wk) for wk in wks],
        "values": [totals[wk] for wk in wks],
    }
    if by_group:
        section[by_group_key] = {gid: [wk_map.get(wk, 0.0) for wk in wks] for gid, wk_map in by_group.items()}
    return section


def _bgs_build_graficos_dict(
    equip_totals: dict,
    mo_totals: dict,
    gantt_tasks: list,
    equip_by_id: dict | None = None,
    mo_by_funcao: dict | None = None,
) -> dict:
    """Builds the base graficos dict with equipamentos, mao_obra and cronograma keys."""
    eq_wks = sorted(equip_totals)
    mo_wks = sorted(mo_totals)
    eq_section = _bgs_series_section(equip_totals, eq_wks, equip_by_id, "by_type")
    mo_section = _bgs_series_section(mo_totals, mo_wks, mo_by_funcao, "by_funcao")
    return {
        "equipamentos": eq_section,
        "mao_obra": mo_section,
        "cronograma": {"tasks": gantt_tasks},
    }




def _build_graficos_section(canonical_in: CanonicalModel, eap_by_item_id: dict, project_months: list) -> dict:
    equip_totals: dict[str, float] = {}
    mo_totals: dict[str, float] = {}
    equip_by_id: dict[str, dict[str, float]] = {}
    mo_by_funcao: dict[str, dict[str, float]] = {}
    gantt_tasks: list[dict[str, Any]] = []
    acts = canonical_in.cronograma.scheduled_activities if canonical_in.cronograma else []
    for act in acts:
        eq = _bgs_get_equipe(act, canonical_in.equipes_diretas)
        if eq is None:
            continue
        weeks = sorted(act.distribuicao_semanal.keys())
        if weeks:
            gantt_tasks.append(_bgs_gantt_task(act, weeks, eap_by_item_id))
        min_units = _bgs_min_units(eq)
        for wk, dist in act.distribuicao_semanal.items():
            _bgs_accumulate_week(wk, dist, eq, equip_totals, mo_totals, min_units, equip_by_id, mo_by_funcao)
    graficos = _bgs_build_graficos_dict(equip_totals, mo_totals, gantt_tasks, equip_by_id, mo_by_funcao)
    # #231 (P23 N17): fluxo de caixa exato. O painel de equilíbrio mostrava as alavancas
    # legadas; as exatas são sob demanda (P23 N31.5) — só o aviso, sem série nem gráfico.
    from concilium.application.scheduling.exact_financial_document import analise_nao_avaliada

    graficos["nao_avaliados"] = {"painel_equilibrio": analise_nao_avaliada("alavancas_equilibrio")}
    _bgs_add_financeiro_exato(graficos, canonical_in)
    return graficos


def _bgs_add_financeiro_exato(graficos: dict, canonical_in: CanonicalModel) -> None:
    """Série ``financeiro`` do fluxo de caixa exato (P23 N17); fora de ``AVALIADO`` só o aviso.

    As listas numéricas são aproximações de exibição; ``exato`` traz os racionais.
    """
    from concilium.application.scheduling.exact_cash_flow import build_exact_cash_flow
    from concilium.application.scheduling.exact_financial_view import display_float

    fluxo = build_exact_cash_flow(canonical_in)
    if fluxo["status"] != "AVALIADO":
        motivos = "; ".join(str(m.get("message") or m.get("code")) for m in fluxo.get("motivos") or [])
        graficos["nao_avaliados"]["financeiro"] = {
            "analise": "Fluxo de caixa",
            "status": "NOT_EVALUATED",
            "motivo": motivos or "Fluxo de caixa exato não avaliado (P23 N17).",
            "rebuild_issue": None,
        }
        return
    meses = fluxo["meses"]
    graficos["financeiro"] = {
        "labels": [m["mes"] for m in meses],
        "receita": [display_float(m["receita"]) for m in meses],
        "despesa": [display_float(m["despesa"]) for m in meses],
        "saldo": [display_float(m["saldo"]) for m in meses],
        "exposicao": [display_float(m["exposicao"]) for m in meses],
        "exato": {k: v for k, v in fluxo.items() if k != "schema"},
    }
