"""ContextExtension — implements ExtensionModule for context-ext.

Schema: contingency-dsl/schema/annotations/procedure-context.schema.json.
"""

from __future__ import annotations

from typing import Any, ClassVar, Mapping, Sequence

from contingency_dsl.ast import Annotation

from .types import ContextAnnotation


class ContextExtension:
    """Context dimension: a label and, optionally, the cues that define it."""

    name: ClassVar[str] = "context-ext"
    version: ClassVar[str] = "0.1.0"
    annotation_categories: ClassVar[Mapping[str, str]] = {"context": "procedure"}

    @property
    def annotation_keywords(self) -> frozenset[str]:
        return frozenset({"context"})

    @property
    def annotation_types(self) -> Mapping[str, type]:
        return {"context": ContextAnnotation}

    def validate(self, annotations: Sequence[Any]) -> list[str]:
        """@context requires a label (str); optional `cues` must be a str."""
        diagnostics: list[str] = []
        for ann in annotations:
            if isinstance(ann, Annotation) and ann.keyword == "context":
                diagnostics.extend(_validate_context(ann))
        return diagnostics

    @property
    def requires(self) -> frozenset[str]:
        return frozenset()


def _validate_context(ann: Annotation) -> list[str]:
    diag: list[str] = []
    params = ann.params or {}
    if not isinstance(ann.positional, str) or not ann.positional:
        diag.append("@context requires a string label")
    if "cues" in params and not isinstance(params["cues"], str):
        diag.append("@context 'cues' must be a string")
    unknown = sorted(set(params) - {"cues"})
    if unknown:
        diag.append(f"@context has unknown parameter(s): {unknown}")
    return diag
