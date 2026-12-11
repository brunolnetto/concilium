"""#320: the ADR-129 geographic quotation leftovers are gone, and old scopes still load."""

from __future__ import annotations

import importlib.util
from datetime import date

import concilium.domain.constants as constants
from concilium.domain.models.project.escopo import Escopo


def test_persisted_scope_with_raio_cotacao_km_still_loads() -> None:
    escopo = Escopo(
        escopo_id="esc-1",
        projeto_id="proj-1",
        nome="Escopo",
        tipo_obra="terraplenagem",
        localizacao="Fortaleza-CE",
        data_inicio=date(2026, 1, 1),
        data_termino=date(2026, 12, 31),
        coordenadas_lat=-3.7,
        coordenadas_lng=-38.5,
        raio_cotacao_km=50.0,
    )
    assert "raio_cotacao_km" not in Escopo.model_fields
    assert not hasattr(escopo, "raio_cotacao_km")


def test_geo_quotation_leftovers_are_gone() -> None:
    assert importlib.util.find_spec("concilium.infrastructure.clients.municipios") is None
    assert not hasattr(constants, "PRECO_DIESEL_REFERENCIA")
    assert not hasattr(constants, "RAIO_COTACAO_KM_PADRAO_SISTEMA")
