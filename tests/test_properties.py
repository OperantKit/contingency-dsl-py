"""Property-based tests for parser, printer, and serializer invariants.

Uses hypothesis to generate random ASTs and verify structural laws that
must hold across all inputs (not just fixture-specific ones). The goal is
to catch regressions that don't show up in the curated conformance suite.

Laws checked:

* ``parse(format(parse(text))) == parse(text)`` — print roundtrip invariance
* ``from_dict(to_dict(program)) == program`` — serializer roundtrip
* Commutative combinators (Conc / Alt / Conj) accept either component order
* Atomic → text → Atomic preserves all four dimensions
"""

from __future__ import annotations

import string
from typing import Any, ClassVar, Mapping, Sequence

import pytest
from hypothesis import HealthCheck, assume, given, settings, strategies as st

from contingency_dsl import (
    Atomic,
    Combinator,
    Compound,
    Distribution,
    Domain,
    Program,
    ScheduleType,
    Special,
    format_expr,
    format_program,
    from_dict,
    parse,
    to_dict,
)
from contingency_dsl.extensions import ExtensionRegistry


_DISTS = list(Distribution)
_DOMAINS = list(Domain)
_TIME_UNITS_BY_DOMAIN: dict[Domain, list[str | None]] = {
    Domain.RATIO: [None],
    Domain.INTERVAL: ["s", "ms", "min"],
    Domain.TIME: ["s", "ms", "min"],
}
_SPECIAL_KINDS = ["EXT", "CRF"]
_COMMUTATIVE_COMBINATORS = [Combinator.CONC, Combinator.ALT, Combinator.CONJ]
_NON_COMMUTATIVE_COMBINATORS = [
    Combinator.CHAIN, Combinator.TAND, Combinator.MULT, Combinator.MIX,
]
_RESERVED_KEYWORDS = frozenset({
    "phase", "progressive", "shaping", "experiment",
    "let", "true", "false",
})


@st.composite
def atomics(draw):
    dist = draw(st.sampled_from(_DISTS))
    domain = draw(st.sampled_from(_DOMAINS))
    value = draw(st.integers(min_value=1, max_value=9999))
    unit = draw(st.sampled_from(_TIME_UNITS_BY_DOMAIN[domain]))
    return Atomic(
        schedule_type=ScheduleType(distribution=dist, domain=domain),
        value=float(value),
        time_unit=unit,
    )


@st.composite
def specials(draw):
    return Special(kind=draw(st.sampled_from(_SPECIAL_KINDS)))


@st.composite
def leaf_schedules(draw):
    return draw(st.one_of(atomics(), specials()))


@st.composite
def compound_schedules(draw, combinators):
    n = draw(st.integers(min_value=2, max_value=3))
    components = tuple(draw(leaf_schedules()) for _ in range(n))
    comb = draw(st.sampled_from(combinators))
    return Compound(combinator=comb, components=components)


@st.composite
def any_schedules(draw):
    return draw(
        st.one_of(
            leaf_schedules(),
            compound_schedules(_COMMUTATIVE_COMBINATORS),
            compound_schedules(_NON_COMMUTATIVE_COMBINATORS),
        )
    )


@st.composite
def keyword_strings(draw):
    first = draw(st.sampled_from(list(string.ascii_lowercase)))
    rest = draw(
        st.text(
            alphabet=string.ascii_lowercase + "_",
            min_size=0,
            max_size=10,
        )
    )
    return first + rest


class _SingleKeywordExtension:
    """Minimal ExtensionRegistry plugin exposing one annotation keyword."""

    name: ClassVar[str] = "prop-ext"
    version: ClassVar[str] = "0.1.0"

    def __init__(self, keyword: str) -> None:
        self._kws: frozenset[str] = frozenset({keyword})

    @property
    def annotation_keywords(self) -> frozenset[str]:
        return self._kws

    @property
    def annotation_types(self) -> Mapping[str, type]:
        return {}

    def validate(self, annotations: Sequence[Any]) -> list[str]:
        return []

    @property
    def requires(self) -> frozenset[str]:
        return frozenset()


@given(schedule=any_schedules())
@settings(
    max_examples=200,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_print_roundtrip_is_identity(schedule) -> None:
    program = Program(schedule=schedule)
    text = format_program(program)
    parsed = parse(text)
    assert parsed == program, (
        f"Print roundtrip drift:\n  original: {program!r}\n"
        f"  text:     {text!r}\n  parsed:   {parsed!r}"
    )


@given(schedule=any_schedules())
@settings(
    max_examples=200,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_serializer_roundtrip_is_identity(schedule) -> None:
    program = Program(schedule=schedule)
    d = to_dict(program)
    recovered = from_dict(d)
    assert recovered == program, (
        f"Serializer roundtrip drift:\n  original: {program!r}\n"
        f"  dict:     {d!r}\n  recovered:{recovered!r}"
    )


@given(
    a=leaf_schedules(),
    b=leaf_schedules(),
    comb=st.sampled_from(_COMMUTATIVE_COMBINATORS),
)
@settings(max_examples=100)
def test_commutative_compound_serializes_with_both_orders(a, b, comb) -> None:
    """Conc/Alt/Conj accept either component order and both parse.

    This is a parseability property — it does not assert semantic
    equivalence at the Python-dataclass level (those remain distinct
    AST nodes); the analyzer performs commutative normalisation.
    """
    c_ab = Compound(combinator=comb, components=(a, b))
    c_ba = Compound(combinator=comb, components=(b, a))
    assert parse(format_expr(c_ab)).schedule == c_ab
    assert parse(format_expr(c_ba)).schedule == c_ba


@given(
    value=st.integers(min_value=1, max_value=100),
    keyword=keyword_strings(),
)
@settings(max_examples=80)
def test_annotation_program_level_roundtrip(value, keyword) -> None:
    assume(keyword not in _RESERVED_KEYWORDS)

    registry = ExtensionRegistry.build(_SingleKeywordExtension(keyword))
    text = f"@{keyword}(n={value})\nFR5"
    p1 = parse(text, extensions=registry)
    p2 = parse(format_program(p1), extensions=registry)
    assert p1 == p2


@given(schedule=leaf_schedules())
@settings(max_examples=50)
def test_atomic_roundtrip_preserves_dimensions(schedule) -> None:
    parsed = parse(format_expr(schedule)).schedule
    if isinstance(schedule, Atomic):
        assert isinstance(parsed, Atomic)
        assert parsed.schedule_type == schedule.schedule_type
        assert parsed.value == schedule.value
        assert parsed.time_unit == schedule.time_unit
    else:
        assert parsed == schedule


# ---------------------------------------------------------------------------
# Totality: any input either parses or raises a DslError
# ---------------------------------------------------------------------------
#
# The laws above start from well-formed ASTs. The tests below start from
# arbitrary text and check that the public entry points never leak an
# exception other than ``DslError`` (RecursionError, OverflowError,
# ValueError, KeyError, ...). For text that parses, the result must also
# survive ``format_program`` and ``to_dict`` -> ``from_dict``.

from contingency_dsl import DslError
from contingency_dsl.parser import MAX_NESTING_DEPTH

from test_conformance import _CONFORMANCE_REGISTRY

_GRAMMAR_WORDS = [
    # schedule types and specials
    "FR", "VR", "RR", "FI", "VI", "RI", "FT", "VT", "RT", "EXT", "CRF",
    "DRL", "DRH", "DRO", "PR", "Lag", "Pctl", "Adj", "Interlock", "MTS",
    "Sidman", "TO", "ResponseCost", "PUNISH", "LH",
    # combinators and wrappers
    "Conc", "Alt", "Conj", "Chain", "Tand", "Mult", "Mix", "Overlay",
    "Interp", "Interpolate", "Repeat", "COD", "FRCO", "BO",
    # experiment layer
    "let", "def", "phase", "progressive", "shaping", "experiment",
    "sessions", "stable", "use", "no_schedule", "when",
    # keyword arguments
    "start", "step", "steps", "max", "min", "window", "threshold",
    "count", "trials", "delay", "length", "true",
    # units and identifiers
    "s", "ms", "min", "x", "A", "B",
]
_GRAMMAR_PUNCT = [
    "(", ")", "[", "]", "{", "}", ",", "=", ":", ".", "@", "->", "%",
    "<", ">", ">=", "-", "+", "*", "/", "\n", "  ", "#",
]
_GRAMMAR_NUMBERS = st.one_of(
    st.integers(min_value=0, max_value=100).map(str),
    st.integers(min_value=1, max_value=400).map(lambda n: "9" * n),
    st.decimals(allow_nan=False, allow_infinity=False, places=3).map(str),
    st.sampled_from(["0.5", ".5", "5.", "1.2.3", "1e5", "-1", "inf", "nan"]),
)


def _has_named_second_order(node) -> bool:
    """True when a serialized tree has a SecondOrder whose part is a name.

    The parser accepts a let-bound name as either part (``y(FI 30-s)``),
    but the AST schema and ``from_dict`` accept only Atomic parts, so such a
    dict does not load back (see the xfail test below).
    """
    if isinstance(node, dict):
        if node.get("type") == "SecondOrder" and any(
            isinstance(node.get(k), dict) and node[k].get("type") == "IdentifierRef"
            for k in ("overall", "unit")
        ):
            return True
        return any(_has_named_second_order(v) for v in node.values())
    if isinstance(node, list):
        return any(_has_named_second_order(v) for v in node)
    return False


def _assert_total(text: str, *, extensions=None) -> None:
    """parse, and for a parsed result, print and serialize, raise only DslError."""
    try:
        program = parse(text, extensions=extensions)
    except DslError:
        return
    try:
        format_program(program)
    except DslError:
        pass
    try:
        d = to_dict(program)
    except DslError:
        return
    if _has_named_second_order(d):
        return
    try:
        from_dict(d)
    except DslError:
        pass


_GRAMMAR_TOKENS = st.one_of(
    st.sampled_from(_GRAMMAR_WORDS),
    st.sampled_from(_GRAMMAR_PUNCT),
    _GRAMMAR_NUMBERS,
)

# Mostly values the grammar accepts, so that compound texts get through;
# the edge values above still appear now and then.
_PLAIN_NUMBERS = st.one_of(
    st.integers(min_value=1, max_value=100).map(str),
    st.integers(min_value=1, max_value=100).map(str),
    st.integers(min_value=1, max_value=100).map(str),
    st.sampled_from(["0.5", "2.5", "10.25"]),
    _GRAMMAR_NUMBERS,
)

_LEAF_TEXTS = st.one_of(
    st.builds(
        lambda k, n: f"{k} {n}",
        st.sampled_from(["FR", "VR", "RR", "DRL", "DRH", "DRO", "PR", "Lag"]),
        _PLAIN_NUMBERS,
    ),
    st.builds(
        lambda k, n, u: f"{k} {n}{u}",
        st.sampled_from(["FI", "VI", "RI", "FT", "VT", "RT", "DRL", "DRO", "TO"]),
        _PLAIN_NUMBERS,
        st.sampled_from(["", "-s", " s", "-ms", " min"]),
    ),
    st.sampled_from(["EXT", "CRF", "x", "Pctl(IRT, 50)", "Sidman(SSI=5s, RSI=20s)"]),
)


_ANN_SCALARS = st.one_of(
    _PLAIN_NUMBERS,
    st.builds(lambda n, u: f"{n}{u}", _PLAIN_NUMBERS, st.sampled_from(["s", "min", "ms"])),
    st.builds(lambda n: f"-{n}", _PLAIN_NUMBERS),
    st.sampled_from(['"lever"', '""', "true", "false", "none", "exponential"]),
)
_ANN_VALUES = st.recursive(
    _ANN_SCALARS,
    lambda inner: st.one_of(
        st.lists(inner, max_size=3).map(lambda xs: "[" + ", ".join(xs) + "]"),
        st.lists(
            st.tuples(st.sampled_from(["a", "b", "value", "time_unit", "start"]), inner),
            max_size=3,
        ).map(lambda kvs: "{" + ", ".join(f"{k}={v}" for k, v in kvs) + "}"),
    ),
    max_leaves=6,
)


def _wrap(children):
    return st.one_of(
        st.builds(
            lambda c, xs: f"{c}({', '.join(xs)})",
            st.sampled_from(["Conc", "Alt", "Conj", "Chain", "Tand", "Mult", "Mix"]),
            st.lists(children, min_size=2, max_size=3),
        ),
        st.builds(lambda x: f"({x})", children),
        st.builds(lambda n, x: f"Repeat({n}, {x})", _PLAIN_NUMBERS, children),
        st.builds(lambda x, n: f"{x} LH {n}-s", children, _PLAIN_NUMBERS),
        st.builds(lambda a, b: f"Overlay({a}, {b})", children, children),
        st.builds(lambda x, v: f"{x} @reinforcer(v={v})", children, _ANN_VALUES),
    )


_SCHEDULE_TEXTS = st.recursive(_LEAF_TEXTS, _wrap, max_leaves=8)

_PROGRAM_TEXTS = st.one_of(
    _SCHEDULE_TEXTS,
    st.builds(lambda a, b: f"let a = {a}\n{b}", _SCHEDULE_TEXTS, _SCHEDULE_TEXTS),
    st.builds(
        lambda a, n, b: f"phase A:\n  sessions = {n}\n  {a}\nphase B:\n  {b}",
        _SCHEDULE_TEXTS, _PLAIN_NUMBERS, _SCHEDULE_TEXTS,
    ),
)


@st.composite
def grammar_word_strings(draw):
    """Strings assembled from the DSL's own words, punctuation and numbers.

    Half are a bare sequence of tokens; half are a program built from the
    grammar with one token inserted, so that many inputs get past the first
    few tokens and reach print and serialize.
    """
    if draw(st.booleans()):
        parts = draw(st.lists(_GRAMMAR_TOKENS, max_size=30))
        return draw(st.sampled_from(["", " "])).join(parts)
    text = draw(_PROGRAM_TEXTS)
    if draw(st.booleans()):
        at = draw(st.integers(min_value=0, max_value=len(text)))
        text = text[:at] + draw(_GRAMMAR_TOKENS) + text[at:]
    return text


@st.composite
def nested_strings(draw):
    """One schedule wrapped 1..2*MAX_NESTING_DEPTH times in one nesting form."""
    depth = draw(st.integers(min_value=1, max_value=2 * MAX_NESTING_DEPTH))
    leaf = draw(st.sampled_from(["FR 5", "VI 30-s", "EXT", "FR " + "9" * 400]))
    form = draw(st.sampled_from(
        ["paren", "conc", "chain", "repeat", "annot_array", "annot_object"]
    ))
    if form == "paren":
        return "(" * depth + leaf + ")" * depth
    if form == "conc":
        return "Conc(" * depth + leaf + ", EXT)" * depth
    if form == "chain":
        return "Chain(" * depth + leaf + ", FR 1)" * depth
    if form == "repeat":
        n = draw(st.integers(min_value=1, max_value=3))
        return f"Repeat({n}, " * depth + leaf + ")" * depth
    if form == "annot_array":
        return leaf + " @reinforcer(v=" + "[" * depth + "1" + "]" * depth + ")"
    return leaf + " @reinforcer(v=" + "{a=" * depth + "1" + "}" * depth + ")"


_TOTALITY_SETTINGS = settings(
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)


@given(text=st.text(max_size=200))
@_TOTALITY_SETTINGS
def test_any_text_parses_or_raises_dsl_error(text) -> None:
    _assert_total(text)
    _assert_total(text, extensions=_CONFORMANCE_REGISTRY)


@given(text=grammar_word_strings())
@_TOTALITY_SETTINGS
def test_grammar_word_strings_parse_or_raise_dsl_error(text) -> None:
    _assert_total(text)
    _assert_total(text, extensions=_CONFORMANCE_REGISTRY)


@given(text=nested_strings())
@_TOTALITY_SETTINGS
def test_nested_input_up_to_twice_the_limit_parses_or_raises_dsl_error(text) -> None:
    _assert_total(text, extensions=_CONFORMANCE_REGISTRY)


@pytest.mark.xfail(
    strict=True,
    raises=ValueError,
    reason="from_dict accepts only Atomic parts of a SecondOrder (as the AST "
    "schema does), while the parser accepts a let-bound name",
)
def test_second_order_with_named_part_loads_back_from_dict() -> None:
    program = parse("let y = FR 5\ny(FI 30-s)")
    assert from_dict(to_dict(program)) == program


@pytest.mark.parametrize("text", ["FR ²", "FR ١٠", "VI ³-s", "Lag²"])
def test_non_ascii_digits_are_not_numbers(text) -> None:
    """Counterexamples found by the totality tests: '²' reached Decimal()."""
    _assert_total(text)
    with pytest.raises(DslError):
        parse(f"{text} FR 5" if text == "Lag²" else text)


@pytest.mark.parametrize(
    "text",
    [
        "FR 5 @reinforcer(v={a=1})",
        "FR 5 @reinforcer(v={a={b=2s}, c=[1, none]})",
        "FR 5 @reinforcer(v=none)",
        "FR 5 @reinforcer(v={})",
    ],
)
def test_annotation_object_and_none_values_print_back(text) -> None:
    """Counterexamples found by the totality tests: KeyError / TypeError in print."""
    program = parse(text, extensions=_CONFORMANCE_REGISTRY)
    assert parse(format_program(program), extensions=_CONFORMANCE_REGISTRY) == program
