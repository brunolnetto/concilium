"""Skill 10 — Adapter de Saída (gera JSON + Excel .xlsm) — linhas de PLANEJAMENTO e três camadas."""

from typing import Any

from concilium.domain.models.canonical import CanonicalModel, SubtotalSemBdiComBdi, ValidacaoItem

_MESES_PT = {
    1: "Jan",
    2: "Fev",
    3: "Mar",
    4: "Abr",
    5: "Mai",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Set",
    10: "Out",
    11: "Nov",
    12: "Dez",
}


def _add_criticidade_validacoes(
    canonical_in: CanonicalModel, has_criticidade: bool, criticidade_lookup: dict, validacoes: list
) -> None:
    if has_criticidade:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-ADAPTER-CRITICIDADE",
                status="OK",
                mensagem=f"Criticidade aplicada em {len(criticidade_lookup)} atividades.",
            )
        )
    else:
        # Emite AVISO seja quando o relatório está ausente ou quando está presente
        # mas sem atividades classificadas que correspondam à EAP atual.
        if canonical_in.cost_criticality_report is not None:
            msg = "Relatório de criticidade presente, mas sem atividades classificadas."
        else:
            msg = "Relatório de criticidade ausente. Execute skill-15 (diagnóstico) para enriquecer o relatório."
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-ADAPTER-CRITICIDADE",
                status="AVISO",
                mensagem=msg,
            )
        )




def _build_planejamento_row(
    p: Any,
    eap_item: Any,
    criticidade_lookup: dict[str, str],
    has_criticidade: bool,
) -> dict:
    """Constrói uma linha de PLANEJAMENTO (item + camadas de precificação NEP-042)."""
    subtotal = p.subtotal if p.subtotal is not None else SubtotalSemBdiComBdi()
    row = {
        "item_id": p.item_id,
        "cpu_id": p.cpu_id,
        "descricao": (eap_item.descricao if eap_item else ""),
        "unidade": (eap_item.unidade if eap_item else ""),
        "quantitativo": p.quantitativo,
        "subtotal_sem_bdi_mo": subtotal.sem_bdi.mao_obra,
        "subtotal_sem_bdi_eq": subtotal.sem_bdi.equipamentos,
        "subtotal_sem_bdi_diesel": subtotal.sem_bdi.diesel,
        "subtotal_sem_bdi_mat": subtotal.sem_bdi.material,
        "subtotal_sem_bdi": subtotal.sem_bdi.total,
        # Camada 1 — catálogo (s/BDI). #222: preços c/BDI de catálogo e camadas 2–3 do PE legado
        # (operacional autônomo, burden e economia de pool) saíram do documento (#227); #223:
        # frentes equivalentes e eta_real também vinham do PE legado e saíram.
        "pu_total_sem_bdi": p.preco_unitario.total,
    }
    if has_criticidade:
        row["criticidade"] = criticidade_lookup.get(p.item_id, "-")
    return row


def _build_planejamento_rows(
    canonical_in: CanonicalModel, criticidade_lookup: dict[str, str], has_criticidade: bool
) -> list[dict]:
    eap_by_item_id = {e.item_id: e for e in canonical_in.eap}
    return [
        _build_planejamento_row(p, eap_by_item_id.get(p.item_id), criticidade_lookup, has_criticidade)
        for p in canonical_in.planejamento
    ]




