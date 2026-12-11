"""ADR-106 F1 — LifecycleEngine: engine unificado de custo de equipe.

Centraliza o cálculo de custo instancial composicional (ADR-085 D3) para
equipes diretas e indiretas, eliminando a duplicação entre skill-05 e skill-07.

Invariantes (NEP-028 IC-1 a IC-6):
  IC-3: CustoEquipeDecomposicao.total == soma de todos os componentes
  IC-5: Engine é stateless — mesmo input → mesmo output (idempotente)

Arquitetura:
  LifecycleEngine
    ├── calcular(prod_weeks, idle_weeks, c_mo, c_eq, ...) → CustoEquipeDecomposicao
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class CustoEquipeDecomposicao:
    """Decomposição de custo de equipe por componente e fase de lifecycle (ADR-106 §F1).

    Produzida por LifecycleEngine para ambas as estratégias (direta e indireta).
    Invariante IC-3: total == soma de todos os campos de custo.
    """

    # Custo ativo (semanas produtivas — todos os componentes à taxa plena)
    ativo_mo: float
    ativo_eq: float
    ativo_comb: float  # Diesel/combustível (apenas diretas; zero para indiretas)
    ativo_mat: float  # Material (apenas diretas; zero para indiretas)

    # Custo ocioso (semanas idle — mobilizado sem produzir)
    idle_mo: float  # MO integral (CLT não permite taxa reduzida)
    idle_eq: float  # EQ à taxa de locação reduzida ρ

    # Mob / demob — custos indiretos (BDI/DI), não custo produtivo (ADR-125)
    mob: float  # Custo de mobilização (evento de entrada no pool/projeto)
    demob: float  # Custo de desmobilização (early dismissal ou fim normal)

    # Janelas de mob (ADR-106 F5 — default=0 até catálogo ter leadtime_mob_semanas)
    mob_window: float = 0.0  # (c_mo + c_eq_locacao) × leadtime_mob_semanas
    demob_window: float = 0.0  # (c_mo + c_eq_locacao) × lag_demob_semanas

    # ADR-106 F4-bis: verbas (mensais + fixas) de equipes indiretas — BDI_indireto.
    # Já é um valor total (não uma taxa semanal): soma direto no total, sem
    # multiplicar por semanas. Zero para equipes diretas (IC-6).
    verba: float = 0.0

    # Semanas off (custo zero — antes do mob ou após demob)
    semanas_off: int = 0

    # Custo contratual completo = custo_pool + mob + demob + windows (IC-3).
    # Para precificação operacional use custo_pool; para custo de produção use custo_produtivo.
    # mob/demob são custos indiretos (BDI/DI) — ver ADR-125.
    total: float = field(default=0.0)

    def __post_init__(self) -> None:
        computed = (
            self.ativo_mo
            + self.ativo_eq
            + self.ativo_comb
            + self.ativo_mat
            + self.idle_mo
            + self.idle_eq
            + self.mob
            + self.demob
            + self.mob_window
            + self.demob_window
            + self.verba
        )
        if self.total == 0.0 and computed > 0:
            self.total = round(computed, 2)

    @property
    def custo_produtivo(self) -> float:
        """C_prod_i — custo das semanas ativas (contrato lockado do pool para a atividade).

        Exclui ociosidade (idle) e mob/demob. Inclui verba — é componente direto de
        operação da equipe indireta (BDI_indireto), não um evento de entrada/saída
        como mob/demob. Base de cálculo de γ_i (ADR-125).
        """
        return round(
            self.ativo_mo + self.ativo_eq + self.ativo_comb + self.ativo_mat + self.verba,
            2,
        )

    @property
    def custo_pool(self) -> float:
        """C_pool_i — custo direto agregado do contrato, do início ao fim da cadeia.

        Inclui ociosidade (κ aplica-se ao equipamento em standby) e verba, exclui
        mob/demob. Custo direto usado para precificação operacional:
        p_i^o = C_pool_i / Q_i (ADR-125).

        total = custo_pool + mob + demob + mob_window + demob_window
        """
        return round(
            self.ativo_mo
            + self.ativo_eq
            + self.ativo_comb
            + self.ativo_mat
            + self.idle_mo
            + self.idle_eq
            + self.verba,
            2,
        )


class LifecycleEngine:
    """Engine stateless de custo instancial composicional (ADR-106 F1).

    Implementa a mesma lógica de ``calcular_custo_instancia_composicional``
    (ADR-085 D3) mas retorna
    ``CustoEquipeDecomposicao`` em vez de dict, e aceita mob/demob explícitos.

    Stateless (IC-5): nenhum estado interno — mesmo input → mesmo output.
    """

    def calcular(
        self,
        prod_weeks: int,
        idle_weeks: int,
        c_mo: float,
        c_eq: float,
        c_comb: float,
        c_mat: float,
        c_idle_eq: float,
        c_mob: float = 0.0,
        c_demob: float = 0.0,
        c_demob_efetivo: float = 0.0,
        mob_window: float = 0.0,
        demob_window: float = 0.0,
        semanas_off: int = 0,
        leadtime_mob_semanas: int = 0,
        lag_demob_semanas: int = 0,
        trailing_weeks_eq: int = 0,
        c_verba: float = 0.0,
    ) -> CustoEquipeDecomposicao:
        """Calcula decomposição de custo para um ciclo de vida de equipe.

        Args:
            prod_weeks: semanas produtivas (ativas).
            idle_weeks: semanas ociosas (mobilizado, sem produção).
            c_mo: custo semanal de MO (base + encargos por semana).
            c_eq: custo semanal de equipamentos (taxa plena).
            c_comb: custo semanal de combustível (apenas diretas).
            c_mat: custo semanal de material (apenas diretas).
            c_idle_eq: custo semanal de EQ em idle (taxa de locação reduzida ρ).
            c_mob: custo de mobilização (evento de entrada).
            c_demob: custo de desmobilização normal (evento de saída).
            c_demob_efetivo: custo de desmob antecipada (early dismissal EQ).
            mob_window: custo pré-calculado da janela de mobilização (ADR-106 F5).
                Se leadtime_mob_semanas > 0, este valor é ignorado e recalculado.
            demob_window: custo pré-calculado da janela de desmob (ADR-106 F5).
                Se lag_demob_semanas > 0, este valor é ignorado e recalculado.
            semanas_off: semanas fora do ciclo (custo zero — informativo).
            leadtime_mob_semanas: semanas de pré-ativação (ADR-106 F5).
                Custo da janela: (c_mo + c_eq) × leadtime_mob_semanas.
                0 = sem janela (backward compat).
            lag_demob_semanas: semanas pós-atividade (ADR-106 F5).
                Custo da janela: (c_mo + c_eq) × lag_demob_semanas.
                0 = sem janela (backward compat).
            trailing_weeks_eq: semanas de EQ trailing (ADR-106 F6 — early dismissal EQ).
                Se economia_eq = c_idle_eq × trailing_weeks_eq - c_demob > 0, EQ é
                devolvida antecipadamente. MO não é afetada (CLT).
            c_verba: custo de verbas (mensais + fixas) de equipes indiretas — já é
                total, não taxa semanal (ADR-106 F4-bis). Zero para equipes diretas.

        Returns:
            CustoEquipeDecomposicao com decomposição completa e total auditável.
        """
        ativo_mo = round(c_mo * prod_weeks, 2)
        ativo_eq = round(c_eq * prod_weeks, 2)
        ativo_comb = round(c_comb * prod_weeks, 2)
        ativo_mat = round(c_mat * prod_weeks, 2)

        idle_mo = round(c_mo * idle_weeks, 2)  # MO integral durante ociosidade (CLT)
        idle_eq = round(c_idle_eq * idle_weeks, 2)  # EQ à taxa de locação reduzida

        # ADR-106 F5 — Mob window: custo (c_mo + c_eq) × leadtime/lag semanas.
        # Sem combustível nem material (recursos transitando, sem produção).
        if leadtime_mob_semanas > 0:
            mob_window = round((c_mo + c_eq) * leadtime_mob_semanas, 2)
        if lag_demob_semanas > 0:
            demob_window = round((c_mo + c_eq) * lag_demob_semanas, 2)

        # ADR-106 F6 — Early dismissal para EQ (CLT protege MO).
        # Se devolução antecipada economiza mais que o custo de c_demob_eq,
        # substitui c_demob_efetivo pelo custo de devolução antecipada (c_demob).
        # MO continua sendo paga (aviso prévio — não modelado aqui).
        if trailing_weeks_eq > 0 and c_idle_eq > 0:
            economia_eq = round(c_idle_eq * trailing_weeks_eq - c_demob, 2)
            if economia_eq > 0:
                # Devolver EQ antecipadamente: custo = c_demob (evento de saída EQ)
                # c_demob_efetivo recebe o custo de desmob efetivo da EQ
                c_demob_efetivo = c_demob if c_demob_efetivo == 0.0 else c_demob_efetivo

        mob = round(c_mob, 2)
        demob = round(c_demob + c_demob_efetivo, 2)
        verba = round(c_verba, 2)

        total = round(
            ativo_mo
            + ativo_eq
            + ativo_comb
            + ativo_mat
            + idle_mo
            + idle_eq
            + mob
            + demob
            + mob_window
            + demob_window
            + verba,
            2,
        )

        return CustoEquipeDecomposicao(
            ativo_mo=ativo_mo,
            ativo_eq=ativo_eq,
            ativo_comb=ativo_comb,
            ativo_mat=ativo_mat,
            idle_mo=idle_mo,
            idle_eq=idle_eq,
            mob=mob,
            demob=demob,
            mob_window=round(mob_window, 2),
            demob_window=round(demob_window, 2),
            verba=verba,
            semanas_off=semanas_off,
            total=total,
        )
