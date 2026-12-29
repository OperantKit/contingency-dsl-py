"""Numbers too large to be held exactly are rejected with a located ParseError.

The AST stores numbers as floats. A NUMBER literal that has more than one
decimal point, does not convert to a finite float, or exceeds 2**53 (the
largest range in which a float holds every integer exactly) is rejected when
the source is read. Before this check, such literals passed parse and analyze
and crashed later stages with non-DslError exceptions (OverflowError in the
printer, ValueError in the parser).

``Repeat(n, S)`` is expanded into n copies by analyze, so the product of the
counts of nested Repeats is bounded as well.
"""

from __future__ import annotations

import json

import pytest

from contingency_dsl import (
    DslError,
    analyze,
    format_program,
    from_dict,
    parse,
    to_dict,
)
from contingency_dsl.annotations.apparatus.extension import ApparatusExtension
from contingency_dsl.annotations.measurement.extension import MeasurementExtension
from contingency_dsl.annotations.stimulus.extension import StimulusExtension
from contingency_dsl.annotations.subjects.extension import SubjectsExtension
from contingency_dsl.annotations.temporal.extension import TemporalExtension
from contingency_dsl.errors import ParseError, SemanticError
from contingency_dsl.extensions import ExtensionRegistry

EXT = ExtensionRegistry.build(
    ApparatusExtension(),
    MeasurementExtension(),
    StimulusExtension(),
    SubjectsExtension(),
    TemporalExtension(),
)
KW = sorted(EXT.all_annotation_keywords)[0]

N400 = "9" * 400
MAX_EXACT = 2**53

# Inputs that put a 400-digit number in each place a number can appear.
HUGE_INPUTS = [
    f"FR {N400}",
    f"VR {N400}",
    f"FI {N400} s",
    f"FI {N400} ms",
    f"FI {N400} min",
    f"VI {N400} s",
    f"FT {N400} s",
    f"FR{N400}",
    f"FR 5 LH {N400} s",
    f"LH = {N400} s\nFR 5",
    f"Conc(FR 5, FR 10, COD={N400} s)",
    f"DRL {N400} s",
    f"DRO {N400} s",
    f"PR {N400}",
    f"PR(linear, start={N400}, increment=1)",
    f"PR(linear, start=1, increment={N400})",
    f"Repeat({N400}, FR 5)",
    f"Lag {N400}",
    f"Lag{N400}",
    "Lag" + "9" * 5000,
    f"Lag({N400})",
    f"Pctl(IRT, {N400})",
    f"Pctl(IRT, 50, window={N400})",
    f"FR 5 ResponseCost(amount={N400})",
    f"Interlock(R0={N400}, T=60 s)",
    f"Adj(ratio, start={N400}, step=1)",
    f"Sidman(SSI={N400} s, RSI=5 s)",
    f"CSOnly(tone, trials={N400})",
    f"Contingency({N400}, 0.1)",
    f"Pair.ForwardDelay(tone, food, isi={N400} s, cs_duration=5 s)",
    f"FR 5 @{KW}(x={N400})",
    f"FR 5 @{KW}(x=-{N400})",
    f"FR 5 @{KW}(x={N400} s)",
    f"phase A:\n  sessions = {N400}\n  FR 5\n",
    f"phase A:\n  sessions >= {N400}\n  FR 5\n",
    f"MTS(comparisons={N400}, consequence=FR 1, ITI=5 s)",
    f"FR 5(FI {N400} s)",
]


def _run_all_stages(text: str) -> None:
    """parse -> print/serialize the parse result -> analyze -> print -> serialize -> deserialize.

    Every stage must either succeed or raise a DslError; the first DslError
    ends the run.
    """
    try:
        program = parse(text, extensions=EXT)
        format_program(program)
        to_dict(program)
        result = analyze(program)
        format_program(result.program)
        data = to_dict(result.program)
        json.dumps(data, allow_nan=False)
        from_dict(data)
    except DslError:
        return


@pytest.mark.parametrize("text", HUGE_INPUTS, ids=lambda t: t.replace(N400, "N400")[:40])
def test_huge_number_ends_in_success_or_dsl_error(text: str) -> None:
    _run_all_stages(text)


@pytest.mark.parametrize(
    "text",
    [f"FR {N400}", f"FI {N400} s", f"Lag{N400}", f"FR 5 @{KW}(x={N400})"],
)
def test_huge_number_is_a_parse_error(text: str) -> None:
    with pytest.raises(ParseError) as excinfo:
        parse(text, extensions=EXT)
    assert "9007199254740992" in str(excinfo.value)


def test_parse_error_points_at_the_number() -> None:
    with pytest.raises(ParseError) as excinfo:
        parse(f"Conc(FR 5,\n  VI {N400} s)")
    span = excinfo.value.span
    assert span is not None
    assert (span.line, span.col) == (2, 6)


def test_largest_exact_integer_is_accepted() -> None:
    program = parse(f"FR {MAX_EXACT}")
    assert format_program(analyze(program).program) == f"FR{MAX_EXACT}"


@pytest.mark.parametrize("text", [f"FR {MAX_EXACT + 1}", "FR 1" + "0" * 16, "FR 1" + "0" * 308])
def test_beyond_largest_exact_integer_is_a_parse_error(text: str) -> None:
    with pytest.raises(ParseError):
        parse(text)


@pytest.mark.parametrize("text", ["FR 1.2.3", "FR 5..", f"FR 5 @{KW}(x=1.2.3)"])
def test_more_than_one_decimal_point_is_a_parse_error(text: str) -> None:
    with pytest.raises(ParseError):
        parse(text, extensions=EXT)


@pytest.mark.parametrize(
    ("text", "canonical"),
    # Fractional values use an interval schedule: ratio values must be integers.
    [("FI 0.5-s", "FI0.5s"), ("FI .5-s", "FI0.5s"), ("FR 5.", "FR5"), ("FR 5." + "9" * 400, "FR6")],
)
def test_ordinary_decimals_are_unchanged(text: str, canonical: str) -> None:
    assert format_program(analyze(parse(text)).program) == canonical


def test_fr_zero_is_still_a_semantic_error() -> None:
    with pytest.raises(SemanticError, match="ATOMIC_NONPOSITIVE_VALUE"):
        analyze(parse("FR 0"))


def test_repeat_up_to_the_limit_is_expanded() -> None:
    analyze(parse("Repeat(100, Repeat(100, FR 5))"))


@pytest.mark.parametrize(
    "text",
    [
        "Repeat(10001, FR 5)",
        "Repeat(101, Repeat(100, FR 5))",
        "Repeat(9007199254740992, FR 5)",
    ],
)
def test_repeat_beyond_the_limit_is_a_semantic_error(text: str) -> None:
    with pytest.raises(SemanticError, match="10000"):
        analyze(parse(text))


def test_repeat_with_a_twenty_digit_count_is_a_dsl_error() -> None:
    with pytest.raises(DslError):
        analyze(parse("Repeat(" + "9" * 20 + ", FR 5)"))
