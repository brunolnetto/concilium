"""Tests for small-gap files: benchmark repository port, week_sequence, config mixin,
permission_guard, rate_limit, jwt_auth, replan MCP tool."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

# ─── presentation/mcp/tools/replan.py (missing lines 122-129, 145-146) ────────


class TestReplanMcpTool:
    def _register_tools(self, monkeypatch, tmp_path):
        import importlib

        config_dir = tmp_path / "config"
        config_dir.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv("CONCILIUM__CONFIG_ROOT", str(config_dir))
        from mcp.server.fastmcp import FastMCP

        mod = importlib.import_module("concilium.presentation.mcp.tools.replan")
        server = FastMCP("test-replan")
        mod.register(server)
        tools: dict = {}
        for t in server._tool_manager.list_tools():
            fn = getattr(t, "fn", None) or getattr(t, "func", None)
            tools[t.name] = fn
        return tools

    def _make_flat_store(self, canonical):
        store = MagicMock()
        store.escopo.side_effect = RuntimeError("sem escopos")
        store.load_canonical.return_value = canonical
        return store

    def test_simular_cenario_no_canonical(self, monkeypatch, tmp_path):
        tools = self._register_tools(monkeypatch, tmp_path)
        store = self._make_flat_store(None)
        with patch("concilium.presentation.mcp._context._project", return_value=store):
            result = tools["simular_cenario_replan"](project_id="proj-1", tipo="lever_adjust", parametros={})
        assert "erro" in result

    def _fake_service(self, calls: list):
        service = MagicMock()

        def evaluate(project_id, version, alavanca):
            calls.append((project_id, version, alavanca))
            return {"status": "AVALIADO", "alavanca": alavanca}

        service.evaluate_counterfactual.side_effect = evaluate
        return lambda: service

    def test_simular_cenario_other_type_goes_to_n30_as_is(self, monkeypatch, tmp_path):
        """N32.1: any tipo other than lever_adjust is the N29 lever itself (N30 refuses unknown ones)."""
        tools = self._register_tools(monkeypatch, tmp_path)
        store = self._make_flat_store(MagicMock(resultado=None))
        store.current_version.return_value = "v1"
        calls: list = []
        with (
            patch("concilium.presentation.mcp._context._project", return_value=store),
            patch("concilium.presentation.mcp.tools.replan._pipeline_service", self._fake_service(calls)),
        ):
            result = tools["simular_cenario_replan"](
                project_id="proj-1", tipo="inicio", parametros={"deslocamento_dias": 28})
        assert calls == [("proj-1", "v1", {"tipo": "inicio", "parametros": {"deslocamento_dias": 28}})]
        assert result["contrafactual"]["status"] == "AVALIADO"

    def test_simular_cenario_exception(self, monkeypatch, tmp_path):
        tools = self._register_tools(monkeypatch, tmp_path)
        with patch(
            "concilium.presentation.mcp._context._project",
            side_effect=RuntimeError("boom"),
        ):
            result = tools["simular_cenario_replan"](project_id="proj-1", tipo="lever_adjust", parametros={})
        assert "erro" in result

    def test_simular_cenario_active_plan_has_no_run_version(self, monkeypatch, tmp_path):
        """Escopo -> plano ativo: the canonical shows, but N30 needs a run version (SEM_RUN)."""
        tools = self._register_tools(monkeypatch, tmp_path)
        canonical = MagicMock(ponto_equilibrio=[], resultado=None, projeto=None)
        active = MagicMock(plano_id="v1")
        plano = MagicMock()
        plano.load_canonical.return_value = canonical
        es = MagicMock()
        es.active_plan.return_value = active
        es.plan.return_value = plano
        store = MagicMock()
        store.escopo.return_value = es
        calls: list = []
        with (
            patch("concilium.presentation.mcp._context._project", return_value=store),
            patch("concilium.presentation.mcp.tools.escopo._resolve_escopo_id", return_value="default"),
            patch("concilium.presentation.mcp.tools.replan._pipeline_service", self._fake_service(calls)),
        ):
            result = tools["simular_cenario_replan"](
                project_id="proj-1", tipo="lever_adjust", parametros={"horas_dia": 9})
        assert result["contrafactual"]["motivos"][0]["code"] == "SEM_RUN" and calls == []
        assert result["financeiro_exato_atual"]["status"] == "NAO_AVALIADO"
        store.load_canonical.assert_not_called()

    def test_simular_cenario_no_active_plan_falls_back_to_flat_version(self, monkeypatch, tmp_path):
        """es.active_plan() None -> flat canonical; the app call becomes the jornada lever on its version."""
        tools = self._register_tools(monkeypatch, tmp_path)
        es = MagicMock()
        es.active_plan.return_value = None
        store = MagicMock()
        store.escopo.return_value = es
        store.load_canonical.return_value = MagicMock(ponto_equilibrio=[], resultado=None, projeto=None)
        store.current_version.return_value = "v2"
        calls: list = []
        with (
            patch("concilium.presentation.mcp._context._project", return_value=store),
            patch("concilium.presentation.mcp.tools.escopo._resolve_escopo_id", return_value="default"),
            patch("concilium.presentation.mcp.tools.replan._pipeline_service", self._fake_service(calls)),
        ):
            result = tools["simular_cenario_replan"](
                project_id="proj-1", tipo="lever_adjust",
                parametros={"fator_equipes": 1.0, "horas_dia": 9, "dias_semana": 6})
        lever = {"tipo": "jornada", "parametros": {"horas_dia": 9, "dias_semana": 6}}
        assert calls == [("proj-1", "v2", lever)] and result["alavanca"] == lever
        store.load_canonical.assert_called_once()

    def test_simular_cenario_crew_factor_and_empty_call_do_not_rerun(self, monkeypatch, tmp_path):
        tools = self._register_tools(monkeypatch, tmp_path)
        store = self._make_flat_store(MagicMock(resultado=None))
        store.current_version.return_value = "v1"
        calls: list = []
        with (
            patch("concilium.presentation.mcp._context._project", return_value=store),
            patch("concilium.presentation.mcp.tools.replan._pipeline_service", self._fake_service(calls)),
        ):
            crew = tools["simular_cenario_replan"](
                project_id="proj-1", tipo="lever_adjust", parametros={"fator_equipes": 1.5, "horas_dia": 9})
            empty = tools["simular_cenario_replan"](project_id="proj-1", tipo="lever_adjust", parametros={})
        assert calls == []
        assert crew["contrafactual"]["motivos"][0]["code"] == "ALAVANCA_SEM_TRANSFORMACAO"
        assert empty["contrafactual"]["motivos"][0]["code"] == "PARAMETRO_INVALIDO"
        assert "ponto_equilibrio" not in crew and "financeiro_exato_estimado" not in crew

    def test_ui_metas_missing_tool_is_skipped_silently(self, monkeypatch, tmp_path):
        """register(): se 'simular_cenario_replan' não estiver no tool_manager, o loop apenas pula."""
        import importlib

        from mcp.server.fastmcp import FastMCP

        config_dir = tmp_path / "config"
        config_dir.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv("CONCILIUM__CONFIG_ROOT", str(config_dir))
        mod = importlib.import_module("concilium.presentation.mcp.tools.replan")

        class _NoneForReplan(dict):
            def get(self, key, default=None):
                if key == "simular_cenario_replan":
                    return None
                return super().get(key, default)

        server = FastMCP("test-replan-ui-metas-missing")
        server._tool_manager._tools = _NoneForReplan()

        mod.register(server)  # should not raise

    def test_ui_metas_exception_setting_meta_is_swallowed(self, monkeypatch, tmp_path):
        """register(): exceção ao atribuir tool.meta é silenciada."""
        import importlib

        from mcp.server.fastmcp import FastMCP

        config_dir = tmp_path / "config"
        config_dir.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv("CONCILIUM__CONFIG_ROOT", str(config_dir))
        mod = importlib.import_module("concilium.presentation.mcp.tools.replan")

        class _RaisingMetaTool:
            @property
            def meta(self):
                return None

            @meta.setter
            def meta(self, value):
                raise RuntimeError("cannot set meta")

        class _RaisingForReplan(dict):
            def get(self, key, default=None):
                if key == "simular_cenario_replan":
                    return _RaisingMetaTool()
                return super().get(key, default)

        server = FastMCP("test-replan-ui-metas-raise")
        server._tool_manager._tools = _RaisingForReplan()

        mod.register(server)  # should not raise


class TestConsultarPontoEquilibrio:
    """consultar_ponto_equilibrio — tabela equipe-a-equipe não-interativa (ADR-162 P1)."""

    def _register_tools(self, monkeypatch, tmp_path):
        import importlib

        config_dir = tmp_path / "config"
        config_dir.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv("CONCILIUM__CONFIG_ROOT", str(config_dir))
        from mcp.server.fastmcp import FastMCP

        mod = importlib.import_module("concilium.presentation.mcp.tools.replan")
        server = FastMCP("test-replan-pe")
        mod.register(server)
        tools: dict = {}
        for t in server._tool_manager.list_tools():
            fn = getattr(t, "fn", None) or getattr(t, "func", None)
            tools[t.name] = fn
        return tools

    def _make_flat_store(self, canonical):
        store = MagicMock()
        store.escopo.side_effect = RuntimeError("sem escopos")
        store.load_canonical.return_value = canonical
        return store



    def test_consultar_ponto_equilibrio_no_canonical(self, monkeypatch, tmp_path):
        tools = self._register_tools(monkeypatch, tmp_path)
        store = self._make_flat_store(None)
        with patch("concilium.presentation.mcp._context._project", return_value=store):
            result = tools["consultar_ponto_equilibrio"](project_id="proj-1")
        assert "erro" in result

    def test_consultar_ponto_equilibrio_exception(self, monkeypatch, tmp_path):
        tools = self._register_tools(monkeypatch, tmp_path)
        with patch(
            "concilium.presentation.mcp._context._project",
            side_effect=RuntimeError("boom"),
        ):
            result = tools["consultar_ponto_equilibrio"](project_id="proj-1")
        assert "erro" in result

    def test_consultar_ponto_equilibrio_resolve_via_escopo_ativo(self, monkeypatch, tmp_path):
        tools = self._register_tools(monkeypatch, tmp_path)
        pe = MagicMock(
            item_id="ITEM-1",
            custo_venda_cpu=100.0,
            custo_fixo_equipe=80.0,
            pu_catalogo_unitario=1.0,
            pu_operacional_unitario=0.8,
        )
        canonical = MagicMock(eap=[], ponto_equilibrio=[pe])
        active = MagicMock(plano_id="v1")
        plano = MagicMock()
        plano.load_canonical.return_value = canonical
        es = MagicMock()
        es.active_plan.return_value = active
        es.plan.return_value = plano
        store = MagicMock()
        store.escopo.return_value = es
        with (
            patch("concilium.presentation.mcp._context._project", return_value=store),
            patch("concilium.presentation.mcp.tools.escopo._resolve_escopo_id", return_value="default"),
        ):
            result = tools["consultar_ponto_equilibrio"](project_id="proj-1")
        assert result["ponto_equilibrio"]["status"] == "NOT_EVALUATED"
        assert "equipes" not in result
        store.load_canonical.assert_not_called()

    def test_consultar_ponto_equilibrio_no_active_plan_falls_back_to_flat(self, monkeypatch, tmp_path):
        tools = self._register_tools(monkeypatch, tmp_path)
        canonical = MagicMock(eap=[], ponto_equilibrio=[])
        es = MagicMock()
        es.active_plan.return_value = None
        store = MagicMock()
        store.escopo.return_value = es
        store.load_canonical.return_value = canonical
        with (
            patch("concilium.presentation.mcp._context._project", return_value=store),
            patch("concilium.presentation.mcp.tools.escopo._resolve_escopo_id", return_value="default"),
        ):
            result = tools["consultar_ponto_equilibrio"](project_id="proj-1")
        assert result["ponto_equilibrio"]["schema"] == "concilium.exact-break-even.v1"
        assert result["ponto_equilibrio"]["status"] == "NOT_EVALUATED"
        store.load_canonical.assert_called_once()

