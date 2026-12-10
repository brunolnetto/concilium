"""scurve_custo.png — curva S de custo exata (P23 N16, #231).

Painel superior: custo direto e indireto por mês (barras empilhadas).
Painel inferior: custo acumulado até o custo total registrado.

Fonte única: ``build_exact_s_curve`` (saldos semanais exatos do P20). Fora do estado
``AVALIADO`` não há gráfico. Os valores plotados são aproximações de exibição dos
racionais exatos.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from ._common import init_mpl

_DIRETO, _INDIRETO, _ACUM = "#1a3a5c", "#5adc8e", "#333333"
_SCALE = 1_000_000


def monthly_series(canonical: Any) -> tuple[list[str], list[Fraction], list[Fraction], list[Fraction]] | None:
    """(meses, direto, indireto, acumulado) exatos por mês, ou ``None`` fora de ``AVALIADO``."""
    from concilium.application.scheduling.exact_s_curve import build_exact_s_curve
    from concilium.application.services.analytics.cube_projection_views import bucket_from_week_iso

    curva = build_exact_s_curve(canonical)
    if curva.get("status") != "AVALIADO":
        return None
    meses: list[str] = []
    direto: dict[str, Fraction] = {}
    indireto: dict[str, Fraction] = {}
    acumulado: dict[str, Fraction] = {}
    for semana in curva["semanas"]:
        mes = bucket_from_week_iso(semana["semana"], "mes")
        if mes not in direto:
            meses.append(mes)
            direto[mes] = indireto[mes] = Fraction(0)
        direto[mes] += Fraction(semana["direto"])
        indireto[mes] += Fraction(semana["indireto"])
        acumulado[mes] = Fraction(semana["acumulado"])
    return meses, [direto[m] for m in meses], [indireto[m] for m in meses], [acumulado[m] for m in meses]


def build(canonical: Any, cubo: Any = None) -> bytes | None:  # noqa: ARG001
    series = monthly_series(canonical)
    if series is None:
        return None
    try:
        plt, fig_to_bytes = init_mpl()
    except ImportError:
        return None
    meses, direto, indireto, acumulado = series
    d = [float(v) / _SCALE for v in direto]
    i = [float(v) / _SCALE for v in indireto]
    acc = [float(v) / _SCALE for v in acumulado]
    x = list(range(len(meses)))
    try:
        fig, (ax_bar, ax_line) = plt.subplots(2, 1, figsize=(max(10, len(meses) * 0.9 + 2), 9), sharex=True)
        ax_bar.bar(x, d, color=_DIRETO, alpha=0.88, width=0.7, label="Direto")
        ax_bar.bar(x, i, bottom=d, color=_INDIRETO, alpha=0.88, width=0.7, label="Indireto")
        ax_bar.set_title("Custo por mês (saldos exatos do P20)", fontsize=11, fontweight="bold")
        ax_bar.set_ylabel("R$ (Mi)", fontsize=9)
        ax_bar.legend(loc="upper right", fontsize=8)
        ax_bar.grid(axis="y", alpha=0.3)
        ax_line.plot(x, acc, color=_ACUM, linewidth=2.0, marker="o", markersize=3, label="Custo acumulado")
        ax_line.axhline(acc[-1], color="#27ae60", linewidth=1.2, linestyle="--", alpha=0.7,
                        label=f"Custo total: {acc[-1]:.2f} Mi")
        ax_line.set_title("Custo acumulado (curva S, P23 N16)", fontsize=11, fontweight="bold")
        ax_line.set_ylabel("R$ (Mi) acumulado", fontsize=9)
        ax_line.set_xlabel("Mês", fontsize=9)
        ax_line.set_xticks(x)
        ax_line.set_xticklabels(meses, rotation=45, ha="right", fontsize=8)
        ax_line.legend(fontsize=8, loc="upper left")
        ax_line.grid(axis="y", alpha=0.3)
        fig.suptitle("Curva S de custo", fontsize=13, fontweight="bold")
        fig.text(0.99, 0.005, "Valores aproximados para exibição dos racionais exatos.", ha="right", fontsize=7)
        fig.tight_layout()
        return fig_to_bytes(fig)
    except Exception:
        plt.close("all")
        return None
