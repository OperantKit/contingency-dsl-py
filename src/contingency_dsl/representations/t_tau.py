"""T-τ Representation — Bidirectional conversion with the 3×3 lattice.

The T-τ system (Schoenfeld & Cole, 1972) parameterizes time-dependent
reinforcement schedules as recurring cycles of length T seconds, within
which a window of τ seconds permits reinforcement.

Conversion domain:
    - Interval (FI, VI, RI) and Time (FT, VT, RT) schedules are convertible.
    - Ratio (FR, VR, RR) schedules are outside the T-tau domain (type error).

See contingency-dsl/representations/t-tau/README.md for the formal specification.

References
----------
Schoenfeld, W. N., & Cole, B. K. (1972). Stimulus schedules: The t-τ systems.
    Harper & Row.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..ast import AnnotatedSchedule, Annotation, Atomic, LimitedHold, ScheduleExpr, ScheduleType
from ..enums import Distribution, Domain


class RatioScheduleError(TypeError):
    """Raised when attempting to convert a Ratio schedule to T-tau.

    Ratio schedules define reinforcement as a function of response count,
    which cannot be expressed in the time-based T-tau coordinate system
    without assuming a response rate (a dependent variable).
    """

    def __init__(self, schedule: Atomic) -> None:
        self.schedule = schedule
        super().__init__(
            f"Ratio schedule {schedule.schedule_type} cannot be converted to T-tau: "
            f"response count is not reducible to time without assuming a response rate"
        )


@dataclass(frozen=True)
class TTauParams:
    """T-τ schedule parameters.

    Attributes
    ----------
    T : float
        Cycle duration in seconds (finite and > 0).
    tau : float
        Reinforcement window duration in seconds (0 < tau ≤ T, finite).
    annotations : tuple[Annotation, ...]
        Optional metadata carried through the conversion. Annotations are
        not part of the T-τ coordinate system; they are preserved so that
        round-trips through T-τ do not lose user-supplied context (e.g.,
        `@reinforcer("pellet")`, `@subject(species="rat")`).
    """

    T: float
    tau: float
    annotations: tuple[Annotation, ...] = ()

    def __post_init__(self) -> None:
        if not _is_positive(self.T):
            raise ValueError(f"T must be > 0 and finite, got {self.T}")
        if not _is_positive(self.tau) or self.tau > self.T:
            raise ValueError(
                f"tau must be in (0, T] and finite, got tau={self.tau}, T={self.T}"
            )

    @property
    def duty_cycle(self) -> float:
        """τ/T — the fundamental reinforcement density parameter."""
        return self.tau / self.T


@dataclass(frozen=True)
class IRTAssumption:
    """Assumed mean inter-response time (seconds).

    This is a dependent variable (organism behavior), not an independent
    variable (schedule definition). It is explicitly separated from TTauParams
    to prevent conflation of schedule specification with schedule performance.
    """

    irt: float


@dataclass(frozen=True)
class TTauApprox:
    """T-tau approximation with explicit assumptions.

    Distinct from TTauParams — the two types cannot be mixed in type-safe code.
    The assumption is preserved for traceability.
    """

    T: float
    tau: float
    assumption: IRTAssumption

    @property
    def duty_cycle(self) -> float:
        """τ/T — approximate reinforcement density."""
        return self.tau / self.T


# ---------------------------------------------------------------------------
# Lattice → T-tau
# ---------------------------------------------------------------------------

_TTAU_CONVERTIBLE_DOMAINS: frozenset[Domain] = frozenset(
    {Domain.INTERVAL, Domain.TIME}
)

# T and tau are in seconds. A schedule without a time unit is read as seconds.
_SECONDS_UNITS: frozenset[str | None] = frozenset({None, "s"})


def _is_positive(x: float) -> bool:
    """False for NaN and infinity too."""
    return x > 0 and math.isfinite(x)


def to_ttau(schedule: Atomic | AnnotatedSchedule) -> TTauParams:
    """Convert a lattice Atomic (optionally annotated) to T-tau parameters.

    Parameters
    ----------
    schedule : Atomic | AnnotatedSchedule
        An atomic schedule from the 3×3 lattice, or an ``AnnotatedSchedule``
        wrapping one. Must have domain ∈ {INTERVAL, TIME}.

    Returns
    -------
    TTauParams
        The T-tau representation with any attached annotations carried
        across unchanged. For all convertible schedules,
        T = schedule.value and τ = schedule.value (duty_cycle = 1.0).
        T and τ are in seconds: a schedule without a time unit is read as
        seconds, and one in another unit (``ms``, ``min``) is rejected,
        because ``TTauParams`` does not carry a unit.

    Raises
    ------
    RatioScheduleError
        If ``schedule.domain == Domain.RATIO``.
    ValueError
        If the schedule has a time unit other than ``s``, or
        ``schedule.value`` is not positive and finite.
    """
    annotations: tuple[Annotation, ...] = ()
    if isinstance(schedule, AnnotatedSchedule):
        if not isinstance(schedule.expr, Atomic):
            raise TypeError(
                "to_ttau only accepts Atomic schedules or AnnotatedSchedule("
                "Atomic); got AnnotatedSchedule wrapping "
                f"{type(schedule.expr).__name__}"
            )
        annotations = tuple(schedule.annotations)
        schedule = schedule.expr
    if schedule.domain == Domain.RATIO:
        raise RatioScheduleError(schedule)
    if schedule.time_unit not in _SECONDS_UNITS:
        raise ValueError(
            "T-tau parameters are in seconds, got a schedule in "
            f"{schedule.time_unit}"
        )
    if not _is_positive(schedule.value):
        raise ValueError(
            f"Schedule value must be positive and finite for T-tau "
            f"conversion, got {schedule.value}"
        )
    return TTauParams(
        T=schedule.value, tau=schedule.value, annotations=annotations
    )


# ---------------------------------------------------------------------------
# T-tau → Lattice
# ---------------------------------------------------------------------------


def from_ttau(
    params: TTauParams,
    domain: Domain,
    distribution: Distribution,
) -> ScheduleExpr:
    """Convert T-tau parameters back to a lattice schedule expression.

    Parameters
    ----------
    params : TTauParams
        The T-tau parameters to convert.
    domain : Domain
        The target domain (INTERVAL or TIME). Required because T-tau
        does not distinguish response-dependent from response-independent.
    distribution : Distribution
        The target distribution (FIXED, VARIABLE, or RANDOM). Required
        because T-tau does not encode distribution shape.

    Returns
    -------
    ScheduleExpr
        An ``Atomic`` when τ = T (duty_cycle = 1.0), or a ``LimitedHold``
        wrapping an ``Atomic`` when τ < T.

    Raises
    ------
    RatioScheduleError
        If ``domain == Domain.RATIO``.
    """
    if domain == Domain.RATIO:
        raise RatioScheduleError(
            Atomic(ScheduleType(distribution, domain), params.T)
        )

    inner = Atomic(ScheduleType(distribution, domain), params.T)

    result: ScheduleExpr
    if params.tau < params.T:
        result = LimitedHold(hold_duration=params.tau, inner=inner)
    else:
        result = inner

    # Re-attach annotations carried through the T-τ round-trip. Annotations
    # live at the schedule level (per `schema/operant/ast.schema.json`), so
    # they wrap the resulting expression rather than the inner Atomic.
    if params.annotations:
        result = AnnotatedSchedule(
            expr=result, annotations=tuple(params.annotations)
        )
    return result


# ---------------------------------------------------------------------------
# Approximate conversion (separated layer)
# ---------------------------------------------------------------------------


def approximate_ttau(schedule: Atomic, irt: float) -> TTauApprox:
    """Approximate a Ratio schedule in T-tau coordinates.

    This function is the **only** path for Ratio → T-tau conversion.
    It requires an explicit IRT (inter-response time) assumption.

    Parameters
    ----------
    schedule : Atomic
        A Ratio schedule (FR, VR, RR).
    irt : float
        Assumed mean inter-response time in seconds (finite and > 0).

    Returns
    -------
    TTauApprox
        Approximate T-tau parameters with the IRT assumption preserved.
        T = schedule.value * irt, τ = schedule.value * irt.

    Raises
    ------
    ValueError
        If ``irt`` or ``schedule.value`` is not positive and finite, or
        their product overflows.
    """
    if not _is_positive(irt):
        raise ValueError(f"irt must be > 0 and finite, got {irt}")
    if not _is_positive(schedule.value):
        raise ValueError(
            f"Schedule value must be positive and finite, got {schedule.value}"
        )
    t_approx = schedule.value * irt
    if not _is_positive(t_approx):
        raise ValueError(
            f"The approximated cycle must be positive and finite, got {t_approx}"
        )
    return TTauApprox(
        T=t_approx,
        tau=t_approx,
        assumption=IRTAssumption(irt=irt),
    )
