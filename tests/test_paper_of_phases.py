"""A paper whose experiments have phases (experiment/paper.md §7.3)."""

import pytest

from contingency_dsl import parse
from contingency_dsl.errors import ParseError

BODIES = {
    "phase": "  phase A:\n    sessions = 2\n    FR 1\n",
    "no_schedule": "  phase A:\n    no_schedule\n",
    "stable": "  phase A:\n    FR 1\n    stable(visual)\n",
    "shaping": "  shaping LeverPress:\n    target = \"LeverPress\"\n    method = artful\n    approximations = [\"orient\", \"press\"]\n",
    "progressive": "  progressive R:\n    steps n = [1, 2]\n    sessions = 1\n    FR {n}\n",
}


@pytest.mark.parametrize("body", sorted(BODIES))
def test_an_experiment_follows_phases(body):
    text = f"experiment 1:\n{BODIES[body]}\nexperiment 2:\n  phase B:\n    FR 5\n"
    paper = parse(text)
    assert [e.label for e in paper.experiments] == ["1", "2"]
    first, second = (e.body.phases for e in paper.experiments)
    assert first == parse(f"experiment 1:\n{BODIES[body]}").experiments[0].body.phases
    assert [p.label for p in second] == ["B"]


def test_an_experiment_after_bare_phases_is_refused():
    with pytest.raises(ParseError):
        parse("phase A:\n  FR 1\n\nexperiment 2:\n  FR 5\n")
