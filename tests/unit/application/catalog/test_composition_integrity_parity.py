"""Parity: catalog composition integrity against the N56 oracle (P23, #315), and no float PU surface left."""

from __future__ import annotations

import importlib.util
import inspect
import json
import random
from pathlib import Path

import pytest

from concilium.application.catalog.composition_integrity import verificar_composicao
from tests.reference_formalism.composition_integrity_reference import evaluate

ROOT = Path(__file__).resolve().parents[4]
VECTOR = ROOT / "tests/reference_formalism/vectors/economic_composition_integrity_v1.json"


def _cases() -> list[dict]:
    return [c for c in json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"] if "expected" in c]


@pytest.mark.parametrize("case", _cases(), ids=lambda c: c["case_id"])
def test_vector(case: dict) -> None:
    assert verificar_composicao(case["case"]["producoes"], case["case"]["insumos"]) == case["expected"]


def _random_catalog(seed: int) -> tuple[list[dict], list[dict]]:
    rng = random.Random(seed)
    ids = [f"I{i}" for i in range(6)]
    insumos = [{"codigo": i, "preco_unitario": rng.choice([0, 10.5, None])} for i in ids if rng.random() < 0.6]
    insumos.append({"descricao": "sem codigo"})
    pool = [*ids, "", "X"]
    producoes = []
    for p in range(rng.randint(0, 5)):
        team: dict = {}
        if rng.random() < 0.7:
            team["funcoes"] = [
                {"funcao_id": rng.choice(pool)} if rng.random() < 0.9 else {} for _ in range(rng.randint(0, 3))
            ]
        if rng.random() < 0.7:
            team["equipamentos"] = [
                {"equip_id": rng.choice(pool)} if rng.random() < 0.9 else {} for _ in range(rng.randint(0, 3))
            ]
        if rng.random() < 0.6:
            team["materiais"] = [
                {rng.choice(["insumo_id", "material_id", "codigo"]): rng.choice(pool)} if rng.random() < 0.9 else {}
                for _ in range(rng.randint(0, 3))
            ]
        prod: dict = {rng.choice(["composicao_padrao_equipe", "equipe"]): team}
        if rng.random() < 0.9:
            prod[rng.choice(["id", "codigo"])] = f"P{p}"
        if rng.random() < 0.7:
            prod["producao_horaria"] = rng.choice([0, None, 1.5, "2"])
        producoes.append(prod)
    return producoes, insumos


@pytest.mark.parametrize("seed", range(200))
def test_random_catalogs_match_the_oracle(seed: int) -> None:
    producoes, insumos = _random_catalog(seed)
    case = {"kind": "composition_integrity", "producoes": producoes, "insumos": insumos}
    assert verificar_composicao(producoes, insumos) == evaluate(case)


@pytest.mark.parametrize(
    "module",
    [
        "concilium.application.catalog.pu_calculator",
        "concilium.domain.services.simulation",
        "concilium.application.services.catalog.geo_diesel_resolver",
        "concilium.infrastructure.clients.fuel",
        "concilium.domain.models.financial",
    ],
)
def test_float_pu_modules_are_gone(module: str) -> None:
    assert importlib.util.find_spec(module) is None


def test_no_float_pu_surface_left() -> None:
    from concilium.domain.models.catalog.catalogo import AtributosInsumo
    from concilium.presentation.cli import commands_manage
    from concilium.presentation.mcp.tools import _catalogo_tools_helpers_b as helpers
    from concilium.presentation.mcp.tools import catalogo

    assert "decomposicao_equip" not in AtributosInsumo.model_fields
    assert not hasattr(helpers, "_impl_calcular_pu_producao")
    assert list(inspect.signature(helpers._impl_verificar_integridade_catalogo).parameters) == ["contexto_id"]
    source = Path(catalogo.__file__).read_text(encoding="utf-8")
    assert "calcular_pu_producao" not in source and "preco_diesel" not in source and "alpha_clt" not in source
    assert not hasattr(commands_manage, "catalog_simulate")


def test_excel_cpu_row_is_physical() -> None:
    from concilium.infrastructure.exporters.catalog_excel import CatalogExporterExcel

    cpu = {"codigo": "C", "descricao": "d", "unidade": "m3", "categoria": "T", "producao_horaria": 2}
    row = CatalogExporterExcel({"producoes": []})._cex_build_cpu_row(cpu)
    fisicas = {"Codigo", "Descricao", "Unidade", "Categoria", "Produtividade (H)", "Equipe (MO)", "Equipe (EQ)"}
    assert set(row) == fisicas
