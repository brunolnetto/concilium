"""Testes de integração: pipeline completo via Runtime.

Testa as 3 skills implementadas (00 → 01 → 06) end-to-end usando dados seed reais
de config/, persistindo via ProjectHandle (ADR-047), com cliente Open-Meteo mockado.
"""

import json
import shutil
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.slow  # runs full pipeline / copytree fixtures

from concilium.application.runtime import Runtime  # noqa: E402
from concilium.infrastructure.storage.store_factory import build_project_repository  # noqa: E402

# ── Fixtures para TestPipelineAnalitico ───────────────────────────────────────


@pytest.fixture(scope="class")
def projeto_analitico(tmp_path_factory, _session_pipeline_sk09):
    """Class-scoped: cópia isolada do projeto pós-09 ÚNICA por classe de teste.

    Mudança de function → class scope reduz copytree de ~6-7× para 1× por classe.
    Testes em TestPipelineAnalitico são read-heavy e independentes, então
    compartilhar o mesmo projeto entre testes é seguro.

    PERFORMANCE: ~3-5s copytree × 1 ao invés de × 7 testes = economia de ~20-28s.
    """
    import time

    _start = time.time()
    proj_base, _ = _session_pipeline_sk09
    dest_root = tmp_path_factory.mktemp("analitico")
    dest = dest_root / "projeto"

    # Ignore patterns otimizados: não copiar arquivos grandes/temporários
    def _ignore(dir_path, names):
        ignore = set()
        for name in names:
            # CRÍTICO: NÃO ignorar .log! O runtime usa invocations.log para tracking de dependências
            if name.endswith((".pdf", ".zip", ".tar.gz")):
                ignore.add(name)
            if name in ("__pycache__", ".pytest_cache", "referencias"):
                ignore.add(name)
        return ignore

    shutil.copytree(proj_base._test_real_root, dest, ignore=_ignore)
    print(f"\n[PERF] copytree projeto_analitico: {time.time() - _start:.2f}s")
    return build_project_repository(dest_root).get_project("projeto")


# Fixture intermediária removida - usar _session_pipeline_sk09 diretamente


class TestPipelineEndToEnd:
    def test_init_e_snapshot_funcionam(
        self,
        runtime: Runtime,
        projeto_terraplenagem,
    ):
        """Init cria projeto; snapshots de jurisdicao/perfil dedupedam por hash.

        ADR-066 Fase 8: catálogo não é mais copiado integralmente — `snaps["catalogo"]`
        é o catalogo_id real (referência), não mais um arquivo de conteúdo gravado.
        """
        snaps = runtime.create_snapshots(projeto_terraplenagem)
        assert "jurisdicao" in snaps
        assert "perfil" in snaps
        assert snaps["catalogo"]  # id de referência, não um hash de conteúdo gravado em disco

        # Snapshots de jurisdicao/perfil continuam gravados em disco
        snap_names = projeto_terraplenagem.list_file_names("snapshots")
        assert any(name.startswith("perfil-") for name in snap_names)
        # Catálogo integral NÃO é mais copiado (o pedido original: sob demanda, não bulk copy)
        assert not any(name.startswith("catalogo-") for name in snap_names)

        # Re-criar = deduplicação (mesmo número de arquivos)
        before = len(projeto_terraplenagem.list_file_names("snapshots"))
        runtime.create_snapshots(projeto_terraplenagem)
        after = len(projeto_terraplenagem.list_file_names("snapshots"))
        assert before == after

    def test_skill_00_escopo_via_runtime(
        self,
        runtime: Runtime,
        projeto_terraplenagem,
        inputs_escopo_terraplenagem: dict[str, Any],
    ):
        """Skill 00 invocada via runtime persiste canônico."""
        projeto_terraplenagem.new_version()  # cria v1
        result = runtime.run_skill("01-escopo-e-eap", projeto_terraplenagem, inputs=inputs_escopo_terraplenagem)
        assert not result.has_errors

        # Canônico foi persistido
        canonical = projeto_terraplenagem.load_canonical("v1")
        assert canonical is not None
        assert canonical.projeto.tipo_obra == "terraplenagem"
        assert len(canonical.eap) == 3

        # Log de invocação registrado
        log = "\n".join(projeto_terraplenagem.read_lines(f"v1/{projeto_terraplenagem.INVOCATIONS_LOG}"))
        assert "01-escopo-e-eap" in log
        assert '"status": "OK"' in log

    def test_skill_01_praticabilidade_via_runtime_com_mock(
        self,
        runtime: Runtime,
        projeto_terraplenagem,
        inputs_escopo_terraplenagem: dict[str, Any],
        mock_openmeteo_aracoiaba,
    ):
        """Pipeline 00 → 01 com Open-Meteo mockado."""
        projeto_terraplenagem.new_version()
        runtime.run_skill("01-escopo-e-eap", projeto_terraplenagem, inputs=inputs_escopo_terraplenagem)

        # Patch o cliente que skill 01 vai instanciar
        with patch("concilium.infrastructure.clients.openmeteo.OpenMeteoClient", return_value=mock_openmeteo_aracoiaba):
            result = runtime.run_skill(
                "02-produtividade-climatica",
                projeto_terraplenagem,
                inputs={"ano_referencia": 2024},
            )
        assert not result.has_errors

        canonical = projeto_terraplenagem.load_canonical("v1")
        assert canonical.praticabilidade is not None
        # Padrão climático nordestino — meses secos têm produtividade alta
        prat = canonical.praticabilidade.percentual_produtivo_mensal
        assert prat["07"] > 0.85
        assert prat["08"] > 0.85

    def test_validate_canonical_persistido(
        self,
        runtime: Runtime,
        projeto_terraplenagem,
        inputs_escopo_terraplenagem: dict[str, Any],
    ):
        """Canônico persistido pode ser recarregado e validado."""
        projeto_terraplenagem.new_version()
        runtime.run_skill("01-escopo-e-eap", projeto_terraplenagem, inputs=inputs_escopo_terraplenagem)
        canonical_loaded = projeto_terraplenagem.load_canonical()
        assert canonical_loaded is not None
        assert canonical_loaded.projeto.localizacao == "Aracoiaba, CE"


class TestEnforcementSemanticas:
    """Testes que verificam que regras críticas são enforçadas, não só sugeridas."""

    def test_save_em_versao_aprovada_falha(
        self,
        runtime: Runtime,
        projeto_terraplenagem,
        inputs_escopo_terraplenagem: dict[str, Any],
    ):
        """Após approve, save_canonical em mesma versão deve falhar."""
        projeto_terraplenagem.new_version()
        runtime.run_skill("01-escopo-e-eap", projeto_terraplenagem, inputs=inputs_escopo_terraplenagem)
        projeto_terraplenagem.approve("v1")

        canonical = projeto_terraplenagem.load_canonical("v1")
        with pytest.raises(PermissionError, match="read-only"):
            projeto_terraplenagem.save_canonical(canonical, "v1")

    def test_skill_desconhecida_falha(self, runtime, projeto_terraplenagem):
        projeto_terraplenagem.new_version()
        from concilium.application.runtime import RuntimeError as RTErr

        with pytest.raises(RTErr, match="Skill desconhecida"):
            runtime.run_skill("99-inexistente", projeto_terraplenagem)


class TestPipelineCompleto:
    """Pipeline 00 → 01 → 02 → 03 → 04 → 05 → 06 end-to-end."""

    def test_pipeline_terraplenagem_caso_feliz(
        self,
        runtime: Runtime,
        projeto_terraplenagem,
        inputs_escopo_terraplenagem: dict,
        mock_openmeteo_aracoiaba,
    ):
        from unittest.mock import patch

        projeto_terraplenagem.new_version()

        # 00-escopo
        r = runtime.run_skill("01-escopo-e-eap", projeto_terraplenagem, inputs=inputs_escopo_terraplenagem)
        assert not r.has_errors, r.validacoes

        # 02-produtividade-climatica
        with patch("concilium.infrastructure.clients.openmeteo.OpenMeteoClient", return_value=mock_openmeteo_aracoiaba):
            r = runtime.run_skill("02-produtividade-climatica", projeto_terraplenagem, inputs={"ano_referencia": 2024})
        assert not r.has_errors, r.validacoes

        # 00A, 00B, 01A — pre-requisitos de 04-cronograma
        r = runtime.run_skill("03-catalogo-de-recursos", projeto_terraplenagem, inputs={})
        assert not r.has_errors

        # 04-cronograma — alocação suficiente
        # eap-01: 80000 m3 / 11210/wk ≈ 7.1 wk → 8 semanas (W23-W30)
        # eap-02: 75000 m3 /  8314/wk ≈ 9.0 wk → 10 semanas (W27-W36)
        # eap-03: 28000 m2 / 19200/wk ≈ 1.5 wk →  6 semanas (W35-W40)
        cron_inputs = {
            "num_equipes_por_item": {
                "eap-01": {f"2026-W{w:02d}": 1 for w in range(23, 31)},
                "eap-02": {f"2026-W{w:02d}": 1 for w in range(27, 37)},
                "eap-03": {f"2026-W{w:02d}": 1 for w in range(35, 41)},
            }
        }
        r = runtime.run_skill("04-cronograma", projeto_terraplenagem, inputs=cron_inputs)
        assert not r.has_errors, r.validacoes

        # 03-equipes-diretas
        r = runtime.run_skill("05-equipes-e-alocacao", projeto_terraplenagem, inputs={})
        assert not r.has_errors, r.validacoes

        # 06-resultado-financeiro (NEP-041 F4: unifica precificação + indiretos + consolidação)
        r = runtime.run_skill("06-resultado-financeiro", projeto_terraplenagem, inputs={})
        assert r.canonical is not None, r.validacoes

        canonical = projeto_terraplenagem.load_canonical()
        assert canonical.resultado is not None, "Skill 06 deve produzir resultado"

        # #223: o Resultado só carrega a evidência exata do P21 (avaliada ou com motivo).
        res = canonical.resultado
        assert res.financeiro_exato in ("AVALIADO", "NAO_AVALIADO")
        assert (res.financeiro_exato == "AVALIADO") == (res.motivo_nao_avaliado is None)
        for legado in ("venda", "custo", "margem_pct", "status_margem", "resultado_financeiro"):
            assert not hasattr(res, legado)

        # #223: o PE legado não é calculado — vazio, com o motivo registrado
        # #257 (P23 N24): o PE por item é derivado sob demanda — nem campo nem bloco não avaliado.
        assert "ponto_equilibrio" not in canonical.model_dump()
        assert "ponto_equilibrio" not in canonical.analises_nao_avaliadas

        # Log de invocações deve ter 7 entradas (uma por skill invocada)
        lines = projeto_terraplenagem.read_lines(f"v1/{projeto_terraplenagem.INVOCATIONS_LOG}")
        n_invocacoes = len([ln for ln in lines if ln.strip()])
        assert n_invocacoes >= 6, (
            f"Esperadas >= 6 invocações (NEP-041 F4: pipeline encolheu), encontradas {n_invocacoes}"
        )

    def test_pipeline_para_em_cron_quando_prazo_insuficiente(
        self,
        runtime: Runtime,
        projetos_root: Path,
        mock_openmeteo_aracoiaba,
    ):
        """Replica amostra 03 — saneamento com prazo impossível."""
        from unittest.mock import patch

        # Projeto com prazo muito curto para o quantitativo
        project = build_project_repository(projetos_root).create_project("saneamento-falha-cron", "mendeslobo")
        project.new_version()

        inputs_escopo = {
            "nome": "Saneamento prazo curto",
            "tipo_obra": "saneamento",
            "localizacao": "Fortaleza, CE",
            "coordenadas": {"lat": -3.7319, "lng": -38.5267},
            "regime_trabalho": {"dias_semana": 6, "horas_dia": 8},
            "data_inicio": "2026-08-01",
            "data_termino": "2026-12-31",
            "contexto_id": "mendeslobo",
            "eap": [
                {
                    "item_id": "eap-01",
                    "ordem": 1,
                    "cpu_id": "CPU-DREN-BOCA-BDCAP-100",
                    "descricao": "Boca de bueiro BDCAP 1,00 x 1,00 m",
                    "unidade": "un",
                    "quantitativo": 4500,
                }
            ],
        }

        r = runtime.run_skill("01-escopo-e-eap", project, inputs=inputs_escopo)
        assert not r.has_errors

        with patch("concilium.infrastructure.clients.openmeteo.OpenMeteoClient", return_value=mock_openmeteo_aracoiaba):
            r = runtime.run_skill("02-produtividade-climatica", project, inputs={"ano_referencia": 2024})
        assert not r.has_errors

        # 00A, 00B, 01A — pré-requisitos de 04-cronograma
        r = runtime.run_skill("03-catalogo-de-recursos", project, inputs={})
        assert not r.has_errors

        # 1 equipe só num único mês — sabidamente insuficiente
        cron_inputs = {
            "num_equipes_por_item": {
                "eap-01": {"2026-W31": 1},
            }
        }
        r = runtime.run_skill("04-cronograma", project, inputs=cron_inputs)
        assert r.has_errors
        erros_cron = [v for v in r.validacoes if v.codigo == "VAL-CRON-01" and v.status == "ERRO"]
        assert erros_cron, (
            "Esperado VAL-CRON-01 ERRO; validações=" + repr([
                (v.codigo, v.status, v.mensagem) for v in r.validacoes
            ])
        )

        # Canônico NÃO deve ter resultado (pipeline parou no cron)
        canonical = project.load_canonical()
        assert canonical.resultado is None
        assert canonical.equipes_diretas == []


# ── helper seed ───────────────────────────────────────────────────────────────


def _carregar_amostra_canonical(path: Path):
    """Carrega CanonicalModel de arquivo JSON de amostra.

    Filtra chaves com '$' (comentários do schema) e injeta contexto_id no Meta
    quando ausente (samples não exigem contexto_id no arquivo).
    """
    from concilium.domain.models.canonical import CanonicalModel

    def _strip_dollar(obj):
        if isinstance(obj, dict):
            return {k: _strip_dollar(v) for k, v in obj.items() if not k.startswith("$")}
        if isinstance(obj, list):
            return [_strip_dollar(item) for item in obj]
        return obj

    data = json.loads(path.read_text(encoding="utf-8"))
    data = _strip_dollar(data)
    data.setdefault("meta", {}).setdefault("contexto_id", "mendeslobo")
    return CanonicalModel.model_validate(data)


# ── Pipeline analítico 07→12 via Runtime ─────────────────────────────────────


class TestPipelineAnalitico:
    """Testa dispatch via Runtime para skills 07-12, persistência de artefatos e log."""

    def test_08_criticality_popula_canonical(self, runtime, projeto_analitico):
        r = runtime.run_skill("07-diagnostico-criticidade", projeto_analitico, inputs={})
        assert not r.has_errors

        can = projeto_analitico.load_canonical()
        assert can.criticality_report is not None
        assert "critical_path" in can.criticality_report

    def test_09_cost_criticality_popula_canonical(self, runtime, projeto_analitico):
        runtime.run_skill("07-diagnostico-criticidade", projeto_analitico, inputs={})
        r = runtime.run_skill("07-diagnostico-criticidade", projeto_analitico, inputs={})
        assert not r.has_errors

        can = projeto_analitico.load_canonical()
        report = can.cost_criticality_report
        assert report is not None
        # #228 (P23 N21): sem evidência P21 o financeiro exato não é avaliado — a criticidade
        # de custo fica NOT_EVALUATED com os motivos, sem classe calculada sobre custo legado.
        assert report.status == "NOT_EVALUATED" and report.atividades == [] and report.motivos

    def test_pipeline_diagnostico_gera_invocacoes_no_log(self, tmp_path, runtime, _session_pipeline_sk09):
        """Pipeline base + diagnósticos extras ≥ 6 entradas no invocations.log.

        NEP-049: skills 08/09 aposentadas — o teste antes exercitava as duas após o
        diagnóstico; hoje valida o log de invocações com re-execuções da skill 07.

        PERFORMANCE: Usa shutil.copytree do projeto base. Poderia usar hardlinks
        mas a complexidade não vale para um único teste.
        """
        sk09_proj, _ = _session_pipeline_sk09
        # Cópia isolada para não sujar o estado compartilhado
        dest = tmp_path / "projeto"
        shutil.copytree(sk09_proj._test_real_root, dest)
        proj = build_project_repository(tmp_path).get_project("projeto")

        runtime.run_skill("07-diagnostico-criticidade", proj, inputs={})
        runtime.run_skill("07-diagnostico-criticidade", proj, inputs={})

        lines = proj.read_lines(f"v1/{proj.INVOCATIONS_LOG}")
        n_inv = len([line for line in lines if line.strip()])
        assert n_inv >= 6, f"Esperadas >= 6 invocações, encontradas {n_inv}"


# ── Validação AGIS com dados seed calibrados ──────────────────────────────────


class TestValidacaoAgisComSeedData:
    """Carrega amostra 01-terraplenagem-feliz.json e valida skills 07-12 contra
    os valores de referência do documento de especificação.

    Serve como relatório analítico: Concilium vs. estimativa inicial registrada
    nos dados seed (margem 9.2 %, status VERDE, 3 serviços, 2 equipes diretas).
    """

    @pytest.fixture(scope="class")
    @classmethod
    def _relatorio_seed(cls):
        """Executa run_relatorio_e_artefatos UMA VEZ para TestValidacaoAgisComSeedData.

        Compartilhada pelos dois testes que validam o relatório analítico;
        evita executar a skill duas vezes sobre o mesmo canonical de entrada.
        """
        from concilium.application.skills import run_relatorio_e_artefatos

        path = Path(__file__).parent.parent.parent / "samples" / "01-terraplenagem-feliz.json"
        can = _carregar_amostra_canonical(path)
        return run_relatorio_e_artefatos(can, {})

    def test_canonical_carrega_corretamente(self, amostra_terraplenagem_path: Path):
        can = _carregar_amostra_canonical(amostra_terraplenagem_path)
        assert can.projeto.nome.startswith("Terraplenagem")
        assert can.resultado is not None
        # #223: a amostra persistida traz chaves legadas — descartadas na leitura.
        assert not hasattr(can.resultado, "margem_pct")
        assert can.resultado.financeiro_exato in ("AVALIADO", "NAO_AVALIADO")
        assert can.cronograma is not None
        assert len(can.cronograma.scheduled_activities) == 3

    def test_relatorio_agis_replica_valores_seed(self, _relatorio_seed):
        """#222: o seed só tem o Resultado legado (sem ledger exato) → RESULTADO não avaliado."""
        result = _relatorio_seed
        assert not result.has_errors

        rel = result.relatorio
        res_sec = rel["RESULTADO"]
        assert res_sec["financeiro_exato"] == "NAO_AVALIADO"
        assert res_sec["motivos"]
        for legado in ("preco_venda_total", "custo_total", "margem_pct", "status_margem", "resultado_bruto"):
            assert legado not in res_sec

        # PLANEJAMENTO: 3 itens (escavação, compactação, lançamento); catálogo s/BDI apenas
        assert len(rel["PLANEJAMENTO"]) == 3
        row = rel["PLANEJAMENTO"][0]
        assert row["item_id"] == "eap-01"
        # P23 N53: linha física, sem subtotal de catálogo em float.
        assert set(row) == {"item_id", "cpu_id", "descricao", "unidade", "quantitativo"}
        assert row["quantitativo"] > 0

        # EQUIPE: 2 equipes diretas, sem ponto de equilíbrio no seed
        assert len(rel["EQUIPE"]) == 2
        eq_row = rel["EQUIPE"][0]
        # #223: sem campos do PE legado na linha nem análise composicional numérica
        assert not {"delta_pct", "status_pe", "custo_venda_cpu"} & set(eq_row)
        assert rel["analise_composicional"] == []
        # #258 (N25): sem a visão exata do PE, a decomposição traz os motivos dela, sem linhas.
        assert rel["analise_composicional_status"]["status"] == "NOT_EVALUATED"
        assert rel["analise_composicional_status"]["motivos"]

    def test_relatorio_analitico_margens_e_razoes(self, _relatorio_seed):
        """#222: análises sobre campos legados ficam "não avaliado" com a issue de reconstrução."""
        rel = _relatorio_seed.relatorio
        # #257 (P23 N24): sem evidência P21 a visão exata não é avaliada — sem linhas, com motivos.
        assert rel["ponto_equilibrio"] == []
        assert rel["ponto_equilibrio_status"]["status"] == "NOT_EVALUATED"
        assert rel["ponto_equilibrio_status"]["motivos"]
        assert rel["PRECO_UNITARIO_TRES_CAMADAS"] == []
        assert set(rel["GRAFICOS"]["nao_avaliados"]) == {"financeiro", "painel_equilibrio"}
        assert "financeiro" not in rel["GRAFICOS"] and "painel_equilibrio" not in rel["GRAFICOS"]

    def test_08_criticality_todos_3_itens_cronograma(self, amostra_terraplenagem_path: Path):
        """Criticality deve processar os 3 itens de cronograma do seed."""
        from concilium.application.skills import run_diagnostico_criticidade

        can = _carregar_amostra_canonical(amostra_terraplenagem_path)
        result = run_diagnostico_criticidade(can, {})
        assert not result.has_errors

        cr = result.canonical.criticality_report
        assert cr is not None
        critical_path = cr.get("critical_path", [])
        assert len(critical_path) > 0, "critical_path vazio"
        item_ids = set(critical_path)
        assert item_ids.issubset({"eap-01", "eap-02", "eap-03", "i1", "i2", "i3"})

        # score field removed from criticality_report dict

    def test_09_cost_criticality_seed(self, amostra_terraplenagem_path: Path):
        """Cost criticality na amostra sem evidência P21 → NOT_EVALUATED (P23 N21.1)."""
        from concilium.application.skills import run_diagnostico_criticidade

        can = _carregar_amostra_canonical(amostra_terraplenagem_path)
        can = run_diagnostico_criticidade(can, {}).canonical  # enriquece criticality_report
        result = run_diagnostico_criticidade(can, {})
        assert not result.has_errors

        # #228 (P23 N21): a amostra não tem evidência P21 — sem custo exato, sem classe alguma.
        report = result.canonical.cost_criticality_report
        assert report.status == "NOT_EVALUATED" and report.atividades == [] and report.motivos

