"""``import`` declarations and the names a module brings in."""

from __future__ import annotations

import pytest

from contingency_dsl import (
    Atomic,
    Compound,
    ExtensionCall,
    ParseError,
    SemanticError,
    analyze,
    format_program,
    from_dict,
    parse,
    to_dict,
)
from contingency_dsl.annotations import SubjectsExtension
from contingency_dsl.extensions import ExtensionRegistry

TEXTS = [
    'import M from "example.org/m@1.0"\nimport N\n\nM.Go(1)',
    'import M\nM.Go(-1, 5-s, "a", true, [1, 2], FR 5, then=Conc(VI 30-s, EXT))',
    "import M\nChain(M.Go(3), FR 5)",
    "import M\nM.Go(1) LH 5-s",
    'import M\n@M.a("x", n=3)\nFI 15-min @M.b',
    "import M\n\nphase A:\n  sessions = 5\n  M.Go()\n\nphase B:\n  sessions = 5\n  EXT",
    "import M\n\nexperiment 1:\n  M.Go(1)\n\nexperiment 2:\n  phase A:\n    sessions = 5\n    M.Go(2)\n  phase B:\n    sessions = 5\n    EXT",
]


@pytest.mark.parametrize("text", TEXTS)
def test_text_and_dict_round_trips(text: str) -> None:
    tree = parse(text)
    assert parse(format_program(tree)) == tree
    assert from_dict(to_dict(tree)) == tree


def test_a_file_without_imports_has_no_imports_field() -> None:
    assert "imports" not in to_dict(parse("FR 5"))


def test_a_module_needs_no_registry_but_a_bare_keyword_does() -> None:
    text = 'import M\n@species("rat")\n@M.a("x")\nFR 5'
    with pytest.raises(ParseError):
        parse(text)
    registry = ExtensionRegistry.build(SubjectsExtension())
    tree = parse(text, extensions=registry)
    assert [a.keyword for a in tree.program_annotations] == ["species", "M.a"]


def test_analyze_keeps_imports_and_expands_schedule_arguments() -> None:
    result = analyze(parse("import M\nlet a = FR 5\nM.Go(a, then=Repeat(2, a))"))
    call = result.program.schedule
    assert [i.name for i in result.program.imports] == ["M"]
    assert isinstance(call, ExtensionCall)
    assert isinstance(call.args[0], Atomic)
    assert isinstance(call.params["then"], Compound)
    assert not result.warnings


def test_analyze_finds_undefined_names_in_arguments() -> None:
    with pytest.raises(SemanticError, match="undefined"):
        analyze(parse("import M\nM.Go(a)"))


@pytest.mark.parametrize(
    "text", ["import M\nM.Go(a=1, 2)", "import M\nM.Go(a=1, a=2)", "import M\nM.Go(1,)", "import M\nM.Go(1"]
)
def test_malformed_arguments_are_refused(text: str) -> None:
    with pytest.raises(ParseError):
        parse(text)


def test_undeclared_import_says_what_to_write() -> None:
    with pytest.raises(SemanticError, match="import M"):
        parse("M.Go(1)")
