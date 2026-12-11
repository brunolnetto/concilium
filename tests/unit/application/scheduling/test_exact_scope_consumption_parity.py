"""Parity: the production P18C preview against the N57 oracle (P23, #288)."""

from __future__ import annotations

import json
import random
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction
from pathlib import Path

import pytest

from concilium.application.scheduling.contractual_cost_ledger import CostPosting, ExclusiveCostLedger, PostingNature
from concilium.application.scheduling.physical_consumption_rates import (
    ConsumptionBasis,
    PhysicalConsumptionRate,
    PhysicallyPricedGood,
)
from concilium.application.scheduling.skill04_consumption_preview import book_skill04_planned_consumption_preview
from concilium.domain.models.canonical import (
    CanonicalModel,
    Coordenadas,
    Cronograma,
    DistribuicaoSemanal,
    EapItem,
    Meta,
    Projeto,
    RegimeTrabalho,
    ScheduledActivityCanonical,
)
from tests.reference_formalism.exact_scope_consumption_reference import ExactScopeError, evaluate

ROOT = Path(__file__).resolve().parents[4]
VECTOR = ROOT / "tests/reference_formalism/vectors/economic_exact_scope_consumption_v1.json"
START = date(2026, 5, 4)  # Monday of 2026-W19


def _week(offset: int) -> str:
    year, week, _ = (START + timedelta(weeks=offset)).isocalendar()
    return f"{year}-W{week:02d}"


def _run(case: dict, first_offset: int = 0) -> dict:
    """Book the case through the production preview; weeks are laid out from *first_offset*."""
    floats = [float(q) for _, q in case["weeks"]]
    n = len(floats)
    dist = {
        _week(first_offset + i): DistribuicaoSemanal(num_equipes=1, qtd_executada=q, qtd_acumulada=q, pct=0)
        for i, q in enumerate(floats)
    }
    positive = [i for i, q in enumerate(floats) if q > 0]
    start, end = first_offset + positive[0], first_offset + positive[-1]
    canonical = CanonicalModel(
        meta=Meta(gerado_em=datetime(2026, 5, 1, tzinfo=UTC), contexto_id="n57"),
        projeto=Projeto(
            id="n57", nome="n57", tipo_obra="terraplenagem", localizacao="t",
            coordenadas=Coordenadas(lat=-3, lng=-38), regime_trabalho=RegimeTrabalho(dias_semana=5, horas_dia=8),
            data_inicio=START, data_termino=START + timedelta(weeks=first_offset + n + 2),
            snapshot_catalogo_id="c", snapshot_perfil_id="p",
        ),
        eap=[EapItem(item_id="A", cpu_id="CPU-A", unidade="m3", quantitativo=float(case["scope"]))],
        cronograma=Cronograma(
            scheduled_activities=[ScheduledActivityCanonical(
                activity_id="A", start_week=start, end_week=end, duration_weeks=end - start + 1,
                distribuicao_semanal=dist,
            )],
            is_feasible=True,
        ),
    )
    good = PhysicallyPricedGood(
        PhysicalConsumptionRate("AGG", Fraction(case["coef"]), "t", ConsumptionBasis.PER_DELIVERED_UNIT, "m³"),
        Fraction(case["price"]), "t",
    )
    crew = CostPosting(("POOL", "CREW", _week(0)), PostingNature.ACTIVE, "MO", Fraction(1), "CREW", _week(0))
    pool = ExclusiveCostLedger((crew,))
    result = book_skill04_planned_consumption_preview(canonical, pool, {"A": {"AGG": (good, "MAT")}})
    lines = {line.week: line.measure for line in result.consumption.evidence}
    names = [w for w, _ in case["weeks"]]
    rename = {_week(first_offset + i): names[i] for i in range(n)}
    return {
        "consumed": {rename[w]: str(m.physical_quantity) for w, m in sorted(lines.items())},
        "cost": str(result.consumption.variable_cost),
    }


def _cases() -> list[dict]:
    vectors = json.loads(VECTOR.read_text(encoding="utf-8"))["vectors"]
    return [c for c in vectors if "expected" in c and Fraction(c["case"]["scope"]) > 0]


@pytest.mark.parametrize("case", _cases(), ids=lambda c: c["case_id"])
def test_vector(case: dict) -> None:
    got = _run(case["case"])
    assert got == {"consumed": case["expected"]["consumed"], "cost": case["expected"]["cost"]}


def _random_split(seed: int) -> dict:
    """A Skill04-like float split: Q times float weekly factors, normalised in float."""
    rng = random.Random(seed)
    scope = rng.choice(["65000", "1234.5", "0.875", "400", "98765.4321"])
    n = rng.randint(1, 14)
    raw = [rng.random() if rng.random() > 0.15 or i in (0, n - 1) else 0.0 for i in range(n)]
    raw[0] = raw[0] or 0.5
    raw[-1] = raw[-1] or 0.5
    total = sum(raw)
    weeks = [[f"w{i}", repr(float(scope) * r / total)] for i, r in enumerate(raw)]
    return {"kind": "exact_scope_consumption", "scope": scope, "weeks": weeks,
            "coef": rng.choice(["1/2", "3", "0.072"]), "price": rng.choice(["100", "466.3", "1/5"])}


@pytest.mark.parametrize("seed", range(60))
def test_random_float_splits_match_the_oracle(seed: int) -> None:
    case = _random_split(seed)
    try:
        expected = evaluate(case)
    except ExactScopeError:
        with pytest.raises(ValueError, match="does not close activity scope"):
            _run(case)
        return
    got = _run(case, first_offset=seed % 5)
    assert got == {"consumed": expected["consumed"], "cost": expected["cost"]}
    assert Fraction(got["cost"]) == Fraction(case["scope"]) * Fraction(case["coef"]) * Fraction(case["price"])


def test_start_shift_gives_exactly_zero_delta() -> None:
    """The same Q split two ways at two start weeks costs exactly the same (N57.2)."""
    case = _random_split(7)
    other = dict(case, weeks=[[w, repr(float(q) * (1 + 1e-13))] for w, q in case["weeks"]])
    assert _run(case)["cost"] == _run(other, first_offset=3)["cost"]
