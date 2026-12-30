"""Annotations that are checked by their arguments alone.

A table instead of a class for each: what an annotation takes, and nothing
about its meaning. The definitions are in contingency-dsl/schema/annotations/.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from contingency_dsl.ast import Annotation

_SECONDS = {"ms": 0.001, "s": 1.0, "min": 60.0}


@dataclass(frozen=True)
class Value:
    """An argument. ``kinds``: string, integer, number, or time (``5-min``, or a number in the unit of @clock)."""

    kinds: tuple[str, ...]
    required: bool = False
    minimum: float | None = None
    above: float | None = None
    maximum: float | None = None
    choices: tuple[str, ...] = ()
    code: str | None = None  # of a value that is not accepted, when it is not <KEYWORD>_INVALID_<ARGUMENT>

    def accepts(self, value: Any) -> bool:
        if isinstance(value, str):
            return "string" in self.kinds and value != "" and (not self.choices or value in self.choices)
        if isinstance(value, dict) and "time" in self.kinds:
            number, unit = value.get("value"), value.get("time_unit")
            value = number * _SECONDS[unit] if isinstance(number, (int, float)) and unit in _SECONDS else None
        elif not {"number", "time"} & set(self.kinds) and not ("integer" in self.kinds and value == _whole(value)):
            return False
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        return (
            (self.minimum is None or value >= self.minimum)
            and (self.above is None or value > self.above)
            and (self.maximum is None or value <= self.maximum)
        )


def _whole(value: Any) -> int | None:
    return int(value) if isinstance(value, (int, float)) and float(value).is_integer() else None


@dataclass(frozen=True)
class Rule:
    value: Value | None = None
    params: Mapping[str, Value] = field(default_factory=dict)
    once: bool = False  # at most one in a program
    some: bool = False  # at least one parameter
    random: str | None = None  # a parameter that needs order="random"


TEXT = Value(("string",), required=True)
OPTIONAL_TEXT = Value(("string",))
DAYS = Value(("number", "string"), minimum=0)

SUBJECTS: Mapping[str, Rule] = {
    "sex": Rule(TEXT, once=True),
    "age": Rule(TEXT, once=True),
    "housing": Rule(TEXT, {"light_dark": OPTIONAL_TEXT}, once=True),
    "body_weight": Rule(TEXT, {"basis": OPTIONAL_TEXT, "tolerance": OPTIONAL_TEXT}, once=True),
    "prefeeding": Rule(params={"amount": TEXT, "before": Value(("time",), minimum=0)}, once=True),
    "pretraining": Rule(params={"magazine": DAYS, "lever": DAYS, "criterion": OPTIONAL_TEXT}, once=True, some=True),
}
APPARATUS: Mapping[str, Rule] = {
    "feeder": Rule(TEXT, {"min_cycle": Value(("time",), minimum=0), "position": OPTIONAL_TEXT, "light": OPTIONAL_TEXT}),
    "retracted": Rule(TEXT, {"during": OPTIONAL_TEXT}),
}
STIMULUS: Mapping[str, Rule] = {
    "reinforcer": Rule(params={
        "clock_resume": Value(("string",), choices=("delivery", "availability", "post_consumption")),
    }),
    "signal": Rule(TEXT, {"level": OPTIONAL_TEXT, "duration": Value(("time",), above=0)}),
}
TEMPORAL: Mapping[str, Rule] = {
    "post_blackout": Rule(params={"duration": Value(("time",), required=True, above=0)}),
    "iti": Rule(params={
        "distribution": Value(("string",), choices=("fixed", "uniform", "exponential")),
        "mean": Value(("time",), required=True, above=0, code="ITI_MEAN_NONPOSITIVE"),
        "jitter": Value(("time",), minimum=0, code="ITI_JITTER_NEGATIVE"),
    }),
    "random_timer": Rule(params={
        "every": Value(("time",), required=True, above=0),
        "p": Value(("number",), required=True, above=0, maximum=1),
    }),
    "components": Rule(params={
        "duration": Value(("time",), above=0),
        "order": Value(("string",), choices=("fixed", "random")),
        "max_in_a_row": Value(("integer",), minimum=1),
        "per_session": Value(("integer",), minimum=1),
        "at_end": Value(("string",), choices=("finish", "cut")),
        "unobtained": Value(("string",), choices=("keep", "cancel")),
    }, once=True, some=True, random="max_in_a_row"),
}
DESIGN: Mapping[str, Rule] = {
    "session_days": Rule(Value(("integer", "string"), required=True, minimum=1, maximum=7)),
    "exposures": Rule(Value(("integer",), required=True, minimum=1)),
    "counterbalance": Rule(TEXT),
}


def validate_rules(annotations: Sequence[Any], rules: Mapping[str, Rule]) -> list[str]:
    found = [a for a in annotations if isinstance(a, Annotation) and a.keyword in rules]
    diagnostics = [message for a in found for message in _check(a, rules[a.keyword])]
    for keyword, count in Counter(a.keyword for a in found).items():
        if count > 1 and rules[keyword].once:
            diagnostics.append(f"{keyword.upper()}_MULTIPLE: at most one @{keyword} is permitted per program")
    return diagnostics


def _check(ann: Annotation, rule: Rule) -> list[str]:
    params = ann.params or {}
    prefix = ann.keyword.upper()
    if rule.some and not set(params) & set(rule.params):
        return [f"{prefix}_EMPTY: @{ann.keyword} requires at least one of {sorted(rule.params)}"]
    arguments = [("value", rule.value, ann.positional)] if rule.value else []
    arguments += [(name, value, params.get(name)) for name, value in rule.params.items()]
    diagnostics: list[str] = []
    for name, value, given in arguments:
        if given is None:
            if value.required:
                diagnostics.append(f"{prefix}_MISSING_{name.upper()}: @{ann.keyword} requires its {name}")
        elif not value.accepts(given):
            code = value.code or f"{prefix}_INVALID_{name.upper()}"
            diagnostics.append(f"{code}: @{ann.keyword} does not accept {given!r} as its {name}")
    if rule.random in params and params.get("order") != "random":
        diagnostics.append(f"{prefix}_{rule.random.upper()}_WITHOUT_RANDOM: {rule.random} requires order=\"random\"")
    return diagnostics
