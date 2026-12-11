"""BenchmarkSpecLoader — construção de inputs de escopo."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ._host_protocol import BenchmarkSpecLoaderHost as _Base
else:
    _Base = object


class _InputsMixin(_Base):
    @staticmethod
    def _lfd_build_inputs_escopo(
        projeto_nome: str,
        localizacao: Any,
        regime_trabalho: dict,
        data_ini: str,
        data_fim: str,
        eap: list[dict[str, Any]],
        ref: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "nome": projeto_nome,
            "tipo_obra": "terraplenagem",
            # localizacao: string legada OU {lat, lng} normalizado. coordenadas é
            # alias retrocompat — se localizacao já é {lat,lng}, reusa o mesmo dict.
            "localizacao": localizacao or "Brasil",
            "coordenadas": (
                localizacao if isinstance(localizacao, dict) else ref.get("coordenadas", {"lat": 0.0, "lng": 0.0})
            ),
            "regime_trabalho": regime_trabalho,
            "data_inicio": data_ini,
            "data_termino": data_fim,
            "eap": [item for item in eap if item.get("cpu_id")],
        }
