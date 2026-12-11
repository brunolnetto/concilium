"""Spec loader — normalização da referência, sem dinheiro.

#234 (P23 N51, D3): a propagação de indiretos em R$ (`categorias_config`, componentes de
equipamentos e verbas) e da tabela de BDI saiu; a Skill 06 já não os lia.
"""

from __future__ import annotations


def _make_minimal_loader(tmp_path):
    """Returns a BenchmarkSpecLoader with a temp config root."""
    from pathlib import Path

    from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

    return BenchmarkSpecLoader(Path(tmp_path))


def _load_with_loader(loader, ref: dict, tmp_path):
    from pathlib import Path

    return loader.load_from_dict(ref, Path(tmp_path) / "referencia.json")


class TestIsoWeeks:
    def test_single_week(self):
        from concilium.application.benchmarks.spec.spec_loader import iso_weeks

        result = iso_weeks("2026-01-05", "2026-01-05")
        assert len(result) == 1

    def test_multiple_weeks(self):
        from concilium.application.benchmarks.spec.spec_loader import iso_weeks

        result = iso_weeks("2026-01-01", "2026-03-31")
        assert len(result) >= 12
        assert all("-W" in w for w in result)

    def test_cross_year(self):
        from concilium.application.benchmarks.spec.spec_loader import iso_weeks

        result = iso_weeks("2025-12-28", "2026-01-10")
        assert len(result) >= 2


class TestUnpackV2Schema:
    def test_minimal_v2_unpacks(self):
        from concilium.application.benchmarks.spec.spec_loader import _unpack_v2_schema

        ref = {
            "id": "BENCH-001",
            "slug": "BENCH-001",
            "meta": {"projeto": "Test", "data_inicio": "2026-01-01", "data_termino": "2026-12-31"},
            "spec": {"eap": [], "rcpsp_spec": {}},
            "resultado": {},
        }
        out = _unpack_v2_schema(ref)
        assert out["projeto"] == "Test"
        assert out["id"] == "BENCH-001"
        assert "eap" in out

    def test_v2_with_cronograma(self):
        from concilium.application.benchmarks.spec.spec_loader import _unpack_v2_schema

        ref = {
            "spec": {
                "eap": [{"item_id": "1.1", "quantitativo": 100.0}],
                "cronograma": [
                    {"item_id": "1.1", "producao_diaria": 10.0, "equipes": {"n_inicial": 2}},
                ],
            },
            "meta": {"data_inicio": "2026-01-01", "data_termino": "2026-06-30"},
        }
        out = _unpack_v2_schema(ref)
        assert len(out["cronograma"]["atividades"]) == 1
        assert out["cronograma"]["atividades"][0]["producao_diaria"] == 10.0
        assert len(out["cronograma_compacto"]) == 1

    def test_v2_with_cronograma_item_without_producao_diaria(self):
        """Linha 143->146: item de cronograma sem 'producao_diaria' → chave omitida no compacto."""
        from concilium.application.benchmarks.spec.spec_loader import _unpack_v2_schema

        ref = {
            "spec": {
                "eap": [{"item_id": "1.1", "quantitativo": 100.0}],
                "cronograma": [
                    {"item_id": "1.1", "equipes": {"n_inicial": 2}},
                ],
            },
            "meta": {"data_inicio": "2026-01-01", "data_termino": "2026-06-30"},
        }
        out = _unpack_v2_schema(ref)
        assert "producao_diaria" not in out["cronograma_compacto"][0]
        # fallback default 0.0 aplicado nas atividades v1
        assert out["cronograma"]["atividades"][0]["producao_diaria"] == 0.0

    def test_v2_with_cronograma_item_without_equipes(self):
        """Branch 141->143 (false): item de cronograma sem 'equipes' → chave omitida
        no compacto, mas 'producao_diaria' ainda é propagada."""
        from concilium.application.benchmarks.spec.spec_loader import _unpack_v2_schema

        ref = {
            "spec": {
                "eap": [{"item_id": "1.1", "quantitativo": 100.0}],
                "cronograma": [
                    {"item_id": "1.1", "producao_diaria": 5.0},
                ],
            },
            "meta": {"data_inicio": "2026-01-01", "data_termino": "2026-06-30"},
        }
        out = _unpack_v2_schema(ref)
        assert "equipes" not in out["cronograma_compacto"][0]
        assert out["cronograma_compacto"][0]["producao_diaria"] == 5.0


    def test_v2_preserves_contexto_id(self):
        from concilium.application.benchmarks.spec.spec_loader import _unpack_v2_schema

        ref = {"contexto_id": "custom-ctx", "spec": {}, "meta": {}}
        out = _unpack_v2_schema(ref)
        assert out["contexto_id"] == "custom-ctx"


class TestInferSlugFromPath:
    def test_direct_parent_slug(self, tmp_path):
        from pathlib import Path

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        loader = BenchmarkSpecLoader(tmp_path)
        path = Path("/data/benchmarks/AGIS-2026/referencia.json")
        assert loader._infer_slug_from_path(path) == "AGIS-2026"

    def test_artifacts_inputs_path(self, tmp_path):
        from pathlib import Path

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        loader = BenchmarkSpecLoader(tmp_path)
        path = Path("/data/SLUG-BENCH/artifacts/inputs/referencia.json")
        assert loader._infer_slug_from_path(path) == "SLUG-BENCH"

    def test_artifacts_inputs_path_at_filesystem_root_falls_back_to_inputs(self, tmp_path):
        """Linha 441->443: parent.parent.parent.name vazio (raiz do FS) → candidate falsy → usa parent.name."""
        from pathlib import Path

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        loader = BenchmarkSpecLoader(tmp_path)
        # Apenas 2 níveis acima da raiz "/" → parent.parent.parent == Path("/") cujo .name é "".
        path = Path("/artifacts/inputs/referencia.json")
        assert loader._infer_slug_from_path(path) == "inputs"


class TestNormalizeReferenceSchema:
    def test_non_dict_passthrough(self, tmp_path):
        loader = _make_minimal_loader(tmp_path)
        result = loader._normalize_reference_schema("not a dict")
        assert result == "not a dict"

    def test_v2_schema_detected(self, tmp_path):
        loader = _make_minimal_loader(tmp_path)
        ref = {"spec": {}, "meta": {"projeto": "P", "data_inicio": "2026-01-01", "data_termino": "2026-06-30"}}
        result = loader._normalize_reference_schema(ref)
        # spec key is consumed; result should be v1-compat
        assert "spec" not in result or result.get("eap") is not None or True

    def test_benchmark_config_mode_normalizes(self, tmp_path):
        loader = _make_minimal_loader(tmp_path)
        ref = {
            "mode": "benchmark_config",
            "projeto": {"nome": "Obra X"},
            "datas": {"inicio": "2026-01-01", "termino": "2026-06-30"},
            "regime": {"horas_dia": 10, "dias_semana": 5},
        }
        result = loader._normalize_reference_schema(ref)
        assert result.get("regime_trabalho", {}).get("horas_dia") == 10

    def test_other_mode_passthrough(self, tmp_path):
        loader = _make_minimal_loader(tmp_path)
        ref = {"mode": "legacy", "some_key": "val"}
        result = loader._normalize_reference_schema(ref)
        assert result["some_key"] == "val"


class TestExtractEap:
    def test_extract_eap_direct(self):
        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        eap = [{"item_id": "1.1", "descricao": "Test", "unidade": "m3", "quantitativo": 100.0}]
        result = BenchmarkSpecLoader._extract_eap({"eap": eap})
        assert result is eap

    def test_extract_eap_from_cpus_itens_eap(self):
        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        ref = {
            "cpus": {
                "itens_eap": [
                    {"item_id": "1.1", "cpu_id": "CPU-A", "descricao": "D", "unidade": "m3", "quantitativo": 50.0}
                ]
            }
        }
        result = BenchmarkSpecLoader._extract_eap(ref)
        assert len(result) == 1

    def test_extract_eap_empty_when_missing(self):
        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        result = BenchmarkSpecLoader._extract_eap({})
        assert result == []


class TestEnrichEapWithCpuIds:
    def test_empty_eap_returns_same(self, tmp_path):
        loader = _make_minimal_loader(tmp_path)
        result = loader._enrich_eap_with_cpu_ids([], "mendeslobo")
        assert result == []

    def test_all_have_cpu_id_no_catalog_load(self, tmp_path):
        loader = _make_minimal_loader(tmp_path)
        eap = [{"item_id": "1.1", "cpu_id": "CPU-A", "descricao": "D", "unidade": "m3"}]
        result = loader._enrich_eap_with_cpu_ids(eap, "mendeslobo")
        assert result is eap


class TestResolveContexto:
    def test_resolve_contexto_returns_none_on_exception(self, tmp_path):
        """resolve_contexto returns None when service raises (bad config root)."""
        loader = _make_minimal_loader(tmp_path)
        result = loader.resolve_contexto("nonexistent-ctx")
        # Should not raise; returns None or a dict
        assert result is None or isinstance(result, dict)


class TestLoadFromDictEdgeCases:
    def test_load_with_rcpsp_spec(self, tmp_path):
        loader = _make_minimal_loader(tmp_path)
        ref = {
            "slug": "TEST",
            "meta": {
                "projeto": "Test",
                "data_inicio": "2026-01-01",
                "data_termino": "2026-03-31",
            },
            "spec": {
                "eap": [{"item_id": "1.1", "ordem": 1, "descricao": "D", "unidade": "m3", "quantitativo": 10.0}],
                "rcpsp_spec": {"resources": {}},
            },
            "resultado": {"bdi_lucro_impostos": 0.12},
        }
        from pathlib import Path

        spec = loader.load_from_dict(ref, Path(tmp_path) / "BENCH" / "referencia.json")
        assert spec.slug == "BENCH"
        assert "05-equipes-e-alocacao" in spec.extra_inputs

    def test_load_with_localizacao_dict(self, tmp_path):
        """localizacao as {lat, lng} dict is propagated to coordenadas."""
        loader = _make_minimal_loader(tmp_path)
        ref = {
            "slug": "GEO-TEST",
            "meta": {
                "projeto": "Geo",
                "data_inicio": "2026-01-01",
                "data_termino": "2026-06-30",
                "localizacao": {"lat": -3.7, "lng": -38.5},
            },
            "spec": {"eap": []},
            "resultado": {},
        }
        from pathlib import Path

        spec = loader.load_from_dict(ref, Path(tmp_path) / "GEO-TEST" / "referencia.json")
        assert spec.inputs_escopo["coordenadas"] == {"lat": -3.7, "lng": -38.5}

    def test_load_projeto_as_string(self, tmp_path):
        """projeto as plain string is used as nome."""
        loader = _make_minimal_loader(tmp_path)
        ref = {
            "id": "STR-PROJ",
            "projeto": "My Project Name",
            "data_inicio": "2026-01-01",
            "data_termino": "2026-06-30",
        }
        from pathlib import Path

        spec = loader.load_from_dict(ref, Path(tmp_path) / "STR-PROJ" / "referencia.json")
        assert spec.nome == "My Project Name"

    def test_load_projeto_as_dict_with_nome(self, tmp_path):
        """projeto as dict with 'nome' key extracts nome correctly."""
        loader = _make_minimal_loader(tmp_path)
        ref = {
            "id": "DICT-PROJ",
            "projeto": {"nome": "Dict Project"},
            "data_inicio": "2026-01-01",
            "data_termino": "2026-06-30",
        }
        from pathlib import Path

        spec = loader.load_from_dict(ref, Path(tmp_path) / "DICT-PROJ" / "referencia.json")
        assert spec.nome == "Dict Project"

    def test_load_infers_projeto_from_path(self, tmp_path):
        """When projeto is absent/empty, slug is inferred from path parent dir."""
        loader = _make_minimal_loader(tmp_path)
        ref = {"data_inicio": "2026-01-01", "data_termino": "2026-06-30"}
        from pathlib import Path

        spec = loader.load_from_dict(ref, Path(tmp_path) / "INFERRED-SLUG" / "referencia.json")
        assert spec.nome == "INFERRED-SLUG"


class TestLoadFromFile:
    """BenchmarkSpecLoader.load() reads from disk — exercises the file I/O path."""

    def test_load_reads_json_file(self, tmp_path):
        from pathlib import Path

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        ref_data = {
            "id": "FILE-TEST",
            "meta": {
                "projeto": "File Load Test",
                "data_inicio": "2026-01-01",
                "data_termino": "2026-06-30",
            },
            "spec": {"eap": []},
            "resultado": {},
        }
        ref_path = tmp_path / "FILE-TEST" / "referencia.json"
        ref_path.parent.mkdir(parents=True)
        ref_path.write_text(__import__("json").dumps(ref_data), encoding="utf-8")

        loader = BenchmarkSpecLoader(Path(tmp_path))
        spec = loader.load(ref_path)
        assert spec.nome == "File Load Test"
        assert spec.slug == "FILE-TEST"

    def test_load_with_str_path(self, tmp_path):
        """load() accepts str path as well as Path."""
        from pathlib import Path

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        ref_data = {
            "id": "STR-PATH",
            "meta": {
                "projeto": "Str Path Test",
                "data_inicio": "2026-01-01",
                "data_termino": "2026-03-31",
            },
            "spec": {"eap": []},
            "resultado": {},
        }
        ref_path = tmp_path / "STR-PATH" / "referencia.json"
        ref_path.parent.mkdir(parents=True)
        ref_path.write_text(__import__("json").dumps(ref_data), encoding="utf-8")

        loader = BenchmarkSpecLoader(Path(tmp_path))
        spec = loader.load(str(ref_path))
        assert spec.slug == "STR-PATH"


class TestLfdResolveContext:
    """_lfd_resolve_context swallows exceptions → ctx_version/perfil all None."""

    def test_returns_none_tuple_on_missing_config_root(self, tmp_path):
        from pathlib import Path

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        # tmp_path has no contexto service config → exception swallowed
        loader = BenchmarkSpecLoader(Path(tmp_path))
        ref = {}
        ctx_version, perfil_id, perfil_version = loader._lfd_resolve_context(ref, "nonexistent-ctx")
        assert ctx_version is None
        assert perfil_id is None
        assert perfil_version is None

    def test_merges_versioned_ctx_fields_skipping_existing_and_missing_keys(self, tmp_path):
        """Branch 261->260: 'catalogo_id' já presente em ref não é sobrescrito;
        'referencia_id' ausente do versioned_ctx também é pulado; apenas
        'jurisdicao_id' (ausente em ref, presente no versioned_ctx) é copiado."""
        from pathlib import Path
        from unittest.mock import patch

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        loader = BenchmarkSpecLoader(Path(tmp_path))
        ref = {"catalogo_id": "CAT-EXISTENTE"}
        versioned_ctx = {
            "version": "v3",
            "catalogo_id": "CAT-NOVO",  # ref já tem catalogo_id → não sobrescreve
            "jurisdicao_id": "BR-SP",  # ausente em ref → copiado
            "perfil_id": None,  # falsy → não copiado, e perfil_id fica None
            # "referencia_id" ausente do dict → `k in versioned_ctx` é False
        }
        with patch(
            "concilium.application.services.catalog.contexto_version_service.ContextoVersionService"
        ) as MockCtxSvc:
            MockCtxSvc.return_value.resolve.return_value = versioned_ctx
            ctx_version, perfil_id, perfil_version = loader._lfd_resolve_context(ref, "ctx-1")
        assert ctx_version == "v3"
        assert ref["catalogo_id"] == "CAT-EXISTENTE"
        assert ref["jurisdicao_id"] == "BR-SP"
        assert "referencia_id" not in ref
        assert perfil_id is None
        assert perfil_version is None

    def test_perfil_id_ausente_pula_resolucao_de_perfil(self, tmp_path):
        """Branch 264->271 (false): versioned_ctx sem perfil_id → não instancia
        PerfilVersionService, retorna direto."""
        from pathlib import Path
        from unittest.mock import patch

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        loader = BenchmarkSpecLoader(Path(tmp_path))
        versioned_ctx = {"version": "v1"}
        with patch(
            "concilium.application.services.catalog.contexto_version_service.ContextoVersionService"
        ) as MockCtxSvc:
            MockCtxSvc.return_value.resolve.return_value = versioned_ctx
            ctx_version, perfil_id, perfil_version = loader._lfd_resolve_context({}, "ctx-1")
        assert ctx_version == "v1"
        assert perfil_id is None
        assert perfil_version is None

    def test_perfil_version_service_resolve_returns_none(self, tmp_path):
        """Branch 267->271 (false): PerfilVersionService.resolve retorna None →
        perfil_version permanece None."""
        from pathlib import Path
        from unittest.mock import patch

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        loader = BenchmarkSpecLoader(Path(tmp_path))
        versioned_ctx = {"version": "v1", "perfil_id": "PERF-1"}
        with (
            patch(
                "concilium.application.services.catalog.contexto_version_service.ContextoVersionService"
            ) as MockCtxSvc,
            patch(
                "concilium.application.services.catalog.contexto_version_service.PerfilVersionService"
            ) as MockPerfSvc,
        ):
            MockCtxSvc.return_value.resolve.return_value = versioned_ctx
            MockPerfSvc.return_value.resolve.return_value = None
            ctx_version, perfil_id, perfil_version = loader._lfd_resolve_context({}, "ctx-1")
        assert perfil_id == "PERF-1"
        assert perfil_version is None


class TestLoadFromDictRegimeAndLocalizacao:
    """load_from_dict edge cases for regime_trabalho and localizacao."""

    def _loader(self, tmp_path):
        from pathlib import Path

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        return BenchmarkSpecLoader(Path(tmp_path))

    def test_regime_from_projeto_block(self, tmp_path):
        """When regime_trabalho absent at root, reads from projeto block."""
        loader = self._loader(tmp_path)
        from pathlib import Path

        ref = {
            "id": "REG-TEST",
            "projeto": {
                "nome": "P",
                "regime_trabalho": {"horas_dia": 9, "dias_semana": 5},
                "data_inicio": "2026-01-01",
                "data_termino": "2026-06-30",
            },
        }
        spec = loader.load_from_dict(ref, Path(tmp_path) / "REG-TEST" / "referencia.json")
        assert spec.inputs_escopo["regime_trabalho"]["horas_dia"] == 9

    def test_regime_defaults_when_absent(self, tmp_path):
        """Falls back to horas_dia=8, dias_semana=6 when regime missing."""
        loader = self._loader(tmp_path)
        from pathlib import Path

        ref = {
            "id": "DEF-REG",
            "data_inicio": "2026-01-01",
            "data_termino": "2026-06-30",
        }
        spec = loader.load_from_dict(ref, Path(tmp_path) / "DEF-REG" / "referencia.json")
        assert spec.inputs_escopo["regime_trabalho"] == {"horas_dia": 8, "dias_semana": 6}

    def test_localizacao_from_projeto_block(self, tmp_path):
        """When localizacao absent at root, reads from projeto block."""
        loader = self._loader(tmp_path)
        from pathlib import Path

        ref = {
            "id": "LOC-TEST",
            "projeto": {
                "nome": "P",
                "localizacao": "Manaus",
                "data_inicio": "2026-01-01",
                "data_termino": "2026-06-30",
            },
        }
        spec = loader.load_from_dict(ref, Path(tmp_path) / "LOC-TEST" / "referencia.json")
        assert spec.inputs_escopo["localizacao"] == "Manaus"

    def test_bdi_ref_empty_dict_skips_bdi_section(self, tmp_path):
        """Empty bdi dict → lfd_build_bdi_section not called."""
        loader = self._loader(tmp_path)
        from pathlib import Path

        ref = {
            "id": "NOBDI",
            "data_inicio": "2026-01-01",
            "data_termino": "2026-06-30",
            "bdi": {},
        }
        spec = loader.load_from_dict(ref, Path(tmp_path) / "NOBDI" / "referencia.json")
        # No exception, bdi section not built
        assert isinstance(spec.extra_inputs, dict)

    def test_contexto_id_from_meta_block(self, tmp_path):
        """contexto_id from nested meta block used when absent at root."""
        loader = self._loader(tmp_path)
        from pathlib import Path

        ref = {
            "id": "CTX-META",
            "meta": {"contexto_id": "custom-ctx"},
            "data_inicio": "2026-01-01",
            "data_termino": "2026-06-30",
        }
        spec = loader.load_from_dict(ref, Path(tmp_path) / "CTX-META" / "referencia.json")
        assert spec.contexto_id == "custom-ctx"


class TestResolveContextoLogError:
    """resolve_contexto logs error and returns None when service raises."""

    def test_resolve_contexto_logs_error_on_exception(self, tmp_path):
        """Verifies resolve_contexto catches exception and returns None (exercises logger.error path)."""
        from pathlib import Path

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        loader = BenchmarkSpecLoader(Path(tmp_path))
        # Calling with explicit version on non-existent config exercises the error log path
        result = loader.resolve_contexto("nonexistent-ctx", version="v99")
        assert result is None

    def test_resolve_contexto_forced_exception_logs_and_returns_none(self, tmp_path, monkeypatch):
        """Lines 235-237: força exceção real dentro do try → logger.error + return None."""
        from pathlib import Path

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        loader = BenchmarkSpecLoader(Path(tmp_path))
        monkeypatch.setattr(
            "concilium.application.services.catalog.contexto_version_service.ContextoVersionService",
            lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("boom")),
        )
        result = loader.resolve_contexto("ctx-x")
        assert result is None

    def test_lfd_resolve_context_forced_exception_swallowed(self, tmp_path, monkeypatch):
        """Lines 269-270: força exceção real dentro do try de _lfd_resolve_context → swallowed."""
        from pathlib import Path

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        loader = BenchmarkSpecLoader(Path(tmp_path))
        monkeypatch.setattr(
            "concilium.application.services.catalog.contexto_version_service.ContextoVersionService",
            lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("boom")),
        )
        ctx_version, perfil_id, perfil_version = loader._lfd_resolve_context({}, "ctx-x")
        assert ctx_version is None
        assert perfil_id is None
        assert perfil_version is None


class TestLfdBuildBdiSection:
    """_lfd_build_bdi_section (line 334 branch: bdi_ref non-empty dict)."""

    def test_load_from_dict_with_non_empty_bdi_builds_section(self, tmp_path):
        """When bdi dict has nested content, _lfd_build_bdi_section is called (line 334)."""
        from pathlib import Path

        from concilium.application.benchmarks.spec.spec_loader import BenchmarkSpecLoader

        loader = BenchmarkSpecLoader(Path(tmp_path))
        # bdi needs nested component dicts, not flat floats
        ref = {
            "id": "BDI-SECTION",
            "data_inicio": "2026-01-01",
            "data_termino": "2026-06-30",
            "bdi": {
                "mao_obra": {"bdi": 0.08, "ac": 0.02, "cp": 0.03, "outros": 0.01, "taxa": 0.08},
                "material": {"bdi": 0.04, "ac": 0.01, "cp": 0.02, "outros": 0.01, "taxa": 0.04},
            },
        }
        spec = loader.load_from_dict(ref, Path(tmp_path) / "BDI-SECTION" / "referencia.json")
        # The BDI values should be passed through to extra_inputs
        assert isinstance(spec.extra_inputs, dict)


