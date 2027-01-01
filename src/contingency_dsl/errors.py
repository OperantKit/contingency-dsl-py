"""Error types for contingency-dsl parser."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceSpan:
    """Source location for error reporting."""

    line: int
    col: int
    length: int = 1


class DslError(Exception):
    """Base class for all contingency-dsl errors."""

    def __init__(self, message: str, span: SourceSpan | None = None) -> None:
        self.span = span
        if span:
            super().__init__(f"line {span.line}, col {span.col}: {message}")
        else:
            super().__init__(message)


class LexError(DslError):
    """Lexer-level error (invalid characters, unterminated constructs)."""


class ParseError(DslError):
    """The text does not follow the grammar (an unexpected token, a compound
    with one component, an unknown argument name)."""


class SemanticError(DslError):
    """The notation can be read, but a value is out of range, an argument is
    repeated or missing, a time unit is missing or not allowed, or a name
    refers to nothing. Raised by ``parse`` and by ``analyze``."""
