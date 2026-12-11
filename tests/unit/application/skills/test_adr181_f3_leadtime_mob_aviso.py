"""ADR-181 F3, decisão D5 (P23 N49): aviso para leadtime_mob_semanas ausente.

`VAL-MOB-LEADTIME-01` dispara sempre que o item NÃO tem `leadtime_mob_semanas`,
sem teto em R$ (a equipe não carrega mais dinheiro, #234); a mensagem diz que
0 semanas de pré-ativação foram assumidas.
"""

from __future__ import annotations

import sys
from types import SimpleNamespace

import concilium.application.skills as _skills_pkg

_ = _skills_pkg.run_equipes_e_alocacao
_MOD = sys.modules["_concilium_skillpkg_05_equipes_e_alocacao._skill_helpers"]

_checar_leadtime_mob_ausente = _MOD._checar_leadtime_mob_ausente


def _item(leadtime_mob_semanas=None, item_id="eap-1"):
    return SimpleNamespace(item_id=item_id, leadtime_mob_semanas=leadtime_mob_semanas)


class TestChecarLeadtimeMobAusente:
    def test_avisa_sempre_quando_ausente(self):
        validacoes: list = []
        _checar_leadtime_mob_ausente(_item(), validacoes)
        (v,) = validacoes
        assert v.codigo == "VAL-MOB-LEADTIME-01" and v.status == "AVISO"
        assert "eap-1" in v.mensagem and "0 semanas de pré-ativação" in v.mensagem
        assert "R$" not in v.mensagem

    def test_nao_avisa_quando_leadtime_presente(self):
        validacoes: list = []
        _checar_leadtime_mob_ausente(_item(leadtime_mob_semanas=2), validacoes)
        assert validacoes == []

    def test_leadtime_zero_declarado_nao_avisa(self):
        validacoes: list = []
        _checar_leadtime_mob_ausente(_item(leadtime_mob_semanas=0), validacoes)
        assert validacoes == []
