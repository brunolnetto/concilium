"""Tests for _skill_helpers_executivo.py (skill-09 executive report helpers)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock

_NOW = datetime.now(UTC).isoformat()


def _make_proj():
    proj = MagicMock()
    proj.id = "proj-1"
    proj.revisao = "v1"
    return proj


from pathlib import Path as _Path  # noqa: E402

_MODULE_PATH = str(
    _Path(__file__).resolve().parents[4]
    / "src/concilium/application/skills/manifests/09-relatorio-e-artefatos/_skill_helpers/_executivo.py"
)


def _load_executivo_mod():
    import importlib.util
    from pathlib import Path

    path = Path(_MODULE_PATH)
    spec = importlib.util.spec_from_file_location("_skill_helpers_executivo", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestRreHelpers:
    def _load(self):
        return _load_executivo_mod()

    def test_rre_estado_exato_sem_visao_avaliada(self):
        """#223: sem evidência exata o estado é NAO_AVALIADO — nunca um semáforo default."""
        from types import SimpleNamespace

        mod = self._load()
        assert mod._rre_estado_exato(SimpleNamespace(resultado=None)) == ("NAO_AVALIADO", "NAO_AVALIADO")

    def test_rre_build_criticidade_none_ccr(self):
        mod = self._load()
        result = mod._rre_build_criticidade(None, _make_proj(), _NOW)
        assert result == (None, None, None)

    def test_rre_build_criticidade_with_ccr(self):
        """#228: o relatório vem das ``atividades`` do relatório exato (P23 N21)."""
        from concilium.domain.models.canonical import (
            EXACT_COST_CRITICALITY_SCHEMA,
            CostCriticalityResult,
            CriticidadeProfile,
            DimensaoCriticidade,
        )

        mod = self._load()
        dim = DimensaoCriticidade(valor_raw=0.3, rank=1, percentil=1.0, valor_exato="3/10")
        ccr = CostCriticalityResult(
            atividades=[
                CriticidadeProfile(
                    atividade_id="A1", custo=dim, duracao=dim,
                    recurso=DimensaoCriticidade(valor_raw=1.0, rank=1, percentil=0.0, valor_exato="1"),
                    escore_exato="1/2", pareto_frontier=True, rank_lexicografico=1, classe="A+", interpretacao="x",
                )
            ],
            n_pareto_frontier=1, n_atividades=1, schema_exato=EXACT_COST_CRITICALITY_SCHEMA, status="AVALIADO",
        )
        relatorio, artifact, validacao = mod._rre_build_criticidade(ccr, _make_proj(), _NOW)
        assert artifact is not None and validacao.status == "OK"
        item = relatorio.itens[0]
        assert (item.atividade_id, item.classificacao, item.custo_share_exato, item.recurso_status) == (
            "A1", "A+", "3/10", "CONSTRANGIDO"
        )
        assert item.sensibilidade is None
        assert relatorio.total_A_mais == 1 and relatorio.custo_A_mais_exato == "3/10"

    def test_rre_build_criticidade_not_evaluated(self):
        from concilium.domain.models.canonical import EXACT_COST_CRITICALITY_SCHEMA, CostCriticalityResult

        mod = self._load()
        ccr = CostCriticalityResult(
            schema_exato=EXACT_COST_CRITICALITY_SCHEMA, status="NOT_EVALUATED",
            motivos=[{"code": "P17_NAO_RECONCILIADO", "message": "sem P17"}],
        )
        relatorio, _artifact, validacao = mod._rre_build_criticidade(ccr, _make_proj(), _NOW)
        assert relatorio.status == "NOT_EVALUATED" and relatorio.itens == [] and relatorio.motivos
        assert "não avaliada" in validacao.mensagem

    def test_rre_build_sensibilidade_no_rp(self):
        mod = self._load()
        relatorio, artifact, validacao = mod._rre_build_sensibilidade(
            None, _make_proj(), _NOW, "NAO_AVALIADO", "NAO_AVALIADO"
        )
        assert relatorio.financeiro_exato == "NAO_AVALIADO"
        assert relatorio.efeito_levers == "NOT_EVALUATED"
        assert artifact.meta.schema_version == "2.0.0"
        assert validacao.status == "OK"
        dumped = relatorio.model_dump()
        assert not any(k.startswith("margem") or k in {"status_margem", "repair_viavel"} for k in dumped)

    @staticmethod
    def _rp(tipo: str):
        rp = MagicMock()
        sugestao = MagicMock()
        sugestao.tipo = tipo
        sugestao.checkpoint = "CP1"
        sugestao.confianca = "ALTA"
        sugestao.atividades_afetadas = []
        rp.sugestoes = [sugestao]
        return rp

    def test_rre_build_sensibilidade_gates_fail_vira_passo_de_repair(self):
        mod = self._load()
        relatorio, _a, _v = mod._rre_build_sensibilidade(self._rp("CRONOGRAMA"), _make_proj(), _NOW, "AVALIADO", "FAIL")
        assert relatorio.gates_p21 == "FAIL"
        assert len(relatorio.passos_repair) == 1
        assert relatorio.passos_repair[0].lever_tipo == "REDUCE_DURATION"
        assert relatorio.oportunidades == []

    def test_rre_build_sensibilidade_gates_pass_vira_oportunidade(self):
        mod = self._load()
        relatorio, _a, _v = mod._rre_build_sensibilidade(self._rp("BDI"), _make_proj(), _NOW, "AVALIADO", "PASS")
        assert relatorio.passos_repair == []
        assert len(relatorio.oportunidades) == 1

    def test_rre_build_intervencao_sem_repair_path_com_oportunidades(self):
        mod = self._load()
        psr = MagicMock()
        psr.repair_path = None
        oport = MagicMock()
        oport.lever.tipo = "EQUIPES"
        oport.confianca = "ALTA"
        oport.risco = "BAIXO"
        psr.oportunidades = [oport]
        relatorio, _a, _v = mod._rre_build_intervencao(psr, _make_proj(), _NOW, "AVALIADO", "PASS")
        assert len(relatorio.eixos_intervencao) == 1
        assert "EQUIPES" in relatorio.eixos_intervencao[0].nome

    def test_rre_build_intervencao_no_psr(self):
        mod = self._load()
        relatorio, artifact, validacao = mod._rre_build_intervencao(
            None, _make_proj(), _NOW, "NAO_AVALIADO", "NAO_AVALIADO"
        )
        assert relatorio.financeiro_exato == "NAO_AVALIADO"
        assert relatorio.efeito_levers == "NOT_EVALUATED"
        assert artifact.meta.schema_version == "2.0.0"
        assert validacao.status == "OK"

    def test_rre_build_intervencao_with_psr(self):
        mod = self._load()
        psr = MagicMock()
        repair_path = MagicMock()
        repair_path.prazo_delta_dias = 30
        repair_path.confianca = "ALTA"
        repair_path.risco = "BAIXO"
        step = MagicMock()
        step.tipo = "CRONOGRAMA"
        repair_path.steps = [step]
        psr.repair_path = repair_path
        psr.oportunidades = []
        relatorio, _a, validacao = mod._rre_build_intervencao(psr, _make_proj(), _NOW, "AVALIADO", "FAIL")
        assert relatorio.gates_p21 == "FAIL"
        assert len(relatorio.eixos_intervencao) == 1
        assert not hasattr(relatorio.eixos_intervencao[0], "margem_estimada")
        assert validacao.status == "OK"

    def test_rre_build_bridge_no_data(self):
        mod = self._load()
        artifact, validacao = mod._rre_build_bridge(None, _make_proj(), _NOW)
        assert artifact is None
        assert validacao.status == "AVISO"

    def test_rre_build_bridge_non_dict(self):
        mod = self._load()
        artifact, validacao = mod._rre_build_bridge("not a dict", _make_proj(), _NOW)
        assert artifact is None

    def test_rre_build_bridge_with_data(self):
        mod = self._load()
        bridge = {
            "nivel_1_catalogo_base": 1_000_000,
            "nivel_2_catalogo_escalado": 1_050_000,
            "nivel_3_catalogo_normalizado": 1_020_000,
            "nivel_4_operacional": 1_040_000,
            "status_alerta": "AMARELO",
            "delta_real_abs": 20_000,
            "delta_real_percentual": 2.0,
        }
        artifact, validacao = mod._rre_build_bridge(bridge, _make_proj(), _NOW)
        assert artifact is not None
        # AMARELO → AVISO (status_bridge not VERDE or SEM_DADOS)
        assert validacao.status == "AVISO"
        # #203: the payload content survives the envelope (it used to be
        # coerced into a bare BaseModel and lost).
        payload = artifact.payload.model_dump(mode="json")
        assert payload["niveis"] == {
            "N1_catalogo_base": 1_000_000,
            "N2_catalogo_escalado": 1_050_000,
            "N3_catalogo_normalizado": 1_020_000,
            "N4_operacional_real": 1_040_000,
        }
        assert payload["desvios"]["delta_real_abs"] == 20_000
        assert payload["status_alerta"] == "AMARELO"
        # Absent climate limitation is persisted explicitly as null.
        assert payload == {**mod._rre_build_bridge_waterfall(bridge), "limitacao_clima_n4": None}

    def test_rre_bridge_artifact_is_persisted_with_its_content(self):
        """#203: _persist_typed_artifacts writes the BridgeWaterfall payload."""
        from types import SimpleNamespace

        from concilium.application.runtime.deliverables.side_effects import _persist_typed_artifacts

        mod = self._load()
        bridge = {
            "nivel_1_catalogo_base": 10.0,
            "nivel_2_catalogo_escalado": 11.0,
            "nivel_3_catalogo_normalizado": 12.0,
            "nivel_4_operacional": None,
            "status_alerta": "SEM_DADOS",
        }
        artifact, _validacao = mod._rre_build_bridge(bridge, _make_proj(), _NOW)
        project = MagicMock()
        _persist_typed_artifacts(SimpleNamespace(artifacts=[artifact]), project, "v1")
        written = {call.args[0]: call.args[1] for call in project.write_json.call_args_list}
        artifact_id = artifact.meta.artifact_id
        expected = {**mod._rre_build_bridge_waterfall(bridge), "limitacao_clima_n4": None}
        assert written[f"v1/artifacts/{artifact_id}.json"] == expected
        assert written[f"v1/artifacts/{artifact_id}.meta.json"]["schema_name"] == "BridgeWaterfall"

    def test_rre_oport_eixo(self):
        mod = self._load()
        oport = MagicMock()
        oport.lever.tipo = "EQUIPES"
        oport.margem_adicional_estimada = 0.03
        oport.confianca = "ALTA"
        oport.risco = "BAIXO"
        eixo = mod._rre_oport_eixo(oport)
        assert "EQUIPES" in eixo.nome
        assert eixo.confianca == "ALTA"

    # ── Issue #124: gap climático diagnosticado (N3) nunca cobrado em N4 ──────

    def test_rre_build_bridge_sem_limitacao_clima_nao_adiciona_chave(self):
        """Sem limitacao_clima_n4 (comportamento pré-existente), a chave não aparece."""
        mod = self._load()
        bridge = {
            "nivel_1_catalogo_base": 1_000_000,
            "nivel_2_catalogo_escalado": 1_050_000,
            "nivel_3_catalogo_normalizado": 1_020_000,
            "nivel_4_operacional": 1_040_000,
            "status_alerta": "VERDE",
        }
        waterfall = mod._rre_build_bridge_waterfall(bridge)
        assert "limitacao_clima_n4" not in waterfall
        # e o artefato/validação continuam sendo gerados normalmente
        artifact, _validacao = mod._rre_build_bridge(bridge, _make_proj(), _NOW)
        assert artifact is not None

    def test_rre_build_bridge_com_limitacao_clima_adiciona_nota(self):
        """Issue #124: quando Resultado.limitacao_clima_n4 é passado, o artefato
        BridgeWaterfall expõe a limitação conhecida (gap diagnosticado, não cobrado)."""
        mod = self._load()
        bridge = {
            "nivel_1_catalogo_base": 1_000_000,
            "nivel_2_catalogo_escalado": 1_050_000,
            "nivel_3_catalogo_normalizado": 1_020_000,
            "nivel_4_operacional": 1_040_000,
            "status_alerta": "AMARELO",
        }
        limitacao = MagicMock(
            gap_praticabilidade_abs=7_000.0,
            cobrado_no_custo_operacional=False,
            mensagem="Custo climático diagnosticado mas não cobrado (ADR-148/ADR-082-cons, issue #124).",
        )
        waterfall = mod._rre_build_bridge_waterfall(bridge, limitacao)
        artifact, _validacao = mod._rre_build_bridge(bridge, _make_proj(), _NOW, limitacao)
        assert artifact.payload.model_dump(mode="json")["limitacao_clima_n4"] == waterfall["limitacao_clima_n4"]
        nota = waterfall["limitacao_clima_n4"]
        assert nota["gap_praticabilidade_abs"] == 7_000.0
        assert nota["cobrado_no_custo_operacional"] is False
        assert "ADR-148" in nota["mensagem"]

        # e o wiring completo (_rre_build_bridge) segue gerando artefato/validação
        artifact, _validacao = mod._rre_build_bridge(bridge, _make_proj(), _NOW, limitacao)
        assert artifact is not None



# ─── application/skills/manifests/09/_skill_helpers_executivo.py ─────────────


class TestSkillHelpersExecutivo:
    def test_module_importable(self):
        import importlib.util
        import os
        from pathlib import Path as _Path

        base = str(_Path(__file__).resolve().parents[4] / "src/concilium/application/skills/manifests")
        target = os.path.join(base, "09-relatorio-e-artefatos", "_skill_helpers_executivo.py")
        if os.path.exists(target):
            spec = importlib.util.spec_from_file_location("_skill_helpers_executivo", target)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            assert hasattr(mod, "_rre_get_margin_status")



