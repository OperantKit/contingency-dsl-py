"""Text round-trip for the experiment layer: PhaseSequence and Paper.

For every non-error case in ``conformance/experiment/``,
``to_dict(parse(format_program(parse(x)))) == to_dict(parse(x))``.
"""

from __future__ import annotations

import pytest

from contingency_dsl import format_program, parse, to_dict
from contingency_dsl.experiment import Paper, PhaseSequence

from test_experiment_dict_roundtrip import CASES
from test_conformance import _CONFORMANCE_REGISTRY


@pytest.mark.skipif(not CASES, reason="contingency-dsl conformance not found")
@pytest.mark.parametrize(
    "filename,case", CASES, ids=[f"{fn}::{c['id']}" for fn, c in CASES]
)
def test_experiment_format_roundtrip(filename: str, case: dict) -> None:
    program = parse(case["input"], extensions=_CONFORMANCE_REGISTRY)
    text = format_program(program)
    reparsed = parse(text, extensions=_CONFORMANCE_REGISTRY)
    assert type(reparsed) is type(program)
    assert to_dict(reparsed) == to_dict(program)


def test_format_phase_sequence() -> None:
    seq = parse("phase A: FR 5\nphase B: EXT")
    assert isinstance(seq, PhaseSequence)
    text = format_program(seq)
    assert text == "phase A:\n  FR5\n\nphase B:\n  EXT"
    assert to_dict(parse(text)) == to_dict(seq)


def test_format_phase_criteria() -> None:
    src = (
        "phase Baseline:\n  sessions >= 20\n  stable(cv, threshold=5%, window=6)\n  FR10\n"
        "phase Ext:\n  sessions = 5\n  EXT\n"
        "phase Probe:\n  no_schedule"
    )
    seq = parse(src)
    text = format_program(seq)
    assert "sessions >= 20\n  stable(cv, window=6, threshold=5%)" in text
    assert "sessions = 5" in text
    assert "no_schedule" in text
    assert to_dict(parse(text)) == to_dict(seq)


def test_format_paper() -> None:
    src = "experiment 1:\n  VI 30-s\n\nexperiment 2:\n  phase A: FR 5\n  phase B: EXT"
    paper = parse(src)
    assert isinstance(paper, Paper)
    text = format_program(paper)
    assert text.startswith("experiment 1:\n  VI30s")
    assert to_dict(parse(text)) == to_dict(paper)
