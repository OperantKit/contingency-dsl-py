# contingency-dsl-py

:jp: [日本語版 README](README.ja.md)

**The Python implementation of contingency-dsl.**

It maps a [contingency-dsl](https://github.com/OperantKit/contingency-dsl) expression to a syntax tree, checks the tree, and writes it back as an expression. The tree has a dictionary form, through which the packages of OperantKit exchange procedures. It depends on nothing outside the standard library.

```text
parse          : text → tree | ParseError, SemanticError
analyze        : tree → warnings | SemanticError
format_program : tree → text
```

## Guarantees

| Property | Statement |
|---|---|
| **Totality** | Any text yields either a syntax tree or an error defined by this package. Huge numbers and deep nesting are no exception. |
| **Location** | A syntax error states its line and column. |
| **Round trip** | An expression written back and read again gives the original tree. |
| **Separate checks** | A notation that cannot be read is a `ParseError`; a wrong value, argument, or name is a `SemanticError`. `parse` reports the wrong arguments it meets while reading. `analyze` checks the remaining values and the names, and returns conditions missing from the procedure as warnings. |
| **Inertness** | The source of an `import` is neither fetched nor executed. |
| **Conformance** | Trees and errors are checked against the [conformance suite](https://github.com/OperantKit/contingency-dsl/tree/main/conformance) of contingency-dsl. |

## Interface

```python
from contingency_dsl import ParseError, analyze, parse, to_dict

schedule = to_dict(parse("Conc(VI 30-s, VI 60-s, COD=2-s)"))["schedule"]
print(schedule["combinator"], schedule["params"])
# Conc {'COD': {'value': 2.0, 'time_unit': 's'}}

try:
    parse("Conc(VI 30-s, VI 60-s")
except ParseError as error:
    print(error)
# line 1, col 22: expected RPAREN (Conc closing paren), got EOF ''

for warning in analyze(parse("Conc(VI 30-s, VI 60-s)")).warnings:
    print(warning)
# MISSING_COD: Conc without COD specification — consider adding COD for procedural completeness (Herrnstein, 1961)
```

Nesting is limited to 200 levels and integers to 2^53. An expression beyond either limit is a `ParseError`. [Parsing, checking, and writing back](docs/en/reading-and-checking.md)

## Annotations

An annotation attaches a condition of the Method section, such as the subjects or the apparatus, to a schedule. Extensions define the vocabulary, and a registry passes them to the parser. [Extensions included](docs/en/annotations.md)

### Your own annotations

One extension class adds to the vocabulary.

```python
from contingency_dsl import parse, to_dict
from contingency_dsl.extensions import ExtensionRegistry


class LabExtension:
    name = "my-lab"
    version = "1.0"
    annotation_keywords = frozenset({"houselight"})
    annotation_types = {}
    requires = frozenset()

    def validate(self, annotations):
        return []


registry = ExtensionRegistry.build(LabExtension())
program = parse('VI 60-s @houselight("off", lux=5)', extensions=registry)
note = to_dict(program)["schedule"]["annotations"][0]
print(note["keyword"], note["positional"], note["params"])
# houselight off {'lux': 5}
```

`validate` checks the values and returns messages. Several extensions are passed together to `ExtensionRegistry.build`. Two extensions cannot define the same name.

`@cs` and `@us` of respondent conditioning are in the specification but not included here. They are defined the same way, with `frozenset({"cs", "us"})`.

## Installation

Python 3.11 or newer is required.

```bash
pip install operantkit-contingency-dsl-py
```

The import name is `contingency_dsl`.

## Scope

- Schedules are not executed.
- An expression with annotations needs a registry. Without one, the `@` is a syntax error.
- Respondent procedures of several stages, such as `Renewal(...)`, are not read from text. They are defined by [contingency-respondent-dsl](https://github.com/OperantKit/contingency-respondent-dsl).
- A tree in which a part of a second-order schedule is a `let` name can be turned into a dictionary by `to_dict`, but `from_dict` cannot restore it.

## Position

| Layer | Package |
|---|---|
| Specification | [contingency-dsl](https://github.com/OperantKit/contingency-dsl) |
| **Parsing expressions** | **contingency-dsl-py**, [contingency-dsl-rs](https://github.com/OperantKit/contingency-dsl-rs) |
| Deciding reinforcement | [contingency-py](https://github.com/OperantKit/contingency-py) |
| To and from prose | [contingency-dsl2procedure](https://github.com/OperantKit/contingency-dsl2procedure), [contingency-procedure2dsl](https://github.com/OperantKit/contingency-procedure2dsl) |

## Verification

The conformance suite belongs to contingency-dsl. Without a clone of it next to this repository, the tests that read it are skipped.

```bash
git clone https://github.com/OperantKit/contingency-dsl
git clone https://github.com/OperantKit/contingency-dsl-py
cd contingency-dsl-py
pip install -e '.[test]'
pytest
```

## Documents

- [Several phases, and papers with several experiments](docs/en/reading-and-checking.md#to-a-dictionary-and-back)
- [`import`](docs/en/annotations.md#imports)
- [Notes for AI coding agents](AGENTS.md)
- Citation: [CITATION.cff](CITATION.cff)

MIT License. [LICENSE](LICENSE)
