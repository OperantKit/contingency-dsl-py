"""Dict round-trip for the experiment layer: PhaseSequence and Paper.

For every non-error case in ``conformance/experiment/``,
``to_dict(from_dict(to_dict(parse(x)))) == to_dict(parse(x))``.
"""

from __future__ import annotations

import json

import pytest

from contingency_dsl import from_dict, parse, to_dict
from contingency_dsl.experiment import Paper, PhaseSequence

from test_conformance import CONFORMANCE_DIR, _CONFORMANCE_REGISTRY

_ERROR_KEYS = ("error", "errors", "expected_error")


def _collect_cases() -> list[tuple[str, dict]]:
    exp_dir = CONFORMANCE_DIR / "experiment"
    if not exp_dir.exists():
        return []
    cases = []
    for path in sorted(exp_dir.glob("*.json")):
        for case in json.loads(path.read_text()):
            if "id" not in case or "input" not in case:
                continue
            if any(k in case for k in _ERROR_KEYS):
                continue
            cases.append((path.name, case))
    return cases


CASES = _collect_cases()


@pytest.mark.skipif(not CASES, reason="contingency-dsl conformance not found")
@pytest.mark.parametrize(
    "filename,case", CASES, ids=[f"{fn}::{c['id']}" for fn, c in CASES]
)
def test_experiment_dict_roundtrip(filename: str, case: dict) -> None:
    program = parse(case["input"], extensions=_CONFORMANCE_REGISTRY)
    d = to_dict(program)
    restored = from_dict(d)
    assert type(restored) is type(program)
    assert to_dict(restored) == d


def test_phase_sequence_from_dict() -> None:
    seq = parse("phase A: FR 5\nphase B: EXT")
    restored = from_dict(to_dict(seq))
    assert isinstance(restored, PhaseSequence)
    assert [p.label for p in restored.phases] == ["A", "B"]
    assert to_dict(restored) == to_dict(seq)


def test_paper_from_dict() -> None:
    paper_cases = [c for fn, c in CASES if fn == "paper.json"]
    if not paper_cases:
        pytest.skip("contingency-dsl conformance not found")
    paper = parse(paper_cases[0]["input"], extensions=_CONFORMANCE_REGISTRY)
    assert isinstance(paper, Paper)
    restored = from_dict(to_dict(paper))
    assert isinstance(restored, Paper)
    assert to_dict(restored) == to_dict(paper)


def test_from_dict_rejects_unknown_top_level_type() -> None:
    with pytest.raises(ValueError, match="Nope"):
        from_dict({"type": "Nope"})
