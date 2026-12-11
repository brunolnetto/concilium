"""Independent oracle for N45 (#234): no floating-point project BDI profile.

Written from N45 of P23_CERTIFICACAO_E_CUSTO_EXATO.md, not from production code. Stdlib only.
"""

from __future__ import annotations

from typing import Any

VERSION = "formalism-float-bdi-profile/1"

EXACT_SCHEMA = "concilium.projeto.bdi-exato.v1"
EXACT_FILES_V1 = ["perfil_bdi_exato.json", "perfil_bdi_exato_v001.json"]
KEPT_EXPORTS = ["DecomposicaoEquipamento"]
REMOVED_EXPORTS = (
    "PerfilBdiProjeto",
    "PerfilTributarioProjeto",
    "PerfilLucroProjeto",
    "AplicacaoTributaria",
    "CheckboxTributo",
    "BdiPerfilDiff",
    "TabelaBdi",
    "ComponentesBdi",
    "DEFAULT_BDI_TABELA",
    "CategoriaBdi",
    "TaxSimulationScenario",
    "TaxRegimeVersion",
    "CENARIOS_TRIBUTARIOS",
    "resolver_componentes_bdi",
    "resolver_bdi_cbs_ibs",
    "resolver_bdi_jurisdicao",
    "EncargosRegime",
    "TabelaEncargos",
    "DEFAULT_ENCARGOS",
)


class FloatBdiProfileError(ValueError):
    """Input outside the N45 contract."""


def cli_update(file_payload: Any) -> dict[str, Any]:
    """N45.2: only the exact-schema file is saved (first version); anything else is refused."""
    if isinstance(file_payload, dict) and file_payload.get("schema") == EXACT_SCHEMA:
        return {"accepted": True, "files": list(EXACT_FILES_V1)}
    return {"accepted": False, "files": []}


def mcp_save(arguments: dict[str, Any]) -> dict[str, Any]:
    """N45.3: tributario/lucro refuse the call; a valid exact declaration alone is saved."""
    if not isinstance(arguments, dict):
        raise FloatBdiProfileError("arguments must be an object")
    if arguments.get("tributario") is not None or arguments.get("lucro") is not None:
        return {"accepted": False, "files": []}
    if arguments.get("declaracao_exata") is None:
        return {"accepted": False, "files": []}
    return {"accepted": True, "files": list(EXACT_FILES_V1)}


def exports_kept(names: list[str]) -> list[str]:
    """N45.1: which of these names the float BDI package still exports."""
    return [n for n in names if n in KEPT_EXPORTS]


def evaluate(case: dict[str, Any]) -> Any:
    kind = case.get("kind")
    if kind == "cli":
        return cli_update(case["file"])
    if kind == "mcp":
        return mcp_save(case["arguments"])
    if kind == "exports":
        return exports_kept(case["names"])
    raise FloatBdiProfileError(f"unknown case kind {kind!r}")
