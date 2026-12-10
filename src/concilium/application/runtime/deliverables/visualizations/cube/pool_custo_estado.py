"""pool_custo_estado.png — custo exato do pool por estado × categoria (P23 N19.4, #232).

Barras empilhadas por estado da instância (ativo, ocioso, mobilização, desmobilização),
com a categoria de custo de cada evento do pool. Sem imagem fora do estado AVALIADO.
"""

from __future__ import annotations

from ._common import COLORS, init_mpl, safe_close_mpl

_ESTADO_LABELS = {
    "ativo": "Ativo",
    "ocioso": "Ocioso",
    "mobilizacao": "Mobilização",
    "desmobilizacao": "Desmobilização",
}
_CAT_LABELS = {"MO": "Mão de obra", "EQ": "Equipamento", "MAT": "Material", "COMB": "Combustível", "IND": "Indireto"}


def estado_categoria_matrix(canonical) -> dict[str, dict[str, float]]:
    """Estado → {categoria → valor} da face exata ``custo_estado_componente``."""
    from concilium.application.scheduling.exact_financial_view import display_float
    from concilium.application.scheduling.exact_pool import build_exact_pool, pool_face

    matrix: dict[str, dict[str, float]] = {}
    for row in pool_face(build_exact_pool(canonical), "custo_estado_componente", top_n=10_000):
        matrix.setdefault(row["estado"], {})[row["categoria"]] = display_float(row["valor"]) or 0.0
    return matrix


def build(canonical, cubo=None) -> bytes | None:  # noqa: ARG001
    try:
        matrix = estado_categoria_matrix(canonical)
    except Exception:
        return None
    estados = [e for e in _ESTADO_LABELS if e in matrix]
    if not estados:
        return None
    try:
        plt, fig_to_bytes = init_mpl()
    except ImportError:
        return None
    try:
        fig, ax = plt.subplots(figsize=(9, 5))
        x = list(range(len(estados)))
        bottoms = [0.0] * len(estados)
        cats = [c for c in _CAT_LABELS if any(c in matrix[e] for e in estados)]
        for ci, cat in enumerate(cats):
            vals = [matrix[e].get(cat, 0.0) / 1e6 for e in estados]
            ax.bar(x, vals, 0.45, bottom=bottoms, color=COLORS[ci % len(COLORS)], alpha=0.85, label=_CAT_LABELS[cat])
            bottoms = [b + v for b, v in zip(bottoms, vals, strict=True)]
        ax.set_xticks(x)
        ax.set_xticklabels([_ESTADO_LABELS[e] for e in estados], fontsize=10)
        ax.set_ylabel("Custo exato (R$ M)", fontsize=10)
        ax.set_title("Custo do Pool por Estado e Categoria (exato, P23 N19)", fontsize=11, fontweight="bold")
        ax.legend(fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=5, frameon=False)
        ax.grid(axis="y", alpha=0.3)
        fig.text(0.99, 0.01, "Valores aproximados para exibição dos racionais exatos.", fontsize=7, color="#555",
                 ha="right")
        fig.tight_layout(rect=(0, 0.04, 1, 1))
        return fig_to_bytes(fig)
    except Exception:
        safe_close_mpl()
        return None
