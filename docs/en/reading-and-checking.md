# Reading, checking, and writing back

:jp: [日本語版](../ja/reading-and-checking.md)

## To a dictionary and back

Parse a schedule, look at it as a plain dictionary, and print it back as text:

```python
from contingency_dsl import ParseError, format_program, from_dict, parse, to_dict

program = parse("Conc(VI 30-s, VI 60-s, COD=2-s)")
ast = to_dict(program)  # plain dict, conforms to the contingency-dsl AST schema
print(ast["schedule"]["combinator"])  # Conc
print([c["value"] for c in ast["schedule"]["components"]])  # [30.0, 60.0]
print(format_program(from_dict(ast)))  # Conc(VI30s, VI60s, COD=2s)

try:
    parse("Conc(VI 30-s,")
except ParseError as error:
    print(error)  # line 1, col 14: unexpected end of input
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

`parse` checks the syntax and the arguments it reads: `Lag -1` or a `COD` written twice in one `Conc` raises `SemanticError`. `FR 0`, `VI 0-s`, and a name that is never defined pass it; `analyze` checks values and names and raises `SemanticError`:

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
