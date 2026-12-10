"""ADR-070 — Campaign service (parte extraída de campaign_service.py)."""

from __future__ import annotations

from fractions import Fraction

from concilium.domain.models.campaign.campaign import (
    ClassificacaoEF,
    ClassificacaoO,
    PerfilExpectativas,
    VetorEspacoEF,
    VetorEspacoO,
)


def _scores_vetor_O(v: VetorEspacoO) -> list[str]:
    scores = []
    if v.folga_semanas is not None:
        scores.append("IDEAL" if v.folga_semanas >= 0 else ("ATENCAO" if v.folga_semanas >= -2 else "CRITICO"))
    if v.fe_nec_medio is not None:
        scores.append("IDEAL" if v.fe_nec_medio <= 1.0 else ("ATENCAO" if v.fe_nec_medio <= 1.25 else "CRITICO"))
    if v.itens_criticos_pct is not None:
        scores.append(
            "IDEAL" if v.itens_criticos_pct == 0 else ("ATENCAO" if v.itens_criticos_pct <= 0.20 else "CRITICO")
        )
    return scores


def classificar_O(v: VetorEspacoO, perfil: PerfilExpectativas) -> ClassificacaoO:
    scores = _scores_vetor_O(v)
    if not scores:
        return "ATENCAO"
    if "CRITICO" in scores:
        return "CRITICO"
    if "ATENCAO" in scores:
        return "ATENCAO"
    return "IDEAL"


_RATIO_ATENCAO = Fraction(11, 10)


def _ratio_exato(v: VetorEspacoEF) -> Fraction | None:
    raw = v.exato.get("cost_ratio_vs_catalog")
    return Fraction(raw) if raw is not None else None


def _scores_vetor_EF(v: VetorEspacoEF) -> list[str]:
    """Scores EF sobre os gates P21 exatos (#221); sem faixa de margem.

    Não avaliado ou gates UNKNOWN → NAO_AVALIADO (nunca DENTRO). FAIL → FORA.
    PASS → a razão exata custo/catálogo dá DENTRO (≤ 1), ATENÇÃO (≤ 11/10) ou FORA.
    """
    if v.financeiro_exato != "AVALIADO" or v.gates_p21 not in {"PASS", "FAIL"}:
        return ["NAO_AVALIADO"]
    if v.gates_p21 == "FAIL":
        return ["FORA_EXPECTATIVA"]
    scores = ["DENTRO_EXPECTATIVA"]
    ratio = _ratio_exato(v)
    if ratio is not None:
        scores.append(
            "DENTRO_EXPECTATIVA" if ratio <= 1 else ("ATENCAO" if ratio <= _RATIO_ATENCAO else "FORA_EXPECTATIVA")
        )
    if v.fidelidade_gates is not None:
        scores.append("DENTRO_EXPECTATIVA" if v.fidelidade_gates else "FORA_EXPECTATIVA")
    return scores


def classificar_EF(v: VetorEspacoEF) -> ClassificacaoEF:
    scores = _scores_vetor_EF(v)
    if "NAO_AVALIADO" in scores:
        return "NAO_AVALIADO"
    if "FORA_EXPECTATIVA" in scores:
        return "FORA_EXPECTATIVA"
    if "ATENCAO" in scores:
        return "ATENCAO"
    return "DENTRO_EXPECTATIVA"
