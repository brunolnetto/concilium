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
    """memorial_bdi.json: memorial de BDI exato, derivado do resultado exato (P23 N14, #233).

    Sem resultado financeiro não há memorial. Com resultado, o documento é o memorial
    ``AVALIADO`` ou o bloco ``NOT_EVALUATED`` com os motivos — nunca um número legado.
    """
    if canonical_in.resultado is None:
        return None
    import json as _json

    from concilium.application.scheduling.exact_bdi_memorial import build_exact_bdi_memorial

    payload = {
        "meta": {"projeto": canonical_in.projeto.nome, "projeto_id": str(canonical_in.projeto.id)},
        **build_exact_bdi_memorial(canonical_in),
    }
    return _json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
