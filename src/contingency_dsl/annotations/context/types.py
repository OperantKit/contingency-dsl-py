"""Annotation dataclass for context-ext."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ContextAnnotation:
    """Parsed @context annotation.

    Examples:
        @context("A")
        @context("A", cues="black-white-stripes+peppermint")
    """

    label: str
    cues: str | None = None
