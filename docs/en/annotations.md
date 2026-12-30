# Annotations and imports

:jp: [日本語版](../ja/annotations.md)

## The built-in annotations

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

To define annotations of your own, see the README. [Your own annotations →](../../README.md#your-own-annotations)

## Imports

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
