"""Skill 10 — Adapter de Saída (gera JSON + Excel .xlsm) — geração de bytes Excel/live-model/memorial."""

from concilium.domain.models.canonical import CanonicalModel, ValidacaoItem
from concilium.infrastructure.adapters.excel_adapter import ExcelRenderer


def _gerar_excel_bytes(canonical_in: CanonicalModel, validacoes: list, gerar_excel: bool) -> bytes | None:
    if not gerar_excel:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-ADAPTER-EXCEL",
                status="AVISO",
                mensagem="Geração de Excel relatório desabilitada por input 'gerar_excel=false'",
            )
        )
        return None
    try:
        excel_bytes = ExcelRenderer(canonical_in).to_bytes()
        validacoes.append(
            ValidacaoItem(codigo="VAL-ADAPTER-EXCEL", status="OK", mensagem="Excel relatório gerado com sucesso")
        )
        return excel_bytes
    except Exception as e:
        validacoes.append(
            ValidacaoItem(
                codigo="VAL-ADAPTER-EXCEL", status="AVISO", mensagem=f"Erro ao gerar Excel relatório: {str(e)}"
            )
        )
        return None


def _gerar_live_model(canonical_in: CanonicalModel, validacoes: list, gerar_modelo_vivo: bool) -> bytes | None:
    """Formulação referencial migrada para MEMORIAL.CATALOGO + REFERÊNCIA no ExcelRenderer.

    O modelo vivo separado (live_model.py) foi descontinuado. As abas MEMORIAL.CATALOGO
    e REFERÊNCIA do adapter principal já expõem os parâmetros de catálogo e a auditoria
    de cálculo que o live_model fornecia.
    """
    validacoes.append(
        ValidacaoItem(
            codigo="VAL-ADAPTER-EXCEL-LIVE",
            status="AVISO",
            mensagem=(
                "Modelo vivo descontinuado. Formulação referencial disponível nas abas "
                "MEMORIAL.CATALOGO e REFERÊNCIA do relatório Excel principal."
            ),
        )
    )
    return None


def _gerar_memorial_json_bytes(canonical_in: CanonicalModel) -> bytes | None:
    """memorial_bdi.json: não avaliado até a reconstrução exata do memorial (#233, #222).

    O memorial legado (decomposição, aplicação por item e síntese com margem) é
    calculado sobre preços de venda legados; o documento traz só o aviso.
    """
    if canonical_in.memorial_calculo_bdi is None:
        return None
    import json as _json

    from concilium.application.scheduling.exact_financial_document import analise_nao_avaliada

    payload = {
        "meta": {"projeto": canonical_in.projeto.nome, "projeto_id": str(canonical_in.projeto.id)},
        **analise_nao_avaliada("memorial_bdi"),
    }
    return _json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
