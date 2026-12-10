"""ValidaÃ§Ã£o de integridade interna do pipeline Concilium (03 â†’ 04 â†’ 06)."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path
from typing import Any

from ._audit_utils import _safe_float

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


def _sum_subtotal(itens: list[dict[str, Any]], branch: str) -> float:
    total = 0.0
    for item in itens:
        subtotal = item.get("subtotal") or {}
        branch_obj = subtotal.get(branch) or {}
        try:
            total += float(branch_obj.get("total") or 0)
        except Exception:
            continue
    return round(total, 2)


def _bet_sum_equipes_custo(equipes: list) -> float:
    """Soma custo_total das equipes diretas."""
    total = 0.0
    for eq in equipes:
        try:
            total += float(eq.get("custo_total") or 0)
        except Exception:
            continue
    return total


def _bet_build_indiretos(indiretos: list) -> tuple[float, dict]:
    """Agrega indiretos por categoria e totaliza."""
    por_categoria: dict = {}
    total_indireto = 0.0
    for ind in indiretos:
        cat = ind.get("categoria")
        if not cat:
            continue
        val = float(ind.get("custo_total") or 0)
        por_categoria[cat] = por_categoria.get(cat, 0.0) + val
        total_indireto += val
    return total_indireto, por_categoria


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
    indiretos = canonical.get("indiretos") or []
    custo_direto_total = _bet_sum_equipes_custo(equipes)
    total_indireto, por_categoria = _bet_build_indiretos(indiretos)
    res_formatted = _bet_extract_resultado(canonical)
    return {
        "03_equipes_e_alocacao": {
            "agregados": {"custo_direto_total_equipes": round(custo_direto_total, 2)},
            "equipes": equipes,
        },
        "04_planejamento_bdi": {
            "subtotal_sem_bdi_total": _sum_subtotal(planejamento, "sem_bdi"),
            "subtotal_com_bdi_total": _sum_subtotal(planejamento, "com_bdi"),
            "itens_planejamento": len(planejamento),
        },
        "05_indiretos": {"total_sem_bdi": round(total_indireto, 2), "por_categoria": por_categoria},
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


def _vpi_partition_ref(ref_planej: list) -> tuple[list, list]:
    """Partitions ref_planej into (com_dados, zerados) based on subtotal > 0."""
    ref_com_dados: list = []
    ref_zerados: list = []
    for p in ref_planej:
        subtotal = (p.get("subtotal_sem_bdi") or {}).get("total")
        if subtotal is None:
            subtotal = ((p.get("subtotal") or {}).get("sem_bdi") or {}).get("total", 0)
        if float(subtotal or 0) > 0:
            ref_com_dados.append(p)
        else:
            ref_zerados.append(p)
    return ref_com_dados, ref_zerados


def _vpi_build_checkpoints(e4: dict, e6: dict) -> list:
    """Checkpoints de integridade 04→06 sobre a consolidação exata (#221).

    1. O subtotal sem BDI do planejamento (04) bate com o benchmark de catálogo exato (06).
    2. As camadas exatas fecham o preço: custo + overhead + lucro + tributos = preço.
    Uma consolidação não avaliada (ou gravada antes do financeiro exato) gera
    checkpoints NAO_AVALIADO, sem número.
    """
    if e6.get("financeiro_exato") != "AVALIADO":
        motivos = e6.get("motivos") or [
            "Consolidação gravada antes do financeiro exato: sem benchmark de catálogo nem camadas exatas."
        ]
        return [
            {"checkpoint": nome, "status": "NAO_AVALIADO", "motivos": motivos}
            for nome in ("04 \u2192 06 (catálogo sem BDI)", "06 (camadas fecham o preço)")
        ]
    e4_total = Fraction(str(_safe_float(e4.get("subtotal_sem_bdi_total"))))
    catalogo = Fraction(e6["catalog_benchmark"])
    layers = e6.get("layers") or {}
    soma = sum((Fraction(layers[k]) for k in ("cost", "overhead", "profit", "taxes")), Fraction(0))
    preco = Fraction(e6["price"])
    return [
        {
            "checkpoint": "04 \u2192 06 (catálogo sem BDI)",
            "e4_valor": round(float(e4_total), 2),
            "e6_catalogo_exato": e6["catalog_benchmark"],
            "delta_exato": str(catalogo - e4_total),
            "status": "OK" if abs(catalogo - e4_total) < Fraction(5, 100) else "DIVERGENTE",
        },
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
    ref_com_dados: list,
    ref_zerados: list,
    e3: dict,
    e4: dict,
    e5: dict,
    e6: dict,
    checkpoints: list,
) -> dict:
    """Builds the full output dict for validate_pipeline_integrity."""
    return {
        "projeto": ref.get("projeto"),
        "slug": ref.get("slug") or (ref.get("meta") or {}).get("slug") or slug,
        "analise_base_referencia": {
            "total_atividades": len(ref_planej),
            "atividades_com_dados": len(ref_com_dados),
            "atividades_zeradas": len(ref_zerados),
            "atividades_com_dados_ids": [p.get("item_id") for p in ref_com_dados],
            "atividades_zeradas_ids": [p.get("item_id") for p in ref_zerados],
        },
        "integridade_pipeline_concilium": {
            "03_equipes": {
                "custo_direto_total": e3.get("agregados", {}).get("custo_direto_total_equipes", 0),
                "equipes_count": len(e3.get("equipes", [])),
                "itens_com_equipes": [eq.get("item_id") for eq in e3.get("equipes", [])],
            },
            "04_planejamento": {
                "subtotal_sem_bdi_total": e4.get("subtotal_sem_bdi_total"),
                "subtotal_com_bdi_total": e4.get("subtotal_com_bdi_total"),
                "itens_planejamento": e4.get("itens_planejamento"),
            },
            "05_indiretos": {
                "total_sem_bdi": e5.get("total_sem_bdi"),
                "categorias": list((e5.get("por_categoria") or {}).keys()),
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
    e5 = etapas.get("05_indiretos", {})
    e6 = etapas.get("06_consolidacao", {}).get("resultado", {})
    ref_planej = ref.get("planejamento_detalhado") or (ref.get("planejamento") or {}).get("itens") or []
    ref_com_dados, ref_zerados = _vpi_partition_ref(ref_planej)
    checkpoints = _vpi_build_checkpoints(e4, e6)
    return _vpi_build_output(ref, slug, ref_planej, ref_com_dados, ref_zerados, e3, e4, e5, e6, checkpoints)
