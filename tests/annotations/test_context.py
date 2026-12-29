"""context-ext: @context."""

from __future__ import annotations

import pytest

from contingency_dsl import parse
from contingency_dsl.annotations import ContextExtension
from contingency_dsl.extensions import ExtensionRegistry

REGISTRY = ExtensionRegistry.build(ContextExtension())


def diagnostics(text: str) -> list[str]:
    tree = parse(text, extensions=REGISTRY)
    return ContextExtension().validate(tree.program_annotations)


@pytest.mark.parametrize("text", ['@context("A")\nVI60s', '@context("A", cues="stripes")\nVI60s'])
def test_valid(text: str) -> None:
    assert diagnostics(text) == []


@pytest.mark.parametrize(
    ("text", "word"),
    [
        ("@context\nVI60s", "label"),
        ('@context("")\nVI60s', "label"),
        ('@context("A", cues=3)\nVI60s', "cues"),
        ('@context("A", odor="mint")\nVI60s', "odor"),
    ],
)
def test_invalid(text: str, word: str) -> None:
    assert len(diagnostics(text)) == 1
    assert word in diagnostics(text)[0]
