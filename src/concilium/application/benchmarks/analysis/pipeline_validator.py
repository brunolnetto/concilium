"""ValidaÃ§Ã£o de integridade interna do pipeline Concilium (03 â†’ 04 â†’ 06)."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path
from typing import Any

_DEFAULT_ROOT = Path(__file__).resolve().parents[5]


def _load(p: Path) -> dict[str, Any]:
    return json.loads(p.read_text(encoding="utf-8"))


def _lp_load_meta(meta_path: Path) -> dict | None:
    try:
        return _load(meta_path)
    except Exception:
        return None


def _lp_matches_name(nome_meta: str, project_name: str) -> bool:
    return (
        nome_meta == project_name
        or project_name.upper() in nome_meta.upper()
        or nome_meta.upper() in project_name.upper()
    )


def _lp_check_dir(d: Path, project_name: str) -> tuple[str, Path] | None:
    if not d.is_dir():
        return None
    meta = _lp_load_meta(d / "meta.json")
    if meta is None:
        return None
    nome_meta = str(meta.get("nome") or "")
    if not _lp_matches_name(nome_meta, project_name):
        return None
    return str(meta.get("criado_em") or ""), d


def _latest_project_by_name(project_name: str, projects_root: Path) -> Path | None:
    best: tuple[str, Path] | None = None
    for d in projects_root.iterdir():
        result = _lp_check_dir(d, project_name)
        if result is None:
            continue
        created, path = result
        if best is None or created > best[0]:
            best = (created, path)
    return best[1] if best else None


def _bet_extract_resultado(canonical: dict) -> dict:
    """Consolidação (06) a partir da visão financeira exata do canônico (#221).

    Só racionais exatos: benchmark de catálogo (PU×Q), preço, custo e camadas. Sem margem
    e sem os campos legados de venda/custo. Não avaliado → motivos, nenhum número.
    """
    from concilium.application.scheduling.exact_financial_view import (
        AVALIADO,
        build_exact_financial_view,
        reason_lines,
    )

    view = build_exact_financial_view(canonical)
    if view.get("status") != AVALIADO:
        return {"financeiro_exato": view.get("status"), "motivos": reason_lines(view)}
    return {
        "financeiro_exato": AVALIADO,
        "catalog_benchmark": view.get("catalog_benchmark"),
        "price": view.get("price"),
        "cost": dict(view.get("cost") or {}),
        "layers": dict(view.get("layers") or {}),
    }


def _build_etapas_from_canonical(canonical: dict[str, Any]) -> dict[str, Any]:
    equipes = canonical.get("equipes_diretas") or []
    planejamento = canonical.get("planejamento") or []
    res_formatted = _bet_extract_resultado(canonical)
    return {
        "03_equipes_e_alocacao": {
            # #234 (P23 N49): a equipe não carrega dinheiro; sem agregado de custo direto.
            "equipes": equipes,
        },
        "04_planejamento_bdi": {
            # #234 (P23 N53): o planejamento não carrega preço; só a contagem física.
            "itens_planejamento": len(planejamento),
        },
        "06_consolidacao": {"resultado": res_formatted},
    }


def _vpi_load_etapas(data_dir: object, ref: dict, r: object, slug: str) -> dict:
    """Loads etapas from extracao_intermediarios.json or rebuilds from canonical."""
    from pathlib import Path as _Path

    extr_path = _Path(str(data_dir)) / "extracao_intermediarios.json"
    if extr_path.exists():
        extr = _load(extr_path)
        return extr.get("etapas", {})
    projeto_nome = str(ref.get("projeto") or (ref.get("meta") or {}).get("projeto") or slug)
    proj = _latest_project_by_name(projeto_nome, _Path(str(r)) / "benchmarks" / "projetos")
    if proj is None:
        proj = _latest_project_by_name(projeto_nome, _Path(str(r)) / "projetos")
    if proj is None:
        raise FileNotFoundError(
            f"Projeto n\u00e3o encontrado para slug={slug} e nome={projeto_nome} em benchmarks/projetos ou projetos/"
        )
    canonical = _load(_Path(str(proj)) / "v1" / "canonical.json")
    return _build_etapas_from_canonical(canonical)


def _vpi_build_checkpoints(e6: dict) -> list:
    """Checkpoint de integridade da consolidação exata (#221).

    As camadas exatas fecham o preço: custo + overhead + lucro + tributos = preço.
    Uma consolidação não avaliada (ou gravada antes do financeiro exato) gera o
    checkpoint NAO_AVALIADO, sem número. O antigo checkpoint 04 → 06 comparava o
    subtotal em float do planejamento com o catálogo exato; saiu com esse subtotal
    (#234, P23 N53).
    """
    if e6.get("financeiro_exato") != "AVALIADO":
        motivos = e6.get("motivos") or [
            "Consolidação gravada antes do financeiro exato: sem benchmark de catálogo nem camadas exatas."
        ]
        return [
            {"checkpoint": nome, "status": "NAO_AVALIADO", "motivos": motivos}
            for nome in ("06 (camadas fecham o preço)",)
        ]
    layers = e6.get("layers") or {}
    soma = sum((Fraction(layers[k]) for k in ("cost", "overhead", "profit", "taxes")), Fraction(0))
    preco = Fraction(e6["price"])
    return [
        {
            "checkpoint": "06 (camadas fecham o preço)",
            "soma_camadas_exata": str(soma),
            "preco_exato": e6["price"],
            "status": "OK" if soma == preco else "DIVERGENTE",
        },
    ]


def _vpi_build_output(
    ref: dict,
    slug: str,
    ref_planej: list,
    e3: dict,
    e4: dict,
    e6: dict,
    checkpoints: list,
) -> dict:
    """Builds the full output dict for validate_pipeline_integrity."""
    return {
        "projeto": ref.get("projeto"),
        "slug": ref.get("slug") or (ref.get("meta") or {}).get("slug") or slug,
        "analise_base_referencia": {
            # #234 (P23 N51, D3): a referência não tem subtotal em R$; sem partição por dinheiro.
            "total_atividades": len(ref_planej),
        },
        "integridade_pipeline_concilium": {
            "03_equipes": {
                "equipes_count": len(e3.get("equipes", [])),
                "itens_com_equipes": [eq.get("item_id") for eq in e3.get("equipes", [])],
            },
            "04_planejamento": {
                "itens_planejamento": e4.get("itens_planejamento"),
            },
            "06_consolidacao": {
                "financeiro_exato": e6.get("financeiro_exato", "NAO_AVALIADO"),
                "catalogo_exato": e6.get("catalog_benchmark"),
                "preco_exato": e6.get("price"),
                "custo_total_exato": (e6.get("cost") or {}).get("total"),
            },
        },
        "validacoes_fechamento": checkpoints,
    }


def validate_pipeline_integrity(slug: str, root: Path | None = None) -> dict[str, Any]:
    """Valida integridade interna de um benchmark (fluxo 03â†’04â†’06 fecha?).

    Args:
        slug: ex. "CTC"
        root: raiz do repositÃ³rio (padrÃ£o: detectado automaticamente)

    Returns:
        DicionÃ¡rio com anÃ¡lise e checkpoints de fechamento.
    """
    r = root or _DEFAULT_ROOT
    data_dir = r / "benchmarks" / "data" / slug
    ref = _load(data_dir / "referencia.json")
    etapas = _vpi_load_etapas(data_dir, ref, r, slug)
    e3 = etapas.get("03_equipes_e_alocacao", {})
    e4 = etapas.get("04_planejamento_bdi", {})
    e6 = etapas.get("06_consolidacao", {}).get("resultado", {})
    ref_planej = ref.get("planejamento_detalhado") or (ref.get("planejamento") or {}).get("itens") or []
    checkpoints = _vpi_build_checkpoints(e6)
    return _vpi_build_output(ref, slug, ref_planej, e3, e4, e6, checkpoints)
