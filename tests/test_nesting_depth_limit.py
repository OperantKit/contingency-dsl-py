"""Deeply nested input must fail with a positioned ParseError, not RecursionError.

The parser is recursive descent, so an input nested deeper than the
interpreter's recursion limit used to escape as a bare ``RecursionError``.
``parse`` now counts the open brackets ``(``, ``[`` and ``{`` that are still
unclosed and rejects the token that opens level ``MAX_NESTING_DEPTH + 1``.
"""

from __future__ import annotations

import pytest

from contingency_dsl import ParseError, parse
from contingency_dsl.annotations.apparatus.extension import ApparatusExtension
from contingency_dsl.annotations.measurement.extension import MeasurementExtension
from contingency_dsl.annotations.stimulus.extension import StimulusExtension
from contingency_dsl.annotations.subjects.extension import SubjectsExtension
from contingency_dsl.annotations.temporal.extension import TemporalExtension
from contingency_dsl.extensions import ExtensionRegistry
from contingency_dsl.parser import MAX_NESTING_DEPTH

EXT = ExtensionRegistry.build(
    ApparatusExtension(),
    MeasurementExtension(),
    StimulusExtension(),
    SubjectsExtension(),
    TemporalExtension(),
)
KW = sorted(EXT.all_annotation_keywords)[0]


def _paren(n: int) -> str:
    return "(" * n + "FR 5" + ")" * n


def _conc(n: int) -> str:
    return "Conc(FR 5, " * n + "FR 5" + ")" * n


def _alternating(n: int) -> str:
    heads = ("Conc(FR 5, " if i % 2 == 0 else "Chain(FR 5, " for i in range(n))
    return "".join(heads) + "FR 5" + ")" * n


def _repeat(n: int) -> str:
    return "Repeat(1, " * n + "FR 5" + ")" * n


def _annotation_array(n: int) -> str:
    return f"FR 5 @{KW}(x=" + "[" * n + "1" + "]" * n + ")"


def _annotation_object(n: int) -> str:
    return f"FR 5 @{KW}(x=" + "{a=" * n + "1" + "}" * n + ")"


def _paren_annotated(n: int) -> str:
    return "(" * n + "FR 5" + f" @{KW})" * n


def _paren_limited_hold(n: int) -> str:
    return "(" * n + "FR 5" + ") LH 5 s" * n


def _respondent_in_conc(n: int) -> str:
    pair = "Pair.Simultaneous(tone, food)"
    return f"Conc({pair}, " * n + pair + ")" * n


# (name, builder, extra brackets). Level n of each builder opens n brackets
# plus `extra`: annotation arrays and objects sit inside the `(` of the
# annotation's argument list, and the innermost `Pair.Simultaneous(...)`
# opens one more.
KINDS = [
    ("paren", _paren, 0),
    ("compound", _conc, 0),
    ("compound_alternating", _alternating, 0),
    ("repeat", _repeat, 0),
    ("annotation_array", _annotation_array, 1),
    ("annotation_object", _annotation_object, 1),
    ("paren_annotated", _paren_annotated, 0),
    ("paren_limited_hold", _paren_limited_hold, 0),
    ("respondent_in_conc", _respondent_in_conc, 1),
]


def _parse(source: str):
    return parse(source, extensions=EXT)


def test_limit_value() -> None:
    assert MAX_NESTING_DEPTH == 200


@pytest.mark.parametrize("depth", [500, 2000])
@pytest.mark.parametrize(("name", "build", "offset"), KINDS, ids=[k[0] for k in KINDS])
def test_deep_nesting_raises_parse_error(name, build, offset, depth) -> None:
    with pytest.raises(ParseError) as info:
        _parse(build(depth))
    message = str(info.value)
    assert str(MAX_NESTING_DEPTH) in message
    assert info.value.span is not None
    assert info.value.span.line == 1


@pytest.mark.parametrize(("name", "build", "offset"), KINDS, ids=[k[0] for k in KINDS])
def test_depth_at_limit_still_parses(name, build, offset) -> None:
    _parse(build(MAX_NESTING_DEPTH - offset))


@pytest.mark.parametrize(("name", "build", "offset"), KINDS, ids=[k[0] for k in KINDS])
def test_one_past_limit_is_rejected(name, build, offset) -> None:
    with pytest.raises(ParseError):
        _parse(build(MAX_NESTING_DEPTH - offset + 1))


def test_error_points_at_the_bracket_that_exceeds_the_limit() -> None:
    source = "(" * (MAX_NESTING_DEPTH + 1) + "FR 5" + ")" * (MAX_NESTING_DEPTH + 1)
    with pytest.raises(ParseError) as info:
        parse(source)
    span = info.value.span
    assert (span.line, span.col) == (1, MAX_NESTING_DEPTH + 1)
    assert f"line 1, col {MAX_NESTING_DEPTH + 1}" in str(info.value)


def test_error_position_on_a_later_line() -> None:
    source = "let a = FR 5\n" + "(" * 300 + "a" + ")" * 300
    with pytest.raises(ParseError) as info:
        parse(source)
    assert (info.value.span.line, info.value.span.col) == (2, MAX_NESTING_DEPTH + 1)


@pytest.mark.parametrize("n", [10_000, 100_000])
def test_unclosed_open_brackets_raise_parse_error(n: int) -> None:
    with pytest.raises(ParseError):
        parse("(" * n)


def test_closed_brackets_do_not_accumulate() -> None:
    # Many sibling groups at shallow depth are fine: depth is the number of
    # brackets open at once, not the total number of brackets.
    source = "Conc(" + ", ".join(["(FR 5)"] * 1000) + ")"
    parse(source)


def test_let_chain_parse_does_not_raise_recursion_error() -> None:
    lines = ["let a0 = FR 5"]
    for i in range(1, 501):
        comb = "Conc" if i % 2 else "Chain"
        lines.append(f"let a{i} = {comb}(a{i - 1}, FI 5 s)")
    lines.append("a500")
    parse("\n".join(lines))


def test_recursion_error_from_deep_caller_becomes_parse_error() -> None:
    # Safety net: an input within the bracket limit can still exhaust the
    # stack when the caller is already deep. It must surface as a DslError.
    import sys

    def recurse(k: int):
        if k == 0:
            return parse(_conc(MAX_NESTING_DEPTH))
        return recurse(k - 1)

    frame, current = sys._getframe(), 0
    while frame is not None:
        frame, current = frame.f_back, current + 1
    # Leave ~100 frames: enough to enter parse, too few for 200 levels.
    headroom = sys.getrecursionlimit() - current - 100
    with pytest.raises(ParseError):
        recurse(headroom)
