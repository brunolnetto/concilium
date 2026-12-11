"""Exact counterfactual evaluator (P23 N29/N30, #261/#262).

A lever of N29 is applied to the persisted canonical of a version and skills 04 → 05 → 06 are
re-run in memory with the inputs of the run that produced the version. The identity is re-run
too: it must reproduce the persisted exact views (N30.2), and the deltas are scenario minus
re-run identity, so the identity yields exactly zero. Nothing is persisted, no legacy field or
calculator is read, and the catalog is the immutable reference (N27). When a side cannot be
evaluated the result is NOT_EVALUATED with the reasons and no number.

``counterfactual_from`` is the pure part (lever validation and transform, N30.5 state order,
facts, deltas, N29.2 target flags), checked against the independent oracle's vector.
``evaluate_counterfactual`` drives the re-runs through a ``rerun`` callable, and
``pipeline_rerunner`` builds that callable over the runtime with a read-only project.
"""

from __future__ import annotations

import copy
import inspect
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from typing import Any

SCHEMA = "concilium.p23.counterfactual.v1"
AVALIADO = "AVALIADO"
NOT_EVALUATED = "NOT_EVALUATED"
ALAVANCAS = ("frentes", "jornada", "inicio", "equipe", "tarifa")  # N29.1
AVALIAVEIS = ("jornada", "inicio")  # N30.3
FAIXAS_JORNADA = {"horas_dia": (1, 24), "dias_semana": (1, 7)}
SKILLS_REEXECUTADAS = ("04-cronograma", "05-equipes-e-alocacao", "06-resultado-financeiro")

MENSAGENS = {
    "PARAMETRO_INVALIDO": "A alavanca ou os seus parâmetros não são válidos (N30.3).",
    "ALAVANCA_SEM_TRANSFORMACAO": "Esta alavanca de N29 ainda não tem transformação exata (#263).",
    "CENARIO_COM_ERRO": "A reexecução terminou com erro de validação (N30.5).",
    "BASE_NAO_AVALIADA": "A visão exata da identidade reexecutada não está avaliada (N30.5).",
    "REEXECUCAO_DIVERGENTE": "A identidade reexecutada difere da versão persistida (N30.2).",
    "CENARIO_NAO_AVALIADO": "A visão exata do cenário não está avaliada (N30.5).",
    "SEM_RUN": "Nenhum run concluído produziu esta versão; não há inputs para reexecutar (N30.1).",
}


def _motivo(code: str, detail: str | None) -> dict[str, Any]:
    return {"code": code, "message": MENSAGENS[code], "detail": detail}


def _inteiro(valor: object) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)


def nao_avaliado(alavanca: Mapping[str, Any], motivos: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": SCHEMA, "status": NOT_EVALUATED, "alavanca": dict(alavanca), "motivos": motivos}


def validar_alavanca(
    alavanca: Mapping[str, Any], projeto: Mapping[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]] | dict[str, Any]:
    """N30.3: ``(parametros normalizados, termos do projeto no cenário)``, ou o motivo da recusa.

    ``projeto`` traz ``horas_dia``, ``dias_semana`` e as datas ISO ``data_inicio``/``data_termino``.
    """
    tipo, parametros = alavanca.get("tipo"), alavanca.get("parametros")
    if tipo not in ALAVANCAS:
        return _motivo("PARAMETRO_INVALIDO", f"tipo: {tipo!r} fora de N29.1")
    if not isinstance(parametros, Mapping):
        return _motivo("PARAMETRO_INVALIDO", "parametros: objeto exigido")
    if tipo == "jornada":
        if not parametros or set(parametros) - set(FAIXAS_JORNADA):
            return _motivo("PARAMETRO_INVALIDO", "jornada: horas_dia e/ou dias_semana")
        for nome, valor in parametros.items():
            minimo, maximo = FAIXAS_JORNADA[nome]
            if not _inteiro(valor) or not minimo <= valor <= maximo:
                return _motivo("PARAMETRO_INVALIDO", f"{nome}: inteiro em {minimo}..{maximo}")
        regime = {nome: parametros.get(nome, projeto[nome]) for nome in ("horas_dia", "dias_semana")}
        return regime, {**projeto, **regime}
    if tipo == "inicio":
        if set(parametros) != {"deslocamento_dias"} or not _inteiro(parametros["deslocamento_dias"]):
            return _motivo("PARAMETRO_INVALIDO", "inicio: deslocamento_dias inteiro")
        passo = timedelta(days=parametros["deslocamento_dias"])
        datas = {k: (date.fromisoformat(str(projeto[k])) + passo).isoformat() for k in ("data_inicio", "data_termino")}
        return {"deslocamento_dias": parametros["deslocamento_dias"]}, {**projeto, **datas}
    return _motivo("ALAVANCA_SEM_TRANSFORMACAO", str(tipo))


def _motivos_das_visoes(code: str, lado: Mapping[str, Any]) -> list[dict[str, Any]]:
    motivos: list[dict[str, Any]] = []
    for visao, chave in (("financeiro", "reasons"), ("pe", "motivos")):
        if lado[visao].get("status") == AVALIADO:
            continue
        registrados = lado[visao].get(chave) or []
        for r in registrados:
            motivos.append(_motivo(code, f"{visao} {r.get('code')}: {r.get('detail') or r.get('message')}"))
        if not registrados:
            motivos.append(_motivo(code, f"{visao}: sem motivo registrado"))
    return motivos


def _fatos(lado: Mapping[str, Any]) -> dict[str, Any]:
    fin, pe = lado["financeiro"], lado["pe"]
    return {
        "custo": {
            "total": str(Fraction(fin["cost"]["total"])),
            "direto": str(Fraction(fin["cost"]["direct"])),
            "indireto": str(Fraction(fin["cost"]["indirect"])),
        },
        "preco": str(Fraction(fin["price"])),
        "gates": fin["gates"]["status"],
        "catalogo": str(Fraction(pe["totais"]["catalogo"])),
        "itens": [
            {"item": i["item"], "custo": str(Fraction(i["custo"])), "catalogo": str(Fraction(i["catalogo"]))}
            for i in pe["itens"]
        ],
    }


def counterfactual_from(case: Mapping[str, Any]) -> dict[str, Any]:
    """N30.3–N30.6 over the two re-run sides.

    ``case`` carries ``alavanca``, ``projeto`` (the version's terms), ``reproduz`` (N30.2),
    ``declaracao_p21`` (N30.4) and ``identidade``/``cenario``, each with ``erros`` and the
    exact financial (``financeiro``) and N24 (``pe``) views.
    """
    alavanca = case["alavanca"]
    validado = validar_alavanca(alavanca, case["projeto"])
    if isinstance(validado, dict):
        return nao_avaliado(alavanca, [validado])
    parametros, projeto_cenario = validado
    identidade, cenario = case["identidade"], case["cenario"]
    if identidade["erros"]:
        return nao_avaliado(alavanca, [_motivo("CENARIO_COM_ERRO", f"identidade: {e}") for e in identidade["erros"]])
    motivos = _motivos_das_visoes("BASE_NAO_AVALIADA", identidade)
    if motivos:
        return nao_avaliado(alavanca, motivos)
    if not case["reproduz"]:
        return nao_avaliado(alavanca, [_motivo("REEXECUCAO_DIVERGENTE", None)])
    if cenario["erros"]:
        return nao_avaliado(alavanca, [_motivo("CENARIO_COM_ERRO", f"cenario: {e}") for e in cenario["erros"]])
    motivos = _motivos_das_visoes("CENARIO_NAO_AVALIADO", cenario)
    if motivos:
        return nao_avaliado(alavanca, motivos)
    base, depois = _fatos(identidade), _fatos(cenario)
    if [i["item"] for i in base["itens"]] != [i["item"] for i in depois["itens"]]:
        return nao_avaliado(
            alavanca, [_motivo("CENARIO_NAO_AVALIADO", "itens do envelope divergem entre identidade e cenário")]
        )
    deltas_itens = [
        {
            "item": b["item"],
            "custo": str(Fraction(d["custo"]) - Fraction(b["custo"])),
            "catalogo": str(Fraction(d["catalogo"]) - Fraction(b["catalogo"])),
        }
        for b, d in zip(base["itens"], depois["itens"], strict=True)
    ]
    delta_custo = Fraction(depois["custo"]["total"]) - Fraction(base["custo"]["total"])
    delta_pe = Fraction(cenario["pe"]["totais"]["custo"]) - Fraction(identidade["pe"]["totais"]["custo"])
    if sum((Fraction(d["custo"]) for d in deltas_itens), Fraction(0)) != delta_pe:  # N30.6
        raise AssertionError("counterfactual: item cost deltas do not sum to the N24 total delta")
    gates_pass = depois["gates"] == "PASS"
    return {
        "schema": SCHEMA,
        "status": AVALIADO,
        "alavanca": {"tipo": alavanca["tipo"], "parametros": parametros},
        "projeto_cenario": projeto_cenario,
        "declaracao_p21": case["declaracao_p21"],
        "base": base,
        "cenario": depois,
        "deltas": {
            "custo": str(delta_custo),
            "preco": str(Fraction(depois["preco"]) - Fraction(base["preco"])),
            "catalogo": str(Fraction(depois["catalogo"]) - Fraction(base["catalogo"])),
            "itens": deltas_itens,
        },
        "meta": {
            "gates_pass": gates_pass,
            "reduz_custo": delta_custo < 0,
            "atende_alvo": gates_pass and delta_custo < 0,
        },
    }


# ── canonical transform ───────────────────────────────────────────────────────


def termos_do_projeto(canonical: Any) -> dict[str, Any]:
    projeto = canonical.projeto
    return {
        "horas_dia": projeto.regime_trabalho.horas_dia,
        "dias_semana": projeto.regime_trabalho.dias_semana,
        "data_inicio": projeto.data_inicio.isoformat(),
        "data_termino": projeto.data_termino.isoformat(),
    }


def aplicar_termos(canonical: Any, termos: Mapping[str, Any]) -> Any:
    """The canonical with the project terms of the scenario (N30.3); nothing else changes."""
    projeto = canonical.projeto
    regime = projeto.regime_trabalho.model_copy(
        update={"horas_dia": termos["horas_dia"], "dias_semana": termos["dias_semana"]}
    )
    novo = projeto.model_copy(
        update={
            "regime_trabalho": regime,
            "data_inicio": date.fromisoformat(termos["data_inicio"]),
            "data_termino": date.fromisoformat(termos["data_termino"]),
        }
    )
    return canonical.model_copy(update={"projeto": novo})


# ── driver ────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Reexecucao:
    canonical: Any
    erros: list[str]
    declaracao_p21: str


def _visoes(canonical: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    from concilium.application.scheduling.exact_break_even import build_exact_break_even
    from concilium.application.scheduling.exact_financial_view import build_exact_financial_view

    return build_exact_financial_view(canonical), build_exact_break_even(canonical)


def _lado(reexecucao: Reexecucao) -> dict[str, Any]:
    if reexecucao.erros:
        vazio = {"status": NOT_EVALUATED, "reasons": [], "motivos": []}
        return {"erros": list(reexecucao.erros), "financeiro": vazio, "pe": vazio}
    financeiro, pe = _visoes(reexecucao.canonical)
    return {"erros": [], "financeiro": financeiro, "pe": pe}


@dataclass(frozen=True)
class Identidade:
    """The identity re-run (N30.2), shared by every lever evaluated on the version (N31.2)."""

    projeto: dict[str, Any]
    lado: dict[str, Any]
    reproduz: bool
    declaracao_p21: str

    @property
    def avaliavel(self) -> bool:
        avaliada = all(self.lado[v].get("status") == AVALIADO for v in ("financeiro", "pe"))
        return not self.lado["erros"] and avaliada and self.reproduz


def reexecutar_identidade(canonical: Any, rerun: Callable[[Any], Reexecucao]) -> Identidade:
    reexecucao = rerun(canonical)
    lado = _lado(reexecucao)
    reproduz = not reexecucao.erros and (lado["financeiro"], lado["pe"]) == _visoes(canonical)
    return Identidade(termos_do_projeto(canonical), lado, reproduz, reexecucao.declaracao_p21)


def avaliar_alavanca(
    canonical: Any, alavanca: Mapping[str, Any], identidade: Identidade, rerun: Callable[[Any], Reexecucao]
) -> dict[str, Any]:
    """N30 for one lever against an identity already re-run; the scenario runs only when the
    lever is valid and the identity is evaluable."""
    validado = validar_alavanca(alavanca, identidade.projeto)
    if isinstance(validado, dict):
        return nao_avaliado(alavanca, [validado])
    _parametros, termos = validado
    if identidade.avaliavel:
        cenario = rerun(aplicar_termos(canonical, termos))
        lado_cenario, declaracao = _lado(cenario), cenario.declaracao_p21
    else:
        lado_cenario = {"erros": [], "financeiro": {"status": NOT_EVALUATED}, "pe": {"status": NOT_EVALUATED}}
        declaracao = identidade.declaracao_p21
    return counterfactual_from(
        {
            "alavanca": alavanca,
            "projeto": identidade.projeto,
            "reproduz": identidade.reproduz,
            "declaracao_p21": declaracao,
            "identidade": identidade.lado,
            "cenario": lado_cenario,
        }
    )


def motivos_da_identidade(canonical: Any, identidade: Identidade) -> list[dict[str, Any]]:
    """Why the identity is not evaluable, as N30 states it (N31.2)."""
    neutra = {"tipo": "inicio", "parametros": {"deslocamento_dias": 0}}
    return avaliar_alavanca(canonical, neutra, identidade, _sem_reexecucao)["motivos"]


def _sem_reexecucao(_canonical: Any) -> Reexecucao:  # pragma: no cover - never reached
    raise AssertionError("no scenario re-run for a non-evaluable identity")


def evaluate_counterfactual(
    canonical: Any, alavanca: Mapping[str, Any], rerun: Callable[[Any], Reexecucao]
) -> dict[str, Any]:
    """N30 over the persisted ``canonical`` of a version; ``rerun`` re-runs skills 04 → 06."""
    validado = validar_alavanca(alavanca, termos_do_projeto(canonical))
    if isinstance(validado, dict):
        return nao_avaliado(alavanca, [validado])
    return avaliar_alavanca(canonical, alavanca, reexecutar_identidade(canonical, rerun), rerun)


_LEITURAS = frozenset({
    "root", "meta", "id", "tipo_projeto", "status_eap", "list_versions", "get_version_meta",
    "version_path", "load_canonical", "list_output_files", "load_output_file", "resolve_cpu",
    "read_json", "read_lines", "read_bytes", "load_intermediate_file", "load_resolved_catalog",
    "list_file_names", "exists",
})


class _ProjetoSomenteLeitura:
    """N30.1: the project as the re-run sees it — reads only, pinned to the evaluated version."""

    def __init__(self, project: Any, version: str) -> None:
        self._project, self._version = project, version

    def current_version(self) -> str:
        return self._version

    def __getattr__(self, name: str) -> Any:
        if name not in _LEITURAS:
            raise PermissionError(f"counterfactual re-run must not call project.{name} (N30.1)")
        return getattr(self._project, name)


def religar_declaracao_p21(inputs: Mapping[str, Any], canonical: Any, catalogo: Mapping[str, Any]) -> tuple[dict, str]:
    """N30.4: bind a declared P21 evidence's catalog benchmark and regulatory basis to the
    scenario's derived C^cat; every other declared term is kept."""
    declaracao = inputs.get("p21_pricing_evidence")
    if declaracao is None:
        return dict(inputs), "derivada"
    if not isinstance(declaracao, Mapping):
        return dict(inputs), "invalida"
    from concilium.application.scheduling.catalog_cost_envelope import derive_catalog_cost_envelope

    envelope = derive_catalog_cost_envelope(canonical, catalogo)
    base, montante = envelope.fingerprint(), str(envelope.total)
    nova = copy.deepcopy(dict(declaracao))
    if isinstance(nova.get("catalog"), dict):
        nova["catalog"].update(amount=montante, basis_fingerprint=base)
    nova["operational_basis_fingerprint"] = base
    if isinstance(nova.get("regulatory_basis"), dict):
        nova["regulatory_basis"].update(amount=montante, basis_fingerprint=base)
    return {**inputs, "p21_pricing_evidence": nova}, "religada"


def pipeline_rerunner(
    runtime: Any, project: Any, version: str, skill_inputs: Mapping[str, Mapping[str, Any]]
) -> Callable[[Any], Reexecucao]:
    """``rerun`` over the runtime: skills 04 → 05 → 06 in memory, with a read-only project."""
    from concilium.application.runtime import SKILLS
    from concilium.application.runtime.helpers.pipeline import _resolve_state

    leitura = _ProjetoSomenteLeitura(project, version)

    def rerun(canonical: Any) -> Reexecucao:
        estado, declaracao = canonical, "derivada"
        entradas = {k: dict(v) for k, v in skill_inputs.items()}
        for skill_id in SKILLS_REEXECUTADAS:
            try:
                providers = runtime._providers_factory(leitura, version, skill_id, estado, entradas.get(skill_id, {}))
                if skill_id == "06-resultado-financeiro":
                    inputs06, declaracao = religar_declaracao_p21(providers["inputs"], estado, providers["catalogo"])
                    providers = {**providers, "inputs": inputs06}
                funcao = SKILLS[skill_id]
                kwargs = {p: providers[p] for p in inspect.signature(funcao).parameters if p in providers}
                resultado = funcao(**kwargs)
            except Exception as exc:  # the re-run fails closed: the reason, never a number
                return Reexecucao(estado, [f"{skill_id}: {type(exc).__name__}: {exc}"], declaracao)
            erros = [f"{skill_id}: {v.mensagem}" for v in resultado.validacoes if v.status == "ERRO"]
            if erros:
                return Reexecucao(resultado.canonical, erros, declaracao)
            estado = _resolve_state(skill_id, resultado, entradas)
        return Reexecucao(estado, [], declaracao)

    return rerun


def _numero(valor: object) -> bool:
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


def alavanca_da_simulacao(tipo: object, parametros: object) -> dict[str, Any]:
    """N32.1: ``{alavanca, motivos}`` for an MCP simulation call.

    ``lever_adjust`` keeps the diagnostico-pe app contract (absent or 0 hours/days mean
    "unchanged", absent crew factor means 1); a crew factor other than 1 is the ``equipe``
    lever, never combined with the journey. Any other ``tipo`` is the N29 lever itself.
    """
    if tipo != "lever_adjust":
        return {"alavanca": {"tipo": tipo, "parametros": parametros}, "motivos": []}
    if not isinstance(parametros, Mapping):
        return {"alavanca": None, "motivos": [_motivo("PARAMETRO_INVALIDO", "parametros: objeto exigido")]}
    fator = parametros.get("fator_equipes", 1)
    if not _numero(fator):
        return {"alavanca": None, "motivos": [_motivo("PARAMETRO_INVALIDO", "fator_equipes: número exigido")]}
    if fator != 1:
        return {"alavanca": None, "motivos": [_motivo("ALAVANCA_SEM_TRANSFORMACAO", "equipe")]}
    jornada = {k: parametros[k] for k in ("horas_dia", "dias_semana") if parametros.get(k) not in (None, 0)}
    if not jornada:
        return {"alavanca": None, "motivos": [_motivo("PARAMETRO_INVALIDO", "lever_adjust: nenhum parâmetro alterado")]}
    return {"alavanca": {"tipo": "jornada", "parametros": jornada}, "motivos": []}
