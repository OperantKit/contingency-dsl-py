"""The annotations checked by the table in ``_rules.py``, and the full names of the standard annotations."""
from __future__ import annotations

import pytest

import contingency_dsl.annotations as standard
from contingency_dsl import ExtensionRegistry, ParseError, SemanticError, parse, to_dict

EXTENSIONS = [getattr(standard, name)() for name in standard.__all__]
REGISTRY = ExtensionRegistry.build(*EXTENSIONS)


def codes(text: str) -> list[str]:
    program = parse(text + "\n\nFI 10-s", extensions=REGISTRY)
    return [
        message.split(":")[0]
        for extension in EXTENSIONS
        for message in extension.validate(program.program_annotations)
    ]


@pytest.mark.parametrize(
    "text",
    [
        '@sex("male") @age("3 months") @housing("individual", light_dark="12:12")',
        '@prefeeding(amount="30 g", before=30-min)',
        '@body_weight("80%", basis="free-feeding", tolerance="15 g")',
        '@pretraining(magazine=2, lever=3, criterion="50 presses/session")',
        '@pretraining(magazine="response-independent pellets", lever="none")',
        '@feeder("hopper", min_cycle=500-ms, position="below the key", light="white")',
        '@feeder("pellet dispenser", min_cycle=0.5) @feeder("dipper")',
        '@retracted("both levers", during="the intertrial interval")',
        "@post_blackout(duration=300)",
        '@iti(distribution="exponential", mean=60-s, jitter=10-s)',
        "@iti(mean=3-s, jitter=0)",
        "@random_timer(every=1-s, p=0.0333)",
        '@session_days(7) @exposures(3) @counterbalance("order of the tests")',
        '@session_days("daily")',
        '@signal("tone", level="105 dB", duration=0.5-s)',
        "@session(trials=72)",
        "@probe_policy(baseline_reinforced=true, probe_ratio=0.5)",
    ],
)
def test_valid(text: str) -> None:
    assert codes(text) == []


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("@sex", "SEX_MISSING_VALUE"),
        ("@age(3)", "AGE_INVALID_VALUE"),
        ('@sex("male") @sex("female")', "SEX_MULTIPLE"),
        ('@housing("individual", light_dark=12)', "HOUSING_INVALID_LIGHT_DARK"),
        ("@prefeeding(before=30-min)", "PREFEEDING_MISSING_AMOUNT"),
        ("@body_weight(80)", "BODY_WEIGHT_INVALID_VALUE"),
        ("@pretraining", "PRETRAINING_EMPTY"),
        ("@pretraining(magazine=-1)", "PRETRAINING_INVALID_MAGAZINE"),
        ("@feeder(min_cycle=0.5)", "FEEDER_MISSING_VALUE"),
        ('@feeder("hopper", min_cycle="fast")', "FEEDER_INVALID_MIN_CYCLE"),
        ("@retracted", "RETRACTED_MISSING_VALUE"),
        ("@post_blackout", "POST_BLACKOUT_MISSING_DURATION"),
        ("@post_blackout(duration=0)", "POST_BLACKOUT_INVALID_DURATION"),
        ("@iti(duration=10)", "ITI_MISSING_MEAN"),
        ("@iti(mean=0-s)", "ITI_MEAN_NONPOSITIVE"),
        ("@iti(mean=3-s, jitter=-1)", "ITI_JITTER_NEGATIVE"),
        ('@iti(distribution="normal", mean=3-s)', "ITI_INVALID_DISTRIBUTION"),
        ("@random_timer(p=0.5)", "RANDOM_TIMER_MISSING_EVERY"),
        ("@random_timer(every=1-s, p=1.5)", "RANDOM_TIMER_INVALID_P"),
        ("@session_days(8)", "SESSION_DAYS_INVALID_VALUE"),
        ("@exposures(1.5)", "EXPOSURES_INVALID_VALUE"),
        ("@exposures(0)", "EXPOSURES_INVALID_VALUE"),
        ("@counterbalance", "COUNTERBALANCE_MISSING_VALUE"),
        ('@signal("tone", duration=0-s)', "SIGNAL_INVALID_DURATION"),
        ("@session(blocks=6)", "SESSION_BLOCKS_WITHOUT_BLOCK_SIZE"),
    ],
)
def test_invalid(text: str, code: str) -> None:
    assert codes(text) == [code]


FULL = {
    "subjects": "species strain deprivation history n sex age housing prefeeding body_weight pretraining",
    "apparatus": "chamber interface hardware hw operandum feeder retracted",
    "procedure": "reinforcer sd brief signal clock warmup algorithm post_blackout iti "
    "random_timer context session_days exposures counterbalance",
    "measurement": "session_end baseline steady_state dependent_measure training_volume microstructure phase_end "
    "logging iri_window warmup_exclude session probe_policy",
}


@pytest.mark.parametrize(("category", "name"), [(c, n) for c, names in FULL.items() for n in names.split()])
def test_full_name_is_the_same_annotation(category: str, name: str) -> None:
    short = parse(f'@{name}("a", x=1)\n\nFR 1 @{name}("b")', extensions=REGISTRY)
    assert parse(f'@{category}.{name}("a", x=1)\n\nFR 1 @{category}.{name}("b")', extensions=REGISTRY) == short


def test_every_annotation_of_a_category_is_listed() -> None:
    assert {n: c for c, names in FULL.items() for n in names.split()} == dict(REGISTRY.annotation_categories)


def test_other_category_is_refused() -> None:
    with pytest.raises(ParseError, match="'@apparatus.chamber'"):
        parse('@subjects.chamber("x")\n\nFR 1', extensions=REGISTRY)
    with pytest.raises(ParseError, match="unknown annotation '@subjects.nothing'"):
        parse("@subjects.nothing\n\nFR 1", extensions=REGISTRY)
    with pytest.raises(ParseError, match="unknown annotation '@subjects.sex'"):
        parse('@subjects.sex("male")\n\nFR 1')


@pytest.mark.parametrize("category", FULL)
def test_category_cannot_name_a_module(category: str) -> None:
    with pytest.raises(SemanticError, match="IMPORT_RESERVED_NAME"):
        parse(f"import {category}\n\nFR 1")


def test_full_names_in_phases_and_experiments() -> None:
    text = '@{}sex("male")\n\nexperiment A:\n  phase P:\n    sessions = 2\n    FR 1\n    @{}exposures(3)\n'
    short = parse(text.format("", ""), extensions=REGISTRY)
    assert to_dict(parse(text.format("subjects.", "procedure."), extensions=REGISTRY)) == to_dict(short)
