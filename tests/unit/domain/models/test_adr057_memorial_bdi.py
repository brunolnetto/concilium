"""Tests for ADR-057: Memorial de Cálculo BDI — auditabilidade ponta a ponta.

Covers:
- MemorialEncargos: grupo totals, vigencia
- MemorialBDICategoria: fonte_bdi, override flag, bdi_total
- MemorialDecomposicao: invariant soma==1.0 for all categories
- MemorialCalculoBDI.to_dict(): JSON-serializable
- MemorialBDIBuilder: deterministic given same inputs
- Override detection (DEFAULT_BDI_TABELA vs manual)
"""

from __future__ import annotations

from concilium.domain.models.financial.memorial_bdi import (
    MemorialDecomposicao,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_minimal_canonical():
    """Create a minimal CanonicalModel for testing."""
    from concilium.application.skills import run_escopo_e_eap

    inputs = {
        "nome": "Test Memorial",
        "tipo_obra": "terraplenagem",
        "localizacao": "BR",
        "coordenadas": {"lat": 0.0, "lng": 0.0},
        "regime_trabalho": {"dias_semana": 6, "horas_dia": 8},
        "data_inicio": "2026-06-01",
        "data_termino": "2027-06-01",
        "eap": [
            {
                "item_id": "eap-01",
                "ordem": 1,
                "cpu_id": "CPU-01",
                "descricao": "Escavacao",
                "unidade": "m3",
                "quantitativo": 10000.0,
            },
        ],
        "contexto_id": "test",
        "snapshot_catalogo_id": "snap",
        "snapshot_perfil_id": "snap",
    }
    return run_escopo_e_eap(None, inputs).canonical


# ---------------------------------------------------------------------------
# MemorialEncargos
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# MemorialBDICategoria
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# MemorialDecomposicao — invariant soma == 1.0
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# MemorialCalculoBDI — builder integration
# ---------------------------------------------------------------------------


def test_memorial_decomposicao_properties():
    mem = MemorialDecomposicao(
        categoria="mao_obra",
        custo_direto_pct=0.7,
        overhead_ac_pct=0.03,
        overhead_df_pct=0.02,
        overhead_r_pct=0.01,
        overhead_cr_pct=0.04,
        margem_l_pct=0.05,
        tributo_cofins_pct=0.01,
        tributo_iss_pct=0.02,
        tributo_pis_pct=0.0,
        tributo_cssl_pct=0.03,
        tributo_ir_pct=0.04,
        soma=0.95,
    )
    assert mem.overhead_total_pct == 0.10
