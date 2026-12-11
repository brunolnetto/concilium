"""Testes de validação para as lacunas identificadas na NEP-031.

Cobre:
    L1 — rental_unit no cadastro de equipamentos
    L2 — custo de equipamento ocioso dentro da janela de mobilização
    L3 — custo de mob/desmob por evento de transição
    L4 — relações de precedência SS/FF com lag no DAG
    L5 — validação VAL-PLAN-ENCARGOS-DUPLA
    L6 — equivalência da fórmula de ramp-up (teste de sanidade)
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from unittest.mock import MagicMock

# ── loaders de helpers (manifests têm dashes no nome de diretório) ────────────
_MANIFESTS = Path(__file__).resolve().parents[4] / "src" / "concilium" / "application" / "skills" / "manifests"


def _load_mod(skill_dir: str, mod_name: str):
    """Carrega módulo de helper de um manifest por caminho de arquivo."""
    key = f"_nep031_test_{skill_dir}_{mod_name}"
    if key in sys.modules:
        return sys.modules[key]
    path = _MANIFESTS / skill_dir / f"{mod_name}.py"
    if not path.exists():
        path = _MANIFESTS / skill_dir / mod_name / "__init__.py"
    spec = importlib.util.spec_from_file_location(key, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[key] = mod
    spec.loader.exec_module(mod)
    return mod


def _h05():
    return _load_mod("05-equipes-e-alocacao", "_skill_helpers")


def _h06():
    # NEP-041 F4: precificação agora vive no sub-pacote da skill unificada
    return _load_mod("06-resultado-financeiro/_precificacao", "_skill_helpers")


def _s01():
    return _load_mod("01-escopo-e-eap", "skill")


# ── helpers de teste ──────────────────────────────────────────────────────────


def _make_cron(seq: list[int]):
    """Cria objeto de cronograma mock com distribuicao_semanal."""
    periodos = {}
    for i, n in enumerate(seq):
        d = MagicMock()
        d.num_equipes = n
        d.eficiencia = 1.0
        periodos[f"2026-W{i + 1:02d}"] = d
    cron = MagicMock()
    cron.distribuicao_semanal = periodos
    return cron


# ── L1: rental_unit ───────────────────────────────────────────────────────────


# ── L2: equipamento ocioso ───────────────────────────────────────────────────


# ── L3: mob/desmob por evento ────────────────────────────────────────────────


# ── L3-bis (ADR-106 F2-bis): split mob vs. demob para diretos sem pool ────────


# ── L4: precedências SS/FF ───────────────────────────────────────────────────


def test_l4_precedencia_item_defaults():
    """PrecedenciaItem sem tipo/lag assume FS lag=0."""
    from concilium.domain.models.canonical import PrecedenciaItem

    p = PrecedenciaItem(item_id="eap-1")
    assert p.tipo == "FS"
    assert p.lag == 0


def test_l4_str_legado_normalizado_para_fs():
    """predecessores=[str] é convertido para PrecedenciaItem FS lag=0."""
    from concilium.domain.models.canonical import EapItem

    item = EapItem(
        item_id="B", ordem=2, cpu_id="CPU-X", descricao="B", unidade="m3", quantitativo=100.0, predecessores=["A"]
    )
    tipados = item.predecessores_tipados()
    assert len(tipados) == 1
    assert tipados[0].item_id == "A"
    assert tipados[0].tipo == "FS"
    assert tipados[0].lag == 0


def test_l4_ss_lag_2_start_offset():
    """SS lag=2: start(B) >= start(A) + 2 (sem a unidade de duração do FS)."""
    from concilium.domain.models.canonical import EapItem, PrecedenciaItem

    s01 = _s01()

    item_a = EapItem(item_id="A", ordem=1, cpu_id="C", descricao="A", unidade="m3", quantitativo=1.0)
    item_b = EapItem(
        item_id="B",
        ordem=2,
        cpu_id="C",
        descricao="B",
        unidade="m3",
        quantitativo=1.0,
        predecessores=[PrecedenciaItem(item_id="A", tipo="SS", lag=2)],
    )

    arestas = s01._build_dag_from_precedencias(["A", "B"], {"A", "B"}, [], [item_a, item_b], [])
    dag = s01._build_activity_dag(["A", "B"], arestas, ["A", "B"])

    assert dag.start_offset_min["B"] == 2


def test_l4_fs_lag_3_start_offset():
    """FS lag=3: start(B) >= start(A) + 1 + 3 = 4."""
    from concilium.domain.models.canonical import EapItem, PrecedenciaItem

    s01 = _s01()

    item_a = EapItem(item_id="A", ordem=1, cpu_id="C", descricao="A", unidade="m3", quantitativo=1.0)
    item_b = EapItem(
        item_id="B",
        ordem=2,
        cpu_id="C",
        descricao="B",
        unidade="m3",
        quantitativo=1.0,
        predecessores=[PrecedenciaItem(item_id="A", tipo="FS", lag=3)],
    )

    arestas = s01._build_dag_from_precedencias(["A", "B"], {"A", "B"}, [], [item_a, item_b], [])
    dag = s01._build_activity_dag(["A", "B"], arestas, ["A", "B"])
    assert dag.start_offset_min["B"] == 4


def test_l4_ss_lag_zero_inicio_simultâneo():
    """SS lag=0: B pode iniciar no mesmo instante que A."""
    from concilium.domain.models.canonical import EapItem, PrecedenciaItem

    s01 = _s01()

    item_a = EapItem(item_id="A", ordem=1, cpu_id="C", descricao="A", unidade="m3", quantitativo=1.0)
    item_b = EapItem(
        item_id="B",
        ordem=2,
        cpu_id="C",
        descricao="B",
        unidade="m3",
        quantitativo=1.0,
        predecessores=[PrecedenciaItem(item_id="A", tipo="SS", lag=0)],
    )

    arestas = s01._build_dag_from_precedencias(["A", "B"], {"A", "B"}, [], [item_a, item_b], [])
    dag = s01._build_activity_dag(["A", "B"], arestas, ["A", "B"])
    assert dag.start_offset_min["B"] == 0


def test_l4_aresta_tem_tipo_e_lag():
    """ArestaActivityDag preserva tipo e lag da precedência."""
    from concilium.domain.models.canonical import EapItem, PrecedenciaItem

    s01 = _s01()

    item_a = EapItem(item_id="A", ordem=1, cpu_id="C", descricao="A", unidade="m3", quantitativo=1.0)
    item_b = EapItem(
        item_id="B",
        ordem=2,
        cpu_id="C",
        descricao="B",
        unidade="m3",
        quantitativo=1.0,
        predecessores=[PrecedenciaItem(item_id="A", tipo="SS", lag=2)],
    )

    arestas = s01._build_dag_from_precedencias(["A", "B"], {"A", "B"}, [], [item_a, item_b], [])
    dag = s01._build_activity_dag(["A", "B"], arestas, ["A", "B"])

    aresta = next((a for a in dag.arestas if a.de == "A" and a.para == "B"), None)
    assert aresta is not None
    assert aresta.tipo == "SS"
    assert aresta.lag == 2


# ── L5: VAL-PLAN-ENCARGOS-DUPLA ──────────────────────────────────────────────


def test_l5_preco_alto_mo_dispara_aviso():
    """Insumo MAO_OBRA com preco > R$100/h dispara VAL-PLAN-ENCARGOS-DUPLA."""
    h = _h06()
    cpu = {
        "codigo": "CPU-TEST",
        "composicao_itens": [{"insumo_id": "MO-CARO", "categoria_custo": "MAO_OBRA", "coeficiente": 1.0}],
    }
    insumo_lookup = {"MO-CARO": {"codigo": "MO-CARO", "preco_unitario": 150.0, "unidade": "h"}}
    validacoes = []
    h._validate_encargos_separacao("CPU-TEST", cpu, insumo_lookup, validacoes)
    assert any(v.codigo == "VAL-PLAN-ENCARGOS-DUPLA" for v in validacoes)


def test_l5_preco_normal_nao_dispara():
    """Insumo MAO_OBRA com preco normal não dispara o aviso."""
    h = _h06()
    cpu = {
        "codigo": "CPU-NORMAL",
        "composicao_itens": [{"insumo_id": "MO-OK", "categoria_custo": "MAO_OBRA", "coeficiente": 1.0}],
    }
    insumo_lookup = {"MO-OK": {"codigo": "MO-OK", "preco_unitario": 20.0, "unidade": "h"}}
    validacoes = []
    h._validate_encargos_separacao("CPU-NORMAL", cpu, insumo_lookup, validacoes)
    assert not any(v.codigo == "VAL-PLAN-ENCARGOS-DUPLA" for v in validacoes)


def test_l5_diesel_e_material_nao_disparam():
    """Categorias diferentes de MAO_OBRA não disparam o aviso mesmo com preco alto."""
    h = _h06()
    cpu = {
        "codigo": "CPU-DIESEL",
        "composicao_itens": [
            {"insumo_id": "DIESEL", "categoria_custo": "DIESEL", "coeficiente": 1.0},
            {"insumo_id": "MAT", "categoria_custo": "MATERIAL", "coeficiente": 1.0},
        ],
    }
    insumo_lookup = {
        "DIESEL": {"preco_unitario": 999.0, "unidade": "h"},
        "MAT": {"preco_unitario": 999.0, "unidade": "h"},
    }
    validacoes = []
    h._validate_encargos_separacao("CPU-DIESEL", cpu, insumo_lookup, validacoes)
    assert not any(v.codigo == "VAL-PLAN-ENCARGOS-DUPLA" for v in validacoes)


# ── L6: fórmula de ramp-up ───────────────────────────────────────────────────


def test_l6_ramp_up_atinge_plateau():
    """A curva de ramp-up deve atingir n_maximo e mantê-lo no plateau."""
    from concilium.domain.models.planning.mobilizacao import WorkforcePolicy
    from concilium.domain.services.planning.mobilizacao_simulator import WorkforcePolicySimulator

    policy = WorkforcePolicy(
        n_inicial=1,
        n_maximo=4,
        taxa_mobilizacao=1.0,
        semanas_plateau=None,
    )
    sim = WorkforcePolicySimulator()
    curve = sim.simulate(
        policy=policy,
        atividade_id="test",
        quantitativo=50_000.0,  # grande o suficiente para ramp-up completo
        producao_horaria=10.0,
        dias_semana=6,
        horas_dia=8,
    )
    equipes = [s.num_equipes for s in curve.semanas]
    assert 4 in equipes  # atinge plateau
    assert max(equipes) == 4  # nunca ultrapassa m_max


def test_l6_ramp_up_monotone_crescente():
    """Durante o ramp-up, n(t) é monotonamente não-decrescente."""
    from concilium.domain.models.planning.mobilizacao import WorkforcePolicy
    from concilium.domain.services.planning.mobilizacao_simulator import WorkforcePolicySimulator

    policy = WorkforcePolicy(
        n_inicial=1,
        n_maximo=6,
        taxa_mobilizacao=1.5,
        semanas_plateau=None,
    )
    sim = WorkforcePolicySimulator()
    curve = sim.simulate(
        policy=policy,
        atividade_id="test",
        quantitativo=500.0,
        producao_horaria=8.0,
        dias_semana=6,
        horas_dia=8,
    )
    equipes = [s.num_equipes for s in curve.semanas]
    # Enquanto n < m_max, deve ser crescente
    for i in range(1, len(equipes)):
        if equipes[i - 1] < policy.n_maximo:
            assert equipes[i] >= equipes[i - 1], (
                f"Ramp-up não monotônico: equipes[{i - 1}]={equipes[i - 1]} > equipes[{i}]={equipes[i]}"
            )


def test_l6_parametrizacao_equivalente_ao_enunciado():
    """Parametrização com taxa=m_max/r reproduz curva similar à fórmula do enunciado.

    Enunciado: m_j = round(m_max × j/r) para j = 1…r
    Implementação: floor(n_inicial + t × taxa_mobilizacao) com taxa = m_max/r, n_inicial=1

    Os valores diferem em ±1 por semana, mas o total de semanas de ramp-up é o mesmo.
    """

    from concilium.domain.models.planning.mobilizacao import WorkforcePolicy
    from concilium.domain.services.planning.mobilizacao_simulator import WorkforcePolicySimulator

    m_max, r = 5, 5
    policy = WorkforcePolicy(
        n_inicial=1,
        n_maximo=m_max,
        taxa_mobilizacao=m_max / r,
        semanas_plateau=None,
    )
    sim = WorkforcePolicySimulator()

    # Valores reais gerados pela implementação
    ns_impl = [sim._compute_n(policy, t) for t in range(r + 2)]
    # Valores esperados pelo enunciado (j=1…r, mas indexado a partir de t=0 → t+1)
    ns_enun = [min(round(m_max * (t + 1) / r), m_max) for t in range(r + 2)]

    # Implementação não deve ultrapassar m_max
    assert all(n <= m_max for n in ns_impl)
    # Deve atingir m_max até t=r
    assert ns_impl[r] == m_max
    # Diferença máxima de 1 por semana (arredondamento floor vs round)
    for t in range(r):
        assert abs(ns_impl[t] - ns_enun[t]) <= 1, f"t={t}: impl={ns_impl[t]}, enun={ns_enun[t]} — diferença > 1"
