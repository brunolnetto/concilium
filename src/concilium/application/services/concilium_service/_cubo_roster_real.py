"""ConciliumService — parte extraída (mixin _CuboRosterRealMixin, ADR-174)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ._host_protocol import ConciliumServiceHost

    _Base = ConciliumServiceHost
else:
    _Base = object


class _CuboRosterRealMixin(_Base):
    """Métodos de cubo de roster real de ConciliumService (ADR-174).

    #234 (P23 N48): o custo em float do roster real saiu; toda face responde
    ``NOT_EVALUATED`` com motivo, sem ler o roster nem o catálogo.
    """

    @staticmethod
    def get_cubo_roster_real_projection_contract() -> dict[str, Any]:
        """ADR-174: contrato navegável das faces do cubo de roster real."""
        from concilium.application.services.analytics.cubo_roster_real_projection import (
            cubo_roster_real_projection_contract,
        )

        return cubo_roster_real_projection_contract()

    def get_cubo_roster_real_projection(
        self,
        project_id: str,
        *,
        version: str | None = None,
        escopo_id: str = "default",
        face: str = "resumo_por_instancia",
        granularidade: str = "mes",
        top_n: int = 300,
        categoria: str | None = None,
        grupo_id: str | None = None,
        instancia_id: str | None = None,
    ) -> dict[str, Any]:
        """ADR-174: projeção do cubo de roster real — sempre NOT_EVALUATED (P23 N48)."""
        from concilium.application.services.analytics.cubo_roster_real_projection import (
            resolve_cubo_roster_real_projection,
        )

        del escopo_id
        canonical, resolved_version = self._load_canonical_for_version(project_id, version)
        proj = resolve_cubo_roster_real_projection(
            canonical,
            face=face,
            granularidade=granularidade,
            top_n=top_n,
            categoria=categoria,
            grupo_id=grupo_id,
            instancia_id=instancia_id,
        )
        proj["version"] = resolved_version
        return proj
