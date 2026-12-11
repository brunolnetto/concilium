"""#234 (W5): a razão indireto/direto não é mais comparada com o custo em float da equipe."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

_INIT = (
    Path(__file__).resolve().parents[4]
    / "src/concilium/application/skills/manifests/06-resultado-financeiro/_indiretos/_skill_helpers/__init__.py"
)


def _mod():
    name = "_skill06_indiretos_helpers_w5"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, _INIT, submodule_search_locations=[str(_INIT.parent)])
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def test_declared_ratio_policy_is_not_evaluated_whatever_the_legacy_money() -> None:
    validacoes: list = []
    canonical = SimpleNamespace(equipes_diretas=[SimpleNamespace(custo_total=1.0)])
    indiretos = [SimpleNamespace(custo_total=1e9)]  # legado: razão absurda; não deve importar
    _mod()._validate_razao_indireto_direto(
        {"razao_indireto_direto_alvo": {"min": 0.1, "max": 0.2}}, canonical, indiretos, validacoes
    )
    assert [(v.codigo, v.status) for v in validacoes] == [("VAL-POL-INDIRETO", "INFO")]
    assert "NOT_EVALUATED" in validacoes[0].mensagem


def test_no_policy_no_validation() -> None:
    validacoes: list = []
    _mod()._validate_razao_indireto_direto({}, SimpleNamespace(equipes_diretas=[object()]), [], validacoes)
    assert validacoes == []
