"""The type of an error, for inputs the conformance suite does not contain.

A value out of range, a repeated or missing argument, and a wrong time unit
are a ``SemanticError``; text that does not follow the grammar is a
``ParseError``.
"""

from __future__ import annotations

import pytest

from contingency_dsl import ParseError, SemanticError, parse


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("MTS(comparisons=3, consequence=CRF, ITI=5s, LH=0s)", SemanticError),
        ("MTS(comparisons=3, consequence=CRF, ITI=5s, LH=-3s)", SemanticError),
        ("MTS(comparisons=3, consequence=CRF, ITI=5s, LH=3)", SemanticError),
        ("MTS(comparisons=3, consequence=CRF, ITI=5s, correction=maybe)", SemanticError),
        ("GoNoGo(responseWindow=-5s, consequence=CRF, ITI=10s)", SemanticError),
        ("Adj(delay, start=10s, step=1s, min=-5s)", SemanticError),
        ("Interlock(R0=250, T=-5s)", SemanticError),
        ("Lag(5s)", SemanticError),
        ("LH = -5s\nFR5", SemanticError),
        ("COD = -2s\nConc(FR5, FR6)", SemanticError),
        ("FR5(EXT)", SemanticError),
        ("FR5(CRF)", SemanticError),
        ("DRL5s MTS(comparisons=3, consequence=CRF, ITI=5s)", SemanticError),
        ("progressive A:\n  steps v = [1, 2]\n  sessions = 5\n  sessions = 6\n  FR {v}", SemanticError),
        ("FR -5", ParseError),
        ("Conc(FR5)", ParseError),
        ("Overlay(FR5)", ParseError),
        ("Interpolate(FR5, count=3)", ParseError),
        ("Lag(5, size=2)", ParseError),
        ("Adj(delay, start=10s, step=1s, size=3s)", ParseError),
        ("DiscrimAv()", ParseError),
    ],
)
def test_error_type(text: str, error: type[Exception]) -> None:
    with pytest.raises(error) as caught:
        parse(text)
    assert type(caught.value) is error
    assert caught.value.span is not None


LET = "let a = MTS(comparisons=3, consequence=CRF, ITI=5s)\n"


@pytest.mark.parametrize("text", ["DRL5s", "Lag5", "PR 5", "Pctl(IRT, 50)"])
def test_a_modifier_on_the_next_line_is_another_expression(text: str) -> None:
    program = parse(LET + text)
    assert program.bindings[0].name == "a"
