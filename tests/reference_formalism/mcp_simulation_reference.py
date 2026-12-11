"""Independent stdlib oracle for P23 N32 (#267): translating an MCP simulation call into an N29 lever.

Written apart from production. ``lever_adjust`` keeps the diagnostico-pe app contract (absent or 0
hours/days mean "unchanged", absent crew factor means 1); a crew factor other than 1 is the
``equipe`` lever, never combined with the journey; any other ``tipo`` is the N29 lever itself.
"""

from __future__ import annotations

VERSION = "formalism-mcp-simulation/1"
INVALID = "A alavanca ou os seus parâmetros não são válidos (N30.3)."
NO_TRANSFORM = "Esta alavanca de N29 ainda não tem transformação exata (#263)."


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def evaluate(case: dict) -> dict:
    kind, params = case["tipo"], case["parametros"]
    if kind != "lever_adjust":
        return {"alavanca": {"tipo": kind, "parametros": params}, "motivos": []}
    if not isinstance(params, dict):
        return {"alavanca": None, "motivos": [{"code": "PARAMETRO_INVALIDO", "message": INVALID,
                                                "detail": "parametros: objeto exigido"}]}
    crew = params.get("fator_equipes", 1)
    if not _number(crew):
        return {"alavanca": None, "motivos": [{"code": "PARAMETRO_INVALIDO", "message": INVALID,
                                                "detail": "fator_equipes: número exigido"}]}
    if crew != 1:
        return {"alavanca": None, "motivos": [{"code": "ALAVANCA_SEM_TRANSFORMACAO", "message": NO_TRANSFORM,
                                                "detail": "equipe"}]}
    journey = {k: params[k] for k in ("horas_dia", "dias_semana") if params.get(k) not in (None, 0)}
    if not journey:
        return {"alavanca": None, "motivos": [{"code": "PARAMETRO_INVALIDO", "message": INVALID,
                                                "detail": "lever_adjust: nenhum parâmetro alterado"}]}
    return {"alavanca": {"tipo": "jornada", "parametros": journey}, "motivos": []}
