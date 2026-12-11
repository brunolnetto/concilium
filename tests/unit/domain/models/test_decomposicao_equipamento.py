"""ADR-023 §D3 — DecomposicaoEquipamento (o que resta do pacote BDI em float, #234 P23 N45)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from concilium.domain.models.financial.bdi import DecomposicaoEquipamento


class TestDecomposicaoEquipamento:
    def _make(self) -> DecomposicaoEquipamento:
        return DecomposicaoEquipamento(
            equip_id="ESCAV-20T",
            custo_hora_total=100.0,
            custo_mao_obra_h=30.0,
            custo_diesel_h=40.0,
            custo_material_h=10.0,
            custo_capital_h=20.0,
        )

    def test_fracoes_somam_1(self):
        d = self._make()
        total = d.fracao_mao_obra + d.fracao_diesel + d.fracao_material
        assert abs(total - 1.0) < 1e-6

    def test_fracao_mao_obra_inclui_capital(self):
        d = self._make()
        # mao_obra_h=30 + capital_h=20 = 50/100 = 0.5
        assert abs(d.fracao_mao_obra - 0.5) < 1e-6

    def test_rejeita_soma_incorreta(self):
        with pytest.raises(ValidationError, match="Soma dos componentes"):
            DecomposicaoEquipamento(
                equip_id="X",
                custo_hora_total=100.0,
                custo_mao_obra_h=30.0,
                custo_diesel_h=40.0,
                custo_material_h=10.0,
                custo_capital_h=25.0,  # soma=105, não 100
            )

    def test_imutavel(self):
        d = self._make()
        with pytest.raises(ValidationError):
            d.equip_id = "OUTRO"
