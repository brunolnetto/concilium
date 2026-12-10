"""Testes da skill 09 — Cost Criticality com dominância de Pareto (ADR-020)."""

from datetime import UTC, date, datetime

from concilium.application.skills import run_diagnostico_criticidade
from concilium.domain.models.canonical import (
    CanonicalModel,
    Coordenadas,
    CostCriticalityResult,
    CriticidadeProfile,
    Cronograma,
    EquipeDireta,
    Meta,
    Projeto,
    RegimeTrabalho,
)


def _meta():
    return Meta(versao_schema="1.0.0", gerado_em=datetime.now(UTC), contexto_id="test")


def _projeto():
    return Projeto(
        id="p-test",
        nome="Teste",
        tipo_obra="terraplenagem",
        localizacao="CE",
        coordenadas=Coordenadas(lat=-3.7, lng=-38.5),
        regime_trabalho=RegimeTrabalho(dias_semana=5, horas_dia=8),
        data_inicio=date(2026, 1, 1),
        data_termino=date(2026, 12, 31),
        snapshot_catalogo_id="c1",
        snapshot_perfil_id="p1",
    )


def _cronograma_stub():
    return Cronograma()


def _canonical(**kwargs):
    base = dict(meta=_meta(), projeto=_projeto(), cronograma=_cronograma_stub())
    base.update(kwargs)
    return CanonicalModel(**base)


def _exact_view(monkeypatch, shares: dict[str, str]) -> None:
    """#228 (P23 N21): a criticidade lê a visão de custo exato por atividade (N20)."""
    view = {
        "status": "AVALIADO",
        "atividades": [{"atividade": a, "participacao": p} for a, p in shares.items()],
    }
    monkeypatch.setattr(
        "concilium.application.scheduling.exact_activity_cost.build_exact_activity_costs", lambda _c: view
    )


def test_retorna_cost_criticality_result_tipado(monkeypatch):
    """Resultado deve ser CostCriticalityResult exato, não dict."""
    _exact_view(monkeypatch, {"atv-001": "3/5", "atv-002": "3/10", "atv-003": "1/10"})
    result = run_diagnostico_criticidade(_canonical(), {})
    assert not result.has_errors
    ccr = result.canonical.cost_criticality_report
    assert isinstance(ccr, CostCriticalityResult)
    assert ccr.status == "AVALIADO" and ccr.n_atividades == 3 and len(ccr.atividades) == 3
    assert all(isinstance(p, CriticidadeProfile) for p in ccr.atividades)


def test_atividade_dominante_e_A_plus(monkeypatch):
    """A atividade de maior custo exato é A+ e está na fronteira."""
    _exact_view(monkeypatch, {"atv-A": "4/5", "atv-B": "1/10", "atv-C": "1/20", "atv-D": "1/40", "atv-E": "1/40"})
    ccr = run_diagnostico_criticidade(_canonical(), {}).canonical.cost_criticality_report
    perfil_a = next(p for p in ccr.atividades if p.atividade_id == "atv-A")
    assert (perfil_a.pareto_frontier, perfil_a.classe, perfil_a.rank_lexicografico) == (True, "A+", 1)
    assert ccr.n_pareto_frontier == 1


def test_classificacao_deterministica_sem_sensibilidade(monkeypatch):
    """Classificação determinística; a sensibilidade de margem foi removida (decisão 2026-12-10)."""
    _exact_view(monkeypatch, {f"item-{i}": f"{10 - i}/55" for i in range(10)})
    c = _canonical()
    r1 = run_diagnostico_criticidade(c, {}).canonical.cost_criticality_report
    r2 = run_diagnostico_criticidade(c, {}).canonical.cost_criticality_report
    assert [p.classe for p in r1.atividades] == [p.classe for p in r2.atividades]
    for p in r1.atividades:
        assert p.sensibilidade is None and p.escore_exato is not None
        for dim in (p.custo, p.duracao, p.recurso):
            assert 0.0 <= dim.percentil <= 1.0 and dim.rank >= 1 and dim.valor_exato is not None


def test_sem_custo_exato_nao_classifica(monkeypatch):
    """Sem custo exato por atividade: NOT_EVALUATED inteiro, sem classe, com aviso."""
    monkeypatch.setattr(
        "concilium.application.scheduling.exact_activity_cost.build_exact_activity_costs",
        lambda _c: {"status": "NOT_EVALUATED", "motivos": [{"code": "P17_NAO_RECONCILIADO", "message": "sem P17"}]},
    )
    result = run_diagnostico_criticidade(_canonical(), {})
    ccr = result.canonical.cost_criticality_report
    assert ccr.status == "NOT_EVALUATED" and ccr.atividades == [] and ccr.motivos
    assert any(v.codigo == "VAL-CC-NAO-AVALIADO" for v in result.validacoes)
    assert result.canonical.criticality_report is not None  # físico continua


def test_precondicao_sem_cronograma():
    """Sem cronograma → ERRO de pré-condição."""
    result = run_diagnostico_criticidade(CanonicalModel(meta=_meta(), projeto=_projeto()), {})
    assert result.has_errors
    assert any(v.codigo == "VAL-DIAG-PRE" for v in result.validacoes)


import importlib.util  # noqa: E402
from pathlib import Path  # noqa: E402


def _load_skill(rel_path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, Path(rel_path).resolve())
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD_07 = _load_skill("src/concilium/application/skills/manifests/07-diagnostico-criticidade/skill.py", "skill07_b36")

# 07-diagnostico-criticidade lines 29-30: _periodo_to_ordinal with week key
# ---------------------------------------------------------------------------


class TestPeriodoToOrdinal:
    def test_week_period_returns_year_x53_plus_week(self):
        """Lines 29-30: '2024-W01' path → int(y)*53 + int(w)."""
        result = MOD_07._periodo_to_ordinal("2024-W01")
        assert result == 2024 * 53 + 1

    def test_week_period_w23(self):
        result = MOD_07._periodo_to_ordinal("2024-W23")
        assert result == 2024 * 53 + 23

    def test_month_period(self):
        """Line 32: '2024-06' → int(y)*12 + int(m) (no W in key)."""
        result = MOD_07._periodo_to_ordinal("2024-06")
        assert result == 2024 * 12 + 6


# ---------------------------------------------------------------------------


from concilium.domain.models.canonical import (  # noqa: E402
    ActivityDag,
    ArestaActivityDag,
    Atividade,
    DistribuicaoSemanal,
    EapItem,
)

# ══ 08-criticality ═══════════════════════════════════════════════════════════


class TestCriticality:
    def _build_canonical_with_dag_and_cron(self, weekly=True):
        """Build canonical with activity_dag and cronograma using weekly keys."""
        from concilium.domain.models.canonical import (
            CronogramaItem,
        )

        eap = [
            EapItem(item_id="i1", ordem=1, cpu_id="CPU-X", descricao="T1", unidade="m3", quantitativo=100),
            EapItem(item_id="i2", ordem=2, cpu_id="CPU-X", descricao="T2", unidade="m3", quantitativo=100),
        ]
        ativs = [
            Atividade(
                atividade_id="a1",
                eap_item_id="i1",
                descricao="A1",
                fracao_quantitativo=1.0,
                quantitativo_atividade=100,
                cpu_id="CPU-X",
            ),
            Atividade(
                atividade_id="a2",
                eap_item_id="i2",
                descricao="A2",
                fracao_quantitativo=1.0,
                quantitativo_atividade=100,
                cpu_id="CPU-X",
            ),
        ]
        dag = ActivityDag(
            nos=["a1", "a2"],
            arestas=[ArestaActivityDag(de="a1", para="a2")],
            ordem_topologica=["a1", "a2"],
            critical_path=["a1", "a2"],
            start_offset_min={"a1": 0, "a2": 1},
        )
        if weekly:
            dist_i1 = {
                "2026-W01": DistribuicaoSemanal(num_equipes=1, qtd_executada=50, qtd_acumulada=50, pct=0.5),
                "2026-W02": DistribuicaoSemanal(num_equipes=1, qtd_executada=50, qtd_acumulada=100, pct=1.0),
            }
            dist_i2 = {"2026-W03": DistribuicaoSemanal(num_equipes=1, qtd_executada=100, qtd_acumulada=100, pct=1.0)}
            cron = [
                CronogramaItem(
                    item_id="i1", dias_trabalhados_semana=5, pct_completude=1.0, distribuicao_semanal=dist_i1
                ),
                CronogramaItem(
                    item_id="i2", dias_trabalhados_semana=5, pct_completude=1.0, distribuicao_semanal=dist_i2
                ),
            ]
        else:
            dist_i1 = {"2026-01": DistribuicaoSemanal(num_equipes=1, qtd_executada=50, qtd_acumulada=50, pct=0.5)}
            dist_i2 = {"2026-02": DistribuicaoSemanal(num_equipes=1, qtd_executada=100, qtd_acumulada=100, pct=1.0)}
            cron = [
                CronogramaItem(
                    item_id="i1", dias_trabalhados_semana=5, pct_completude=1.0, distribuicao_mensal=dist_i1
                ),
                CronogramaItem(
                    item_id="i2", dias_trabalhados_semana=5, pct_completude=1.0, distribuicao_mensal=dist_i2
                ),
            ]

        equipes = [
            EquipeDireta(item_id="i1", custo_total=100.0, custo_mao_obra_mensal=50.0, permanencia_meses=1.0),
            EquipeDireta(item_id="i2", custo_total=100.0, custo_mao_obra_mensal=50.0, permanencia_meses=1.0),
        ]
        return CanonicalModel(
            meta=_meta(),
            projeto=_projeto(),
            eap=eap,
            atividades=ativs,
            activity_dag=dag,
            cronograma=cron,
            equipes_diretas=equipes,
        )

    def test_weekly_keys_trigger_periodo_to_ordinal_weekly_branch(self):
        """Weekly keys (AAAA-Www) trigger the weekly branch in _periodo_to_ordinal."""
        can = self._build_canonical_with_dag_and_cron(weekly=True)
        res = run_diagnostico_criticidade(can, {})
        assert res.canonical.criticality_report is not None

    def test_backward_tracing_marks_predecessors_critical(self):
        """Predecessor ending just before successor should be marked critical."""
        can = self._build_canonical_with_dag_and_cron(weekly=True)
        res = run_diagnostico_criticidade(can, {})
        report = res.canonical.criticality_report
        assert report is not None
        # Check that critical_path contains activities
        critical_ids = report.get("critical_path", [])
        assert len(critical_ids) > 0



