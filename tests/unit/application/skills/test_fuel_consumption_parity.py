"""Parity: Skill 05 fuel consumption and Skill 04 production records against the N50 goldens (P23, #234)."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

import concilium.application.skills as _skills_pkg
from tests.reference_formalism.fuel_consumption_reference import REMOVED_CODES

_ = _skills_pkg.run_equipes_e_alocacao, _skills_pkg.run_cronograma  # lazy load puts the skill modules in sys.modules
_S05 = sys.modules["_concilium_skillpkg_05_equipes_e_alocacao._skill_helpers"]
_S05_CUSTOS = sys.modules["_concilium_skillpkg_05_equipes_e_alocacao._skill_helpers._dimensionamento_custos"]
_S05_ITENS = sys.modules["_concilium_skillpkg_05_equipes_e_alocacao._skill_helpers._dimensionamento_itens"]
_S04_ASSEMBLY = sys.modules["_concilium_skillpkg_04_cronograma._skill_helpers._assembly"]
_S04_CUSTOS = sys.modules["_concilium_skillpkg_04_cronograma._skill_helpers._custos"]
VECTOR = Path(__file__).resolve().parents[4] / "tests/reference_formalism/vectors/economic_fuel_consumption_v1.json"


def _cases(kind: str) -> list[dict]:
    # Error cases are oracle-only input checks.
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


@pytest.mark.parametrize("case", _cases("consumption"), ids=lambda c: c["case_id"])
def test_skill05_consumption_chain(case: dict) -> None:
    spec = case["case"]
    atrib = {"decomposicao_equip": spec["decomposicao_equip"]}
    if spec.get("catalog_litros_hora") is not None:
        atrib["consumo_litros_hora"] = spec["catalog_litros_hora"]
    insumo = {"codigo": "EQ-1", "descricao": "Equipamento", "atributos_especificos": atrib,
              "preco_unitario": 30000.0}
    equip, code = _S05_CUSTOS._construir_equipamento(
        insumo, 1.0, consumo_override_proj=spec.get("project_override"), consumo_override_cpu=spec.get("cpu_override")
    )
    validacao = _S05_ITENS._build_comb_validacao("EQ-1", code)
    expected = case["expected"]
    assert equip.consumo_litros_hora == expected["consumo_litros_hora"]
    assert (validacao.codigo, validacao.status) == (expected["codigo"], expected["status"])
    if expected["status"] == "AVISO":
        assert "não avaliado" in validacao.mensagem and "R$" not in validacao.mensagem


@pytest.mark.parametrize("case", _cases("production_record"), ids=lambda c: c["case_id"])
def test_skill04_production_record_without_p_canonico(case: dict) -> None:
    spec = case["case"]
    record = json.loads(json.dumps(spec["record"]))
    catalogo = {
        "cpus": [{"codigo": "CPU-1", "producao_id_ref": record["id"],
                  "precos_unitarios_sbdi": {"total": spec["pu_sbdi"]}}],
        "produtividades": [record],
        "insumos": [
            {"codigo": "MO-OP", "preco_unitario": 4000.0, "unidade": "mes"},
            {"codigo": "EQ-ESC", "preco_unitario": 30000.0, "unidade": "mes"},
            {"codigo": "MA-DIESEL-S10", "preco_unitario": 6.0},
        ],
    }
    projeto = SimpleNamespace(regime_trabalho=SimpleNamespace(horas_dia=8, dias_semana=5),
                              data_inicio=date(2026, 1, 5), data_termino=date(2026, 2, 27))
    canonical = SimpleNamespace(projeto=projeto, eap=[SimpleNamespace(cpu_id="CPU-1")])
    validacoes: list = []
    result = _S04_ASSEMBLY._run_cronograma_build_context(canonical, {"taxa_encargos_mo": 1.0}, catalogo, validacoes)
    producao_lookup = result[3]
    assert {"record": producao_lookup[record["id"]], "codes": [v.codigo for v in validacoes
                                                              if v.codigo in REMOVED_CODES]} == case["expected"]


def test_money_paths_are_gone() -> None:
    for module in (_S05, _S05_CUSTOS):
        for name in ("_consumo_from_decomposicao", "_resolve_preco_diesel", "_resolve_preco"):
            assert not hasattr(module, name), name
    for name in ("_enrich_producao_canonico", "_custo_hora_equipe", "_apply_producao_canonico"):
        assert not hasattr(_S04_CUSTOS, name), name
