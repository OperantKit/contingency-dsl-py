# contingency-dsl-py

:jp: [日本語版 README](README.ja.md)

contingency-dsl-py reads schedules of reinforcement and conditioning procedures written in the [contingency-dsl](https://github.com/OperantKit/contingency-dsl) notation, such as `Conc(VI 30-s, VI 60-s, COD=2-s)`, and turns them into Python objects or plain dictionaries. It is the Python reference parser for contingency-dsl. Within [OperantKit](https://github.com/OperantKit), [contingency-py](https://github.com/OperantKit/contingency-py) runs the schedules it parses, and [contingency-dsl2procedure](https://github.com/OperantKit/contingency-dsl2procedure) writes the parsed form as Method-section text.

**In short**

- Reads schedules from a simple `FR 5` to nested compound schedules with a changeover delay (COD), limited hold, second-order schedules, multi-phase designs, and respondent procedures.
- Reports a syntax mistake with its line and column when the text is parsed, and `analyze` rejects values and names that the syntax allows but the language does not (such as `FR 0` or an undefined name), so both are found when the file is read, not after the session.
- **Takes annotations of your own.** Name what your lab needs to record, such as `@houselight("off", lux=5)`, and it is read and kept with the schedule. See [Your own annotations](#your-own-annotations).
- Needs nothing outside the Python standard library.

## Installation

Python 3.11 or newer. Install from PyPI. The distribution is named `operantkit-contingency-dsl-py`; the import name is `contingency_dsl`:

```bash
pip install operantkit-contingency-dsl-py
```

## Example

Parse a schedule, look at it as a plain dictionary, and print it back as text:

```python
from contingency_dsl import ParseError, format_program, from_dict, parse, to_dict

program = parse("Conc(VI30s, VI60s, COD=2s)")
ast = to_dict(program)  # plain dict, conforms to the contingency-dsl AST schema
print(ast["schedule"]["combinator"])  # Conc
print([c["value"] for c in ast["schedule"]["components"]])  # [30.0, 60.0]
print(format_program(from_dict(ast)))  # Conc(VI30s, VI60s, COD=2s)

try:
    parse("Conc(VI30s,")
except ParseError as error:
    print(error)  # line 1, col 12: unexpected end of input
```

The dictionary (the parsed form, or AST) is the format the other OperantKit packages exchange. `to_dict` and `from_dict` convert between it and the Python objects; `format_program` writes the canonical text.

A multi-phase design (`phase` blocks, each with its stopping criterion) and a paper with several `experiment` blocks go through the same round trip:

```python
from contingency_dsl import format_program, from_dict, parse, to_dict

design = parse("""
phase Baseline:
  sessions >= 10
  stable(visual, window=5)
  VI 60-s

phase Extinction:
  sessions = 5
  EXT
""")
d = to_dict(design)
print(d["type"], [p["label"] for p in d["phases"]])  # PhaseSequence ['Baseline', 'Extinction']
text = format_program(from_dict(d))
print(text.splitlines()[:2])  # ['phase Baseline:', '  sessions >= 10']
print(to_dict(parse(text)) == d)  # True
```

## Checking values and names

`parse` checks syntax only. `FR 0`, `VI 0-s`, and a name that is never defined pass it; `analyze` checks values and names and raises `SemanticError`:

```python
from contingency_dsl import SemanticError, analyze, parse

program = parse("FR 0")  # the syntax is fine
try:
    analyze(program)
except SemanticError as error:
    print(error)  # ATOMIC_NONPOSITIVE_VALUE: FR must have a positive value (got 0.0); use EXT for extinction

result = analyze(parse("FI 30"))
print([w.split(":")[0] for w in result.warnings])  # ['MISSING_TIME_UNIT']
```

Problems that do not stop a schedule from being read, such as a missing time unit, are returned in `warnings`.

## Annotations

Annotations such as `@reinforcer("food")` or `@species("rat")` add Method-section details (subjects, apparatus, stimuli, measurement) to a schedule. They are checked by extension modules, so pass a registry that includes the ones you use:

```python
from contingency_dsl import parse
from contingency_dsl.annotations import StimulusExtension
from contingency_dsl.extensions import ExtensionRegistry

registry = ExtensionRegistry.build(StimulusExtension())
program = parse('FR 5 @reinforcer("food")', extensions=registry)
```

Eight extensions are included in `contingency_dsl.annotations`: `StimulusExtension`, `TemporalExtension`, `SubjectsExtension`, `ApparatusExtension`, `ComposedExtension`, `ContextExtension`, `DesignExtension`, and `MeasurementExtension`.

An annotation has a full name that begins with its section of the Method: `subjects`, `apparatus`, `procedure` or `measurement`. The short name is the same annotation, as an imported class is in Java:

```python
from contingency_dsl import ExtensionRegistry, parse
from contingency_dsl.annotations import SubjectsExtension

registry = ExtensionRegistry.build(SubjectsExtension())
full = parse('@subjects.species("rat") @subjects.sex("male")\nFR 5', extensions=registry)
short = parse('@species("rat") @sex("male")\nFR 5', extensions=registry)
print(full == short)  # True
```

### Imports

A file can begin with `import`. It says that the file uses names a module defines, and where the module is:

```python
from contingency_dsl import parse

program = parse("""
import Variability from "github.com/example/Variability@1.0"

@Variability.criterion("fixed")
Variability.Threshold(0.5, length=4)
""")
print(program.imports[0].source)  # github.com/example/Variability@1.0
print(program.schedule.module, program.schedule.name, program.schedule.args)  # Variability Threshold (0.5,)
```

The parser reads such a file without the module and keeps the arguments as written. It never downloads or runs the source. A tool that runs or converts schedules has to know the module itself. Names of a module are always written with the module name; using one without its `import` raises `SemanticError`.

### Your own annotations

When your lab needs to record something the eight do not cover, define it. A class with the members of the `ExtensionModule` protocol (`contingency_dsl.extensions`) is enough:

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
print(note["keyword"], note["positional"], note["params"])  # houselight off {'lux': 5}
```

Pass it to `ExtensionRegistry.build` together with the included extensions to use both. Two extensions cannot claim the same keyword; `build` raises `ValueError`.

## Limitations

- This package reads schedules; it does not run them. To decide when a reinforcer is delivered, use [contingency-py](https://github.com/OperantKit/contingency-py).
- Annotated text without a registry fails with a syntax error at the `@` (for example `unexpected token after schedule: AT '@'`), not with a message about the missing extension.
- Not every construct in the specification is read. The respondent annotations `@cs` and `@us` are not covered by the eight included extensions, and the Pavlovian procedures of [contingency-respondent-dsl](https://github.com/OperantKit/contingency-respondent-dsl) (such as `Renewal(...)`) are not read: `parse` accepts `Renewal(ABA)` as a second-order schedule of two names, and `analyze` rejects it as an undefined identifier.

## For contributors

```bash
git clone https://github.com/OperantKit/contingency-dsl
git clone https://github.com/OperantKit/contingency-dsl-py
cd contingency-dsl-py
pip install -e '.[test]'
pytest
```

The conformance and schema tests read the [contingency-dsl](https://github.com/OperantKit/contingency-dsl) clone next to this one; without it they are skipped. Every `python` block in this README and in `README.ja.md` is run by `tests/test_readme_examples.py`. Notes for AI coding agents are in [AGENTS.md](AGENTS.md).

## Citation and license

Cite this package with [CITATION.cff](CITATION.cff). MIT License; see [LICENSE](LICENSE).
