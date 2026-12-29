"""DesignExtension — how the conditions of an experiment were run.

Provides @session_days, @exposures and @counterbalance.
Schema: contingency-dsl/schema/annotations/procedure-design.schema.json.
"""
from __future__ import annotations

from typing import Any, ClassVar, Mapping, Sequence

from .._rules import DESIGN, validate_rules


class DesignExtension:
    name: ClassVar[str] = "design-ext"
    version: ClassVar[str] = "0.1.0"
    annotation_categories: ClassVar[Mapping[str, str]] = dict.fromkeys(DESIGN, "procedure")

    @property
    def annotation_keywords(self) -> frozenset[str]:
        return frozenset(DESIGN)

    @property
    def annotation_types(self) -> Mapping[str, type]:
        return {}

    def validate(self, annotations: Sequence[Any]) -> list[str]:
        return validate_rules(annotations, DESIGN)

    @property
    def requires(self) -> frozenset[str]:
        return frozenset()


__all__ = ["DesignExtension"]
