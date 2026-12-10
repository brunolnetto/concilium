"""pool_ciclo_vida.png — ciclo de vida exato das instâncias do pool (P23 N19.4, #232).

Cada linha é uma instância (cadeia P16: recurso, nível, semanas). A barra vai da primeira
à última semana com evento; o trecho verde conta as semanas ativas e o âmbar as ociosas
(a ordem dentro da barra é uma simplificação visual). O rótulo é o custo exato total.
"""

from __future__ import annotations

from datetime import date

from ._common import init_mpl, safe_close_mpl

_COLOR_ATIVO = "#1a6e3c"
_COLOR_OCIOSO = "#e8a030"
_MAX_INSTANCIAS = 20


def _monday(week_iso: str) -> date:
    year, week = week_iso.split("-W")
    return date.fromisocalendar(int(year), int(week), 1)


def lifecycle_rows(canonical) -> list[dict]:
    """Linhas da face exata ``instancia_ciclo_vida`` (vazia fora do estado AVALIADO)."""
    from concilium.application.scheduling.exact_pool import build_exact_pool, pool_face

    return pool_face(build_exact_pool(canonical), "instancia_ciclo_vida", top_n=_MAX_INSTANCIAS)


def build(canonical, cubo=None) -> bytes | None:  # noqa: ARG001
    try:
        rows = lifecycle_rows(canonical)
    except Exception:
        return None
    if not rows:
        return None
    try:
        plt, fig_to_bytes = init_mpl()
    except ImportError:
        return None
    try:
        from matplotlib.patches import Patch

        from concilium.application.scheduling.exact_financial_view import display_float

        origin = min(_monday(r["primeira_semana"]) for r in rows)
        fig, ax = plt.subplots(figsize=(13, max(4, 0.5 * len(rows) + 2)))
        for idx, r in enumerate(reversed(rows)):
            left = (_monday(r["primeira_semana"]) - origin).days // 7
            span = (_monday(r["ultima_semana"]) - _monday(r["primeira_semana"])).days // 7 + 1
            ativas, ociosas = int(r["semanas_ativas"]), int(r["semanas_ociosas"])
            ax.barh(idx, span, left=left, height=0.55, color="white", edgecolor="#aaa")
            ax.barh(idx, ativas, left=left, height=0.55, color=_COLOR_ATIVO, alpha=0.85)
            if ociosas:
                ax.barh(idx, ociosas, left=left + ativas, height=0.55, color=_COLOR_OCIOSO, alpha=0.85)
            custo = display_float(r["total"]) or 0.0
            label = f"R$ {custo / 1e6:.1f}M" if custo >= 1e6 else f"R$ {custo / 1e3:.0f}k"
            ax.text(left + span + 0.3, idx, label, va="center", fontsize=7.5, color="#333")
        ax.set_yticks(list(range(len(rows))))
        ax.set_yticklabels([r["instancia"] for r in reversed(rows)], fontsize=8)
        ax.set_xlabel(f"Semanas desde {origin.isoformat()}", fontsize=9)
        ax.set_title("Ciclo de Vida das Instâncias de Pool (custo exato, P23 N19)", fontsize=11, fontweight="bold")
        ax.legend(
            handles=[
                Patch(facecolor=_COLOR_ATIVO, alpha=0.85, label="Semanas ativas"),
                Patch(facecolor=_COLOR_OCIOSO, alpha=0.85, label="Semanas ociosas"),
            ],
            fontsize=8,
            loc="lower right",
        )
        ax.grid(axis="x", alpha=0.25)
        fig.tight_layout()
        return fig_to_bytes(fig)
    except Exception:
        safe_close_mpl()
        return None
