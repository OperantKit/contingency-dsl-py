# 注釈と import

:gb: [English](../en/annotations.md)

## 同梱の注釈

`@reinforcer("food")` や `@species("rat")` のようなアノテーションは、スケジュールに Method 節の情報 (被験体、装置、刺激、測定) を加えます。アノテーションは拡張モジュールが検査するので、使うものを含むレジストリを渡します。

```python
from contingency_dsl import parse
from contingency_dsl.annotations import StimulusExtension
from contingency_dsl.extensions import ExtensionRegistry

registry = ExtensionRegistry.build(StimulusExtension())
program = parse('FR 5 @reinforcer("food")', extensions=registry)
```

`contingency_dsl.annotations` には 8 つの拡張が入っています: `StimulusExtension`、`TemporalExtension`、`SubjectsExtension`、`ApparatusExtension`、`ComposedExtension`、`ContextExtension`、`DesignExtension`、`MeasurementExtension`。

注釈には、方法の節（`subjects`・`apparatus`・`procedure`・`measurement`）から始まる正式な名前があります。短い名前も同じ注釈を指します。Java で import したクラスを短い名前で書けるのと同じです。

```python
from contingency_dsl import ExtensionRegistry, parse
from contingency_dsl.annotations import SubjectsExtension

registry = ExtensionRegistry.build(SubjectsExtension())
full = parse('@subjects.species("rat") @subjects.sex("male")\nFR 5', extensions=registry)
short = parse('@species("rat") @sex("male")\nFR 5', extensions=registry)
print(full == short)  # True
```

自分の注釈の定義のしかたは README にあります。[自分の注釈を足す →](../../README.ja.md#自分の注釈を足す)

## import

ファイルは `import` で始められます。そのファイルがモジュールの定義する名前を使うことと、モジュールの場所を示します。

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

パーサはモジュールが無くてもこのファイルを読み、引数を書かれたまま残します。出どころを取得したり実行したりはしません。スケジュールを動かす・変換する道具は、そのモジュールに自分で対応している必要があります。モジュールの名前には必ずモジュール名を付けて書きます。`import` 無しで使うと `SemanticError` になります。
