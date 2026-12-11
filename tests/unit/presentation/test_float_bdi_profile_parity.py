"""Parity: production against the N45 goldens (P23, #234) — no floating-point project BDI profile."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from mcp.server.fastmcp import FastMCP
from typer.testing import CliRunner

from concilium.presentation.cli.commands_bdi import app as bdi_app
from concilium.presentation.mcp.tools.projeto import register
from tests.unit.presentation.mcp.test_mcp_salvar_perfil_bdi_exato import FileProject

ROOT = Path(__file__).resolve().parents[3]
VECTOR = ROOT / "tests/reference_formalism/vectors/economic_float_bdi_profile_v1.json"


def _cases(kind: str) -> list[dict]:
    # Error cases are oracle-only input checks.
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if c["case"]["kind"] == kind and "expected" in c]


def _files(root: Path) -> list[str]:
    return sorted(p.name for p in (root / "bdi").glob("*")) if (root / "bdi").exists() else []


@pytest.mark.parametrize("case", _cases("cli"), ids=lambda c: c["case_id"])
def test_cli_bdi_update(case: dict, tmp_path: Path) -> None:
    source = tmp_path / "in.json"
    source.write_text(json.dumps(case["case"]["file"]), encoding="utf-8")
    project = FileProject(tmp_path / "proj")
    with patch("concilium.presentation.cli.commands_bdi.resolve_project", return_value=project):
        result = CliRunner().invoke(
            bdi_app, ["update", "p", "--from-file", str(source), "--confirmado-por", "Eng. A", "--yes"]
        )
    assert (result.exit_code == 0) == case["expected"]["accepted"], result.output
    assert _files(project.root) == sorted(case["expected"]["files"])


@pytest.mark.parametrize("case", _cases("mcp"), ids=lambda c: c["case_id"])
def test_mcp_salvar_perfil_bdi(case: dict, tmp_path: Path) -> None:
    server = FastMCP("test")
    register(server)
    salvar = server._tool_manager._tools["salvar_perfil_bdi"].fn
    with patch("concilium.presentation.mcp.tools.projeto._project", return_value=FileProject(tmp_path)):
        result = salvar(project_id="proj-001", confirmado_por="Eng. A", **case["case"]["arguments"])
    assert ("erro" not in result) == case["expected"]["accepted"], result
    assert _files(tmp_path) == sorted(case["expected"]["files"])


@pytest.mark.parametrize("case", _cases("exports"), ids=lambda c: c["case_id"])
def test_float_bdi_package_exports(case: dict) -> None:
    # N45.1 kept only DecomposicaoEquipamento; #315 (P23 N56) removed it, and with it the whole package.
    assert case["expected"] == ["DecomposicaoEquipamento"]
    assert importlib.util.find_spec("concilium.domain.models.financial") is None
