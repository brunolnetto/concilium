"""Cubo de Pool Instancial — ADR-086.

Lente exploratória honesta sobre a decomposição composicional-temporal do pool de
recursos (ADR-071→085). Irmão do antigo ``CuboAnalitico`` (ADR-069, removido em #234), com eixos próprios e
**separação rígida entre verdade física e imputação causal**:

- **Física** (este cubo, grão ``CelulaPoolInstancial``): o que cada slot do pool *fez* em
  cada semana — estado prod/idle/off e atividade servida.

#234: as células não carregam mais dinheiro em float. O dinheiro do pool vem só da
decomposição exata (``build_exact_pool``, P23 N19).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

EstadoSlot = Literal["prod", "idle", "off"]

def _bucket_iso(s: str, granularidade: str) -> str:
    """Bucket de chave ISO (``2026-Www``)."""
    try:
        from datetime import date

        year_str, week_str = s.split("-W")
        anchor = date.fromisocalendar(int(year_str), int(week_str), 1)
        if granularidade == "mes":
            return f"{anchor.year}-{anchor.month:02d}"
        if granularidade == "trimestre":
            return f"{anchor.year}-T{(anchor.month - 1) // 3 + 1}"
        if granularidade == "ano":
            return f"{anchor.year}"
    except Exception:
        return s
    return s


def _bucket_sequencial(s: str, granularidade: str) -> str:
    """Bucket de chave sequencial (``Snnn``) — aproxima por blocos de 4,33/13/52 semanas."""
    if s.startswith("S") and s[1:].isdigit():
        n = int(s[1:])
        if granularidade == "mes":
            return f"M{(n - 1) // 4 + 1:02d}"
        if granularidade == "trimestre":
            return f"T{(n - 1) // 13 + 1}"
        if granularidade == "ano":
            return f"A{(n - 1) // 52 + 1}"
    return s


def bucket_periodo(semana_iso: str, granularidade: str) -> str:
    """Bucket temporal de uma chave de semana. Suporta ISO (``2026-W23``) e seq (``S001``).

    Granularidades: ``semana`` (chave crua) · ``mes`` · ``trimestre`` · ``ano``.
    Para chaves sequenciais (Snnn), aproxima mês/trimestre/ano por blocos de 4,33/13/52 semanas.
    """
    s = str(semana_iso).strip()
    if granularidade == "semana" or not s:
        return s
    # ISO: 2026-Www
    if "-W" in s:
        return _bucket_iso(s, granularidade)
    # Sequencial Snnn
    return _bucket_sequencial(s, granularidade)


@dataclass(frozen=True)
class CelulaPoolInstancial:
    """Grão atômico físico: o que um slot do pool fez numa semana (ADR-086 D1)."""

    contrato_id: str
    tipo_id: str
    instancia_numero: int
    semana_iso: str
    estado: EstadoSlot
    atividade_id: str | None  # apenas quando estado == "prod"

    @property
    def instancia_id(self) -> str:
        return f"{self.tipo_id}-{self.instancia_numero:02d}"


@dataclass(frozen=True)
class CuboPoolInstancial:
    """Container do cubo de pool — células físicas + proveniência causal/estrutural (ADR-086 D2)."""

    projeto_id: str
    gerado_em: str
    celulas: tuple[CelulaPoolInstancial, ...] = field(default_factory=tuple)

    # ── Query primitives ──────────────────────────────────────────────────────
    def slice(
        self,
        *,
        contrato_id: str | None = None,
        tipo_id: str | None = None,
        instancia_numero: int | None = None,
        atividade_id: str | None = None,
        estado: EstadoSlot | None = None,
        semana_iso: str | None = None,
    ) -> CuboPoolInstancial:
        """Filtra células por qualquer combinação de dimensões."""

        def keep(c: CelulaPoolInstancial) -> bool:
            return (
                (contrato_id is None or c.contrato_id == contrato_id)
                and (tipo_id is None or c.tipo_id == tipo_id)
                and (instancia_numero is None or c.instancia_numero == instancia_numero)
                and (atividade_id is None or c.atividade_id == atividade_id)
                and (estado is None or c.estado == estado)
                and (semana_iso is None or c.semana_iso == semana_iso)
            )

        return CuboPoolInstancial(
            projeto_id=self.projeto_id,
            gerado_em=self.gerado_em,
            celulas=tuple(c for c in self.celulas if keep(c)),
        )

    # ── Totais físicos (ADR-086 H3) ───────────────────────────────────────────
    def semanas_por_estado(self) -> dict[str, int]:
        out = {"prod": 0, "idle": 0, "off": 0}
        for c in self.celulas:
            out[c.estado] += 1
        return out

    # ── Projeções físicas (ADR-086 D4) ────────────────────────────────────────
    def utilizacao_temporal(self, granularidade: str = "mes") -> dict[tuple[str, str], int]:
        """{(periodo, estado): n_slot_semanas} — distribuição de estados no tempo."""
        out: dict[tuple[str, str], int] = {}
        for c in self.celulas:
            k = (bucket_periodo(c.semana_iso, granularidade), c.estado)
            out[k] = out.get(k, 0) + 1
        return out

    def ciclo_vida_instancias(self) -> dict[str, dict[str, float]]:
        """{instancia_id: {tipo_id, contrato_id, prod_w, idle_w, off_w, semana_mob, semana_demob}}."""
        out: dict[str, dict] = {}
        for c in self.celulas:
            iid = c.instancia_id
            d = out.setdefault(
                iid,
                {
                    "tipo_id": c.tipo_id,
                    "contrato_id": c.contrato_id,
                    "prod_w": 0,
                    "idle_w": 0,
                    "off_w": 0,
                    "semana_mob": None,
                    "semana_demob": None,
                },
            )
            d[f"{c.estado}_w"] += 1
            if c.estado in ("prod", "idle"):
                if d["semana_mob"] is None or c.semana_iso < d["semana_mob"]:
                    d["semana_mob"] = c.semana_iso
                if d["semana_demob"] is None or c.semana_iso > d["semana_demob"]:
                    d["semana_demob"] = c.semana_iso
        return out

    def atividade_instancia(self) -> dict[tuple[str, str], dict]:
        """{(atividade_id, instancia_id): {semana_inicio, semana_fim, machine_weeks}}.

        Apenas semanas produtivas (física: quais slots serviram cada atividade e quando).
        """
        out: dict[tuple[str, str], dict] = {}
        for c in self.celulas:
            if c.estado != "prod" or not c.atividade_id:
                continue
            k = (c.atividade_id, c.instancia_id)
            d = out.setdefault(
                k, {"semana_inicio": c.semana_iso, "semana_fim": c.semana_iso, "machine_weeks": 0}
            )
            d["semana_inicio"] = min(d["semana_inicio"], c.semana_iso)
            d["semana_fim"] = max(d["semana_fim"], c.semana_iso)
            d["machine_weeks"] += 1
        return out
