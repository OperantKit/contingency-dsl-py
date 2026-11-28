"""A CRF link in a chained schedule is not an identity element.

Each link of a chained schedule ends with a change of the discriminative
stimulus, so a CRF link costs one response. With one response per second,
FR 5 reinforces responses 5 and 10, while Chain(CRF, FR 5) and
Chain(FR 5, CRF) reinforce responses 6 and 12. FI 3-s reinforces at 3, 6
and 9 s, while Chain(CRF, FI 3-s) reinforces at 5 and 10 s. The
reinforcement outcome sequences differ, so by the definition of semantic
equivalence (theory.md §2.2.1, Definition 4) the analyzer must not drop the
CRF link.
"""

from __future__ import annotations

import pytest

from contingency_dsl import analyze, parse, to_dict


def _analyzed(source: str) -> object:
    return to_dict(analyze(parse(source)).program)


@pytest.mark.parametrize(
    ("chained", "without_crf"),
    [
        ("Chain(CRF, FR5)", "FR5"),
        ("Chain(CRF, FI3s)", "FI3s"),
        ("Chain(CRF, FI60s)", "FI60s"),
        ("Chain(FR5, CRF)", "FR5"),
        ("Chain(FR5, CRF, FI30s)", "Chain(FR5, FI30s)"),
        ("Chain(CRF, CRF)", "CRF"),
    ],
)
def test_crf_link_is_kept(chained: str, without_crf: str) -> None:
    assert _analyzed(chained) != _analyzed(without_crf)
    assert _analyzed(chained) == to_dict(parse(chained))
