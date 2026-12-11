"""#221: Skill08 decides replanning only from the exact P21 gate states."""

from __future__ import annotations

import sys
from datetime import UTC, date, datetime
from fractions import Fraction as F
from pathlib import Path

import pytest

from concilium.application.scheduling.exact_financial_view import build_exact_financial_view
from concilium.application.skills import run_replanejamento_e_cenarios
from concilium.domain.models.canonical import (
    CanonicalModel,
    Coordenadas,
    Meta,
    Projeto,
    RegimeTrabalho,
)
from tests.support.exact_financial import canonical, evaluated_resultado, unknown_resultado

LEGACY_NAMES = ("margem_pct", "status_margem", "venda", "resultado_reconciliado", "custo.total", "meta_margem")


def _skill_module():
    run_replanejamento_e_cenarios  # noqa: B018 - loads the hyphenated manifest package
    return sys.modules[run_replanejamento_e_cenarios.__module__]


def _decide(model):
    return _skill_module().decide_replan(build_exact_financial_view(model))


def _real_canonical(**update) -> CanonicalModel:
    projeto = Projeto(
        id="p-221",
        nome="Skill08 exato",
        tipo_obra="pavimentacao",
        localizacao="RJ",
        coordenadas=Coordenadas(lat=-22.9, lng=-43.2),
        data_inicio=date(2026, 1, 1),
        data_termino=date(2026, 12, 31),
        regime_trabalho=RegimeTrabalho(dias_semana=5, horas_dia=8),
        snapshot_catalogo_id="snap",
        snapshot_perfil_id="perfil",
    )
    return CanonicalModel(meta=Meta(gerado_em=datetime.now(UTC), contexto_id="t"), projeto=projeto, **update)


def test_gates_pass_means_no_replanning() -> None:
    decision = _decide(canonical(evaluated_resultado()))
    assert decision["replanejamento"] == "NAO_NECESSARIO"
    assert decision["gates"] == {"status": "PASS", "regulatory_status": "PASS", "profitability_status": "PASS"}
    assert decision["sugestoes"]["status"] == "SOB_DEMANDA" and decision["sugestoes"]["consulta"] == "alavancas-exatas"


def test_gates_fail_means_replanning_with_the_gate_reasons() -> None:
    decision = _decide(canonical(evaluated_resultado(regulatory_floor=F(1, 2), minimum_profit_margin=F(1, 5))))
    assert decision["replanejamento"] == "NECESSARIO"
    assert decision["gates"]["profitability_status"] == "FAIL"
    assert decision["motivos"] == [
        "operational BDI on the regulatory basis is below its floor",
        "profit-layer share of the price is below the explicit minimum",
    ]


@pytest.mark.parametrize(
    "model",
    [None, canonical(None), canonical(unknown_resultado()), canonical(unknown_resultado(), contracts=[])],
    ids=["no-canonical", "no-resultado", "p21-unknown", "p21-unknown-no-pool-contracts"],
)
def test_not_evaluated_view_carries_its_reasons_and_no_number(model) -> None:
    decision = _decide(model)
    assert decision["replanejamento"] == "NAO_AVALIADO"
    assert decision["financeiro_exato"] == "NAO_AVALIADO"
    assert decision["gates"] is None and decision["motivos"]
    assert "profit_layer_share" not in decision


def test_unknown_gate_state_is_not_evaluated_not_pass() -> None:
    view = build_exact_financial_view(canonical(evaluated_resultado()))
    view["gates"] = {**view["gates"], "status": "UNKNOWN", "reasons": []}
    decision = _skill_module().decide_replan(view)
    assert decision["replanejamento"] == "NAO_AVALIADO" and "UNKNOWN" in decision["motivos"][0]


def test_run_writes_replan_exato_and_clears_the_legacy_sections() -> None:
    from concilium.domain.models.canonical import PlanSpaceResult, ReplanSuggestions

    stale = _real_canonical(
        replan_suggestions=ReplanSuggestions(status_gatilho="VERMELHO", delta_margem_necessario=0.1),
        plan_space_result=PlanSpaceResult(status_entrada="VERMELHO", margem_entrada=-0.2),
    )
    result = run_replanejamento_e_cenarios(stale, {"meta_margem_alvo": 0.5}, {"faixa_margem_alvo": {"min": 0.9}})

    out = result.canonical
    assert out.replan_suggestions is None and out.plan_space_result is None
    assert out.replan_exato["schema"] == "concilium.replan-exato.v1"
    assert out.replan_exato["replanejamento"] == "NAO_AVALIADO"  # no exact evidence in this canonical
    assert [(v.codigo, v.status) for v in result.validacoes] == [("VAL-REPLAN-EXATO", "AVISO")]
    assert not result.has_errors


def test_run_fail_emits_an_aviso_naming_both_gates(monkeypatch) -> None:
    mod = _skill_module()
    failing = build_exact_financial_view(canonical(evaluated_resultado(minimum_profit_margin=F(1, 5))))
    monkeypatch.setattr(mod, "build_exact_financial_view", lambda _c: failing)

    result = run_replanejamento_e_cenarios(_real_canonical(), {}, None)

    assert result.canonical.replan_exato["replanejamento"] == "NECESSARIO"
    (validacao,) = result.validacoes
    assert validacao.status == "AVISO" and "rentabilidade=FAIL" in validacao.mensagem


def test_run_pass_emits_ok(monkeypatch) -> None:
    mod = _skill_module()
    passing = build_exact_financial_view(canonical(evaluated_resultado()))
    monkeypatch.setattr(mod, "build_exact_financial_view", lambda _c: passing)
    (validacao,) = run_replanejamento_e_cenarios(_real_canonical(), {}, None).validacoes
    assert (validacao.codigo, validacao.status) == ("VAL-REPLAN-EXATO", "OK")


def test_skill_source_names_no_legacy_margin_accessor() -> None:
    source = Path(_skill_module().__file__).read_text(encoding="utf-8")
    code = source.split('"""', 2)[2]  # the module docstring may name what was removed
    for name in LEGACY_NAMES:
        assert name not in code, name
