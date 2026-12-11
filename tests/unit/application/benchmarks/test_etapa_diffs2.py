"""Tests for application/benchmarks/analysis/etapa_diffs.py."""

from __future__ import annotations


class TestCes03Helpers:


    def test_compare_item_no_diffs(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _ces03_compare_item

        can = {"funcoes": [1, 2], "equipamentos": [1], "custo_total": 100.0}
        ref = {"funcoes": [1, 2], "equipamentos": [1], "custo_total": 100.0}
        diffs = _ces03_compare_item("A1", can, ref)
        assert diffs == []

    def test_compare_item_funcoes_diff(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _ces03_compare_item

        can = {"funcoes": [], "equipamentos": [], "custo_total": 0}
        ref = {"funcoes": [1, 2], "equipamentos": [], "custo_total": 100}
        diffs = _ces03_compare_item("A1", can, ref)
        assert any(d["campo"] == "funcoes_count" for d in diffs)
        assert any(d["severidade"] == "CRITICA" for d in diffs)

    def test_compare_item_equipamentos_diff(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _ces03_compare_item

        can = {"funcoes": [1], "equipamentos": [1, 2], "custo_total": 100}
        ref = {"funcoes": [1], "equipamentos": [1], "custo_total": 100}
        diffs = _ces03_compare_item("A1", can, ref)
        assert any(d["campo"] == "equipamentos_count" for d in diffs)


class TestCompareEquipesSkill05:
    def test_no_matching_items(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import compare_equipes_skill05

        can = [{"item_id": "A1", "funcoes": [], "equipamentos": [], "custo_total": 100}]
        ref = [{"item_id": "A2", "funcoes": [], "equipamentos": [], "custo_total": 100}]
        result = compare_equipes_skill05(can, ref)
        assert result == []

    def test_matching_items_no_diff(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import compare_equipes_skill05

        eq = {"item_id": "A1", "funcoes": [1], "equipamentos": [1], "custo_total": 100.0}
        result = compare_equipes_skill05([eq], [eq])
        assert result == []


class TestNormalizeRefEquipes:
    def test_list_passthrough(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_ref_equipes

        data = [{"item_id": "A1"}]
        result = _normalize_ref_equipes(data)
        assert result == data

    def test_dict_with_equipes_key(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_ref_equipes

        data = {"equipes": [{"item_id": "A1"}]}
        result = _normalize_ref_equipes(data)
        assert result == [{"item_id": "A1"}]

    def test_dict_with_detalhes_key(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_ref_equipes

        data = {"detalhes": [{"equipe_id": "E1"}]}
        result = _normalize_ref_equipes(data)
        assert isinstance(result, list)

    def test_non_dict_non_list(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_ref_equipes

        result = _normalize_ref_equipes("invalid")
        assert result == []


class TestPlanejamentoNaoAvaliado:
    def test_single_not_evaluated_entry_with_reasons(self):
        # P23 N53: o planejamento não carrega preço; a etapa 04 do diff não é avaliada.
        from concilium.application.benchmarks.analysis.etapa_diffs import planejamento_nao_avaliado

        (entry,) = planejamento_nao_avaliado()
        assert entry["severidade"] == "NAO_AVALIADO"
        assert entry["canonical"] is None and entry["referencia"] is None and entry["motivos"]


class TestCompareResultadoSkill06:
    """#221: exact price and total cost against the reference; no margin."""

    def test_not_evaluated_without_exact_view(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import compare_resultado_skill06

        (entry,) = compare_resultado_skill06({}, {})
        assert entry["severidade"] == "NAO_AVALIADO" and entry["motivos"]

    def test_with_diff_uses_exact_price_and_cost(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import compare_resultado_skill06
        from tests.support.exact_financial import canonical, evaluated_resultado

        model = canonical(evaluated_resultado(legacy={"margem_pct": 0.99}))
        ref = {"benchmark_confronto_referencia": {"preco_venda": 31.8, "custo_total": 20.0}}
        result = compare_resultado_skill06(model, ref)
        assert [d["campo"] for d in result] == ["custo"]  # price matches exactly (159/5 = 31.8)
        assert result[0]["delta"] == "11/2" and result[0]["canonical"] == "51/2"


class TestSummarize:
    def test_basic(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _summarize

        diffs = [{"campo": "custo", "severidade": "ALTA"}]
        result = _summarize(diffs)
        assert isinstance(result, str)
        assert "ALTA" in result

    def test_empty(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _summarize

        result = _summarize([])
        assert "0" in result  # "0 CRITICA, 0 ALTA, 0 MEDIA"


class TestFindBenchmarkHelpers:
    def test_find_benchmark_report_not_found(self, tmp_path):
        from concilium.application.benchmarks.analysis.etapa_diffs import _find_benchmark_report

        result = _find_benchmark_report("MISSING", tmp_path)
        assert result is None

    def test_find_benchmark_report_found(self, tmp_path):
        from concilium.application.benchmarks.analysis.etapa_diffs import _find_benchmark_report

        # Correct path: benchmarks/data/AGIS/audit/benchmark_report.json
        audit_dir = tmp_path / "benchmarks" / "data" / "AGIS" / "audit"
        audit_dir.mkdir(parents=True)
        (audit_dir / "benchmark_report.json").write_text('{"slug": "AGIS"}')
        result = _find_benchmark_report("AGIS", tmp_path)
        assert result is not None

    def test_find_reference_payload_not_found(self, tmp_path):
        from concilium.application.benchmarks.analysis.etapa_diffs import _find_reference_payload

        result = _find_reference_payload("MISSING", tmp_path)
        assert result is None

    def test_normalize_ref_equipes_empty_dict(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_ref_equipes

        result = _normalize_ref_equipes({})
        assert result == []


class TestNormalizeResultadoPairs:
    """Reference side only: (venda, custo); the margin was removed (#221)."""

    def test_basic(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_resultado_pairs

        ref = {"venda": {"total_com_bdi": 900}, "custo": {"total": 700}, "margem_pct": 0.18}
        assert _normalize_resultado_pairs(ref) == [("venda", 900.0), ("custo", 700.0)]

    def test_empty_and_none(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_resultado_pairs

        # P23 N51: valor ausente é None (não compara contra zero)
        assert _normalize_resultado_pairs({}) == [("venda", None), ("custo", None)]
        assert _normalize_resultado_pairs(None) == [("venda", None), ("custo", None)]

    def test_benchmark_confronto_ferramenta(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_resultado_pairs

        ref = {"benchmark_confronto_ferramenta": {"preco_venda": 1000, "custo_direto": 700, "custo_indireto": 100}}
        assert _normalize_resultado_pairs(ref) == [("venda", 1000.0), ("custo", 800.0)]

    def test_benchmark_confronto_referencia(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_resultado_pairs

        ref = {"benchmark_confronto_referencia": {"preco_venda": 2000, "custo_total": 1500}}
        assert _normalize_resultado_pairs(ref) == [("venda", 2000.0), ("custo", 1500.0)]


class TestNormalizeReferencePayload:
    def test_non_dict_returns_empty(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_reference_payload

        assert _normalize_reference_payload(None) == {}
        assert _normalize_reference_payload([]) == {}

    def test_already_normalized_passthrough(self):
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_reference_payload

        data = {"equipes": [], "planejamento": [], "resultado": {}}
        result = _normalize_reference_payload(data)
        assert result == data

    def test_agis_format_derives_no_indirects(self):
        """#234 (P23 N43): no float indirect stage, so the reference ADM..MOB keys are not compared."""
        from concilium.application.benchmarks.analysis.etapa_diffs import _normalize_reference_payload

        data = {
            "equipes_detalhadas": [],
            "planejamento_detalhado": [],
            "resultado": {},
            "rcpsp_spec": {"deadline_weeks": 52},
            "ADM": {"custo_fixo_mensal_total": 100.0, "custo_fixo_total": 0.0},
        }
        result = _normalize_reference_payload(data)
        assert "equipes" in result
        assert "indiretos" not in result


class TestGenerateDiffsForBenchmark:
    def test_returns_none_when_reference_payload_missing(self, tmp_path):
        from concilium.application.benchmarks.analysis.etapa_diffs import generate_diffs_for_benchmark

        result = generate_diffs_for_benchmark("MISSING_SLUG", tmp_path)
        assert result is None

    def test_returns_none_when_benchmark_report_missing(self, tmp_path):
        import json

        from concilium.application.benchmarks.analysis.etapa_diffs import generate_diffs_for_benchmark

        slug_u = "AGIS"
        ref_dir = tmp_path / "benchmarks" / "data" / slug_u
        ref_dir.mkdir(parents=True)
        (ref_dir / "referencia.json").write_text(json.dumps({"resultado": {}}))
        # Nenhum benchmark_report.json criado.

        result = generate_diffs_for_benchmark(slug_u, tmp_path)
        assert result is None


class TestFindBenchmarkReportFallback:
    def test_fallback_benchmark_json_at_root(self, tmp_path):
        from concilium.application.benchmarks.analysis.etapa_diffs import _find_benchmark_report

        p = tmp_path / "benchmark_agis.json"
        p.write_text('{"slug": "AGIS"}')
        result = _find_benchmark_report("AGIS", tmp_path)
        assert result == p

    def test_organized_path_preferred_over_fallback(self, tmp_path):
        from concilium.application.benchmarks.analysis.etapa_diffs import _find_benchmark_report

        fallback = tmp_path / "benchmark_agis.json"
        fallback.write_text('{"fallback": true}')
        organized = tmp_path / "benchmarks" / "data" / "AGIS" / "artifacts" / "outputs" / "benchmark_report.json"
        organized.parent.mkdir(parents=True)
        organized.write_text('{"organized": true}')
        result = _find_benchmark_report("AGIS", tmp_path)
        assert result == organized


class TestFindReferencePayload:
    def test_finds_iteracao_referencias_at_root_bench(self, tmp_path):
        from concilium.application.benchmarks.analysis.etapa_diffs import _find_reference_payload

        path = tmp_path / "benchmarks" / "data" / "AGIS" / "iteracao_referencias_agis.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}")
        result = _find_reference_payload("AGIS", tmp_path)
        assert result == path

    def test_finds_referencia_json_at_data_slug(self, tmp_path):
        from concilium.application.benchmarks.analysis.etapa_diffs import _find_reference_payload

        path = tmp_path / "benchmarks" / "data" / "AGIS" / "referencia.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}")
        result = _find_reference_payload("AGIS", tmp_path)
        assert result == path


class TestGdfbLoadCanonical:
    def test_returns_empty_when_no_projetos_dir(self, tmp_path):
        from concilium.application.benchmarks.analysis.etapa_diffs import _gdfb_load_canonical

        bench = {"projeto": "MyProject"}
        result = _gdfb_load_canonical(bench, tmp_path)
        assert result == {}

    def test_skips_non_directory_entries(self, tmp_path):
        import json

        from concilium.application.benchmarks.analysis.etapa_diffs import _gdfb_load_canonical

        projetos_dir = tmp_path / "projetos"
        projetos_dir.mkdir(parents=True)
        (projetos_dir / "stray_file.txt").write_text("not a project")
        proj_dir = projetos_dir / "proj1"
        v1_dir = proj_dir / "v1"
        v1_dir.mkdir(parents=True)
        (proj_dir / "meta.json").write_text(json.dumps({"nome": "MyProject", "current_version": "v1"}))
        (v1_dir / "canonical.json").write_text(json.dumps({"projeto_id": "p1"}))

        bench = {"projeto": "MyProject"}
        result = _gdfb_load_canonical(bench, tmp_path)
        assert result.get("projeto_id") == "p1"

    def test_skips_directory_without_meta_json(self, tmp_path):
        import json

        from concilium.application.benchmarks.analysis.etapa_diffs import _gdfb_load_canonical

        projetos_dir = tmp_path / "projetos"
        no_meta_dir = projetos_dir / "no_meta"
        no_meta_dir.mkdir(parents=True)

        proj_dir = projetos_dir / "proj1"
        v1_dir = proj_dir / "v1"
        v1_dir.mkdir(parents=True)
        (proj_dir / "meta.json").write_text(json.dumps({"nome": "MyProject", "current_version": "v1"}))
        (v1_dir / "canonical.json").write_text(json.dumps({"projeto_id": "p1"}))

        bench = {"projeto": "MyProject"}
        result = _gdfb_load_canonical(bench, tmp_path)
        assert result.get("projeto_id") == "p1"

    def test_no_canonical_file_in_any_candidate_continues_outer_loop(self, tmp_path):
        """Nenhum canonical.json existe para o projeto encontrado -> loop interno se esgota."""
        import json

        from concilium.application.benchmarks.analysis.etapa_diffs import _gdfb_load_canonical

        projetos_dir = tmp_path / "projetos"
        proj_dir = projetos_dir / "proj1"
        proj_dir.mkdir(parents=True)
        (proj_dir / "meta.json").write_text(json.dumps({"nome": "MyProject", "current_version": "v2"}))
        # Nem v2/canonical.json nem v1/canonical.json existem.

        bench = {"projeto": "MyProject"}
        result = _gdfb_load_canonical(bench, tmp_path)
        assert result == {}

    def test_falls_back_to_v1_when_current_version_canonical_missing(self, tmp_path):
        """current_version/canonical.json ausente, mas v1/canonical.json presente."""
        import json

        from concilium.application.benchmarks.analysis.etapa_diffs import _gdfb_load_canonical

        projetos_dir = tmp_path / "projetos"
        proj_dir = projetos_dir / "proj1"
        v1_dir = proj_dir / "v1"
        v1_dir.mkdir(parents=True)
        (proj_dir / "meta.json").write_text(json.dumps({"nome": "MyProject", "current_version": "v2"}))
        (v1_dir / "canonical.json").write_text(json.dumps({"projeto_id": "fallback"}))

        bench = {"projeto": "MyProject"}
        result = _gdfb_load_canonical(bench, tmp_path)
        assert result.get("projeto_id") == "fallback"

    def test_returns_canonical_when_found(self, tmp_path):
        import json

        from concilium.application.benchmarks.analysis.etapa_diffs import _gdfb_load_canonical

        projeto_dir = tmp_path / "projetos" / "proj1"
        v1_dir = projeto_dir / "v1"
        v1_dir.mkdir(parents=True)
        (projeto_dir / "meta.json").write_text(json.dumps({"nome": "MyProject", "current_version": "v1"}))
        (v1_dir / "canonical.json").write_text(json.dumps({"projeto_id": "p1"}))

        bench = {"projeto": "MyProject"}
        result = _gdfb_load_canonical(bench, tmp_path)
        assert result.get("projeto_id") == "p1"

    def test_skips_bad_meta_json(self, tmp_path):
        from concilium.application.benchmarks.analysis.etapa_diffs import _gdfb_load_canonical

        projeto_dir = tmp_path / "projetos" / "proj_bad"
        projeto_dir.mkdir(parents=True)
        (projeto_dir / "meta.json").write_text("not_valid_json{{{")

        bench = {"projeto": "SomeProject"}
        result = _gdfb_load_canonical(bench, tmp_path)
        assert result == {}

    def test_returns_empty_when_projeto_nome_mismatch(self, tmp_path):
        import json

        from concilium.application.benchmarks.analysis.etapa_diffs import _gdfb_load_canonical

        projeto_dir = tmp_path / "projetos" / "proj1"
        v1_dir = projeto_dir / "v1"
        v1_dir.mkdir(parents=True)
        (projeto_dir / "meta.json").write_text(json.dumps({"nome": "OtherProject"}))
        (v1_dir / "canonical.json").write_text(json.dumps({"projeto_id": "p1"}))

        bench = {"projeto": "MyProject"}
        result = _gdfb_load_canonical(bench, tmp_path)
        assert result == {}
