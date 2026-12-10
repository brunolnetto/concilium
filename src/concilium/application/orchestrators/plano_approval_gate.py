"""Gate de aprovação de plano — issue #121 (fase 2).

As validações que sinalizam inconsistência entre preço de venda e custo
operacional (`VAL-COB-NEG`, `VAL-PROD-04`, `VAL-PROD-VS-PU`,
`VAL-GAP-CATALOGO-OPERACIONAL`, `VAL-STALE-UPSTREAM`,
`VAL-PROD-PU-FALLBACK-DESYNC`) são deliberadamente `AVISO`, não `ERRO` —
promovê-las a `ERRO` bloquearia as skills 07-15 e impediria a geração do
próprio relatório financeiro que o gestor usa para diagnosticar o problema
(ver `domain/services/validador_cobertura_item.py`).

O bloqueio certo não é na execução das skills — é na aprovação da versão, o
momento em que o resultado passa a ser tratado como definitivo. Este módulo
segue o mesmo padrão de `catalog_draft_lifecycle.assert_pode_aprovar`: uma
função pura que levanta uma exceção de governança, chamada pela tool MCP
antes de qualquer mutação.

Visão financeira exata (#206 W3, #221, decisão do proprietário 2026-12-10)
-------------------------------------------------------------------------
Aprovar exige que a visão exata (`build_exact_financial_view`) do canônico do
plano esteja `AVALIADO` e que os gates P21 estejam `PASS`. Os critérios são só
os estados dos gates (PROFITABILITY e piso regulatório V2): não há faixa de
margem nem `(P − C)/P`. Como projetos reais ainda não alcançam o caminho exato
(dados de catálogo, #235), `justificativa_override` desbloqueia — e fica no
audit trail. `VAL-COB-NEG` (margem por item em ponto flutuante, cálculo legado)
saiu do conjunto bloqueante.
"""

from __future__ import annotations

from typing import Any

_BLOCKING_AVISO_CODES = frozenset(
    {
        "VAL-PROD-04",
        "VAL-PROD-VS-PU",
        "VAL-GAP-CATALOGO-OPERACIONAL",
        "VAL-STALE-UPSTREAM",
        "VAL-PROD-PU-FALLBACK-DESYNC",
    }
)


class PlanoApprovalGateError(ValueError):
    """Aprovação bloqueada por inconsistência não resolvida entre venda e custo operacional."""


def _load_canonical(plano_store: Any) -> Any:
    """Canônico do plano, ou None quando o store não o expõe/não o tem (falha fechada)."""
    loader = getattr(plano_store, "load_canonical", None)
    if loader is None:
        return None
    try:
        return loader()
    except Exception:
        return None


def exact_financial_blockers(canonical: Any) -> list[str]:
    """Motivos pelos quais a visão exata não libera a aprovação; vazio quando libera.

    Libera somente com a visão `AVALIADO` e gates P21 `status == PASS`.
    """
    from concilium.application.scheduling.exact_financial_view import build_exact_financial_view

    view = build_exact_financial_view(canonical)
    if view.get("status") != "AVALIADO":
        codes = [r.get("code") for r in view.get("reasons") or [] if r.get("code")]
        return [f"financeiro exato NAO_AVALIADO ({', '.join(codes) or 'sem motivo registrado'})"]
    gates = view.get("gates") or {}
    if gates.get("status") != "PASS":
        detail = (
            f"rentabilidade={gates.get('profitability_status')}, piso regulatório={gates.get('regulatory_status')}"
        )
        reasons = "; ".join(gates.get("reasons") or [])
        return [f"gates P21 {gates.get('status')} ({detail})" + (f": {reasons}" if reasons else "")]
    return []


def _latest_invocation_per_skill(invocations: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Reduz o log de invocações à última entrada de cada skill (uma skill pode ter rodado mais de uma vez)."""
    latest: dict[str, dict[str, Any]] = {}
    for entry in invocations:
        skill = entry.get("skill")
        if skill:
            latest[skill] = entry
    return latest


def _collect_flags(latest_by_skill: dict[str, dict[str, Any]]) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Retorna (erros, avisos_bloqueantes) como listas de (skill, codigo)."""
    erros: list[tuple[str, str]] = []
    avisos: list[tuple[str, str]] = []
    for skill, entry in latest_by_skill.items():
        for item in entry.get("validacoes") or []:
            codigo = item.get("codigo")
            status = item.get("status")
            if status == "ERRO":
                erros.append((skill, codigo))
            elif status == "AVISO" and codigo in _BLOCKING_AVISO_CODES:
                avisos.append((skill, codigo))
    return erros, avisos


def assert_pode_aprovar_plano(plano_store: Any, justificativa_override: str | None = None) -> None:
    """Bloqueia aprovar_versao quando a última execução de alguma skill sinaliza
    inconsistência não resolvida entre preço de venda e custo operacional.

    ERRO em qualquer skill bloqueia sempre — não há escape (nada impede aprovar
    com ERRO pendente hoje, isto é uma rede de segurança independente do issue).

    A visão financeira exata do canônico do plano precisa estar AVALIADO com
    gates P21 PASS (decisão de 2026-12-10). Ela e os AVISOs de
    _BLOCKING_AVISO_CODES bloqueiam, a menos que
    `justificativa_override` seja uma string não vazia (após strip) — o
    chamador (tool MCP) é responsável por registrar essa justificativa no
    audit trail.
    """
    invocations = plano_store.read_invocations()
    financeiro = exact_financial_blockers(_load_canonical(plano_store))
    latest_by_skill = _latest_invocation_per_skill(invocations)
    erros, avisos = _collect_flags(latest_by_skill)

    if erros:
        detalhe = ", ".join(f"{codigo} ({skill})" for skill, codigo in erros)
        raise PlanoApprovalGateError(
            f"Aprovação bloqueada: há validações de status ERRO pendentes ({detalhe}). "
            "Corrija e reexecute a cadeia antes de aprovar."
        )

    if (avisos or financeiro) and not (justificativa_override or "").strip():
        partes = []
        if avisos:
            detalhe = ", ".join(f"{codigo} ({skill})" for skill, codigo in avisos)
            partes.append(f"sinais de inconsistência entre venda e custo operacional não resolvidos ({detalhe})")
        partes.extend(financeiro)
        raise PlanoApprovalGateError(
            "Aprovação bloqueada: "
            + "; ".join(partes)
            + ". Corrija os dados, ou aprove com justificativa_override preenchido para "
            "registrar a decisão consciente no audit trail."
        )
