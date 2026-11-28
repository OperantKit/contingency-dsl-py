"""T-tau conversion rejects time units other than seconds and non-finite values.

T and tau are in seconds and lie in the positive reals. ``TTauParams`` does
not carry a unit, so converting ``FI500ms`` to ``T=500`` would read
milliseconds as seconds. NaN and infinity are not positive reals.
"""

from __future__ import annotations

import math

import pytest

from contingency_dsl import parse
from contingency_dsl.ast import Atomic, ScheduleType
from contingency_dsl.enums import Distribution, Domain
from contingency_dsl.representations.t_tau import (
    TTauParams,
    approximate_ttau,
    to_ttau,
)

NAN = math.nan
INF = math.inf


def _schedule(source: str) -> Atomic:
    program = parse(source)
    schedule = program.schedule
    assert isinstance(schedule, Atomic)
    return schedule


@pytest.mark.parametrize("source", ["FI500ms", "FI2min", "FT 3min", "VI 250ms"])
def test_to_ttau_rejects_units_other_than_seconds(source: str) -> None:
    with pytest.raises(ValueError, match="seconds"):
        to_ttau(_schedule(source))


@pytest.mark.parametrize(
    ("source", "expected"), [("FI10s", 10.0), ("FI10", 10.0), ("FT 3 s", 3.0)]
)
def test_to_ttau_accepts_seconds_and_no_unit(source: str, expected: float) -> None:
    params = to_ttau(_schedule(source))
    assert params.T == expected
    assert params.tau == expected


@pytest.mark.parametrize(
    ("T", "tau"),
    [(NAN, 1.0), (1.0, NAN), (NAN, NAN), (INF, 1.0), (INF, INF), (1.0, INF)],
)
def test_ttau_params_reject_nan_and_infinity(T: float, tau: float) -> None:
    with pytest.raises(ValueError):
        TTauParams(T=T, tau=tau)


@pytest.mark.parametrize("value", [NAN, INF])
def test_to_ttau_rejects_non_finite_schedule_value(value: float) -> None:
    schedule = Atomic(ScheduleType(Distribution.FIXED, Domain.INTERVAL), value)
    with pytest.raises(ValueError):
        to_ttau(schedule)


@pytest.mark.parametrize("irt", [NAN, INF])
def test_approximate_ttau_rejects_non_finite_irt(irt: float) -> None:
    schedule = Atomic(ScheduleType(Distribution.FIXED, Domain.RATIO), 5.0)
    with pytest.raises(ValueError):
        approximate_ttau(schedule, irt)


@pytest.mark.parametrize("value", [NAN, INF])
def test_approximate_ttau_rejects_non_finite_schedule_value(value: float) -> None:
    schedule = Atomic(ScheduleType(Distribution.FIXED, Domain.RATIO), value)
    with pytest.raises(ValueError):
        approximate_ttau(schedule, 2.0)


def test_approximate_ttau_rejects_an_overflowing_cycle() -> None:
    schedule = Atomic(ScheduleType(Distribution.FIXED, Domain.RATIO), 1e200)
    with pytest.raises(ValueError):
        approximate_ttau(schedule, 1e200)
