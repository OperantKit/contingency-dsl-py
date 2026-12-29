# contingency-dsl-py

:gb: [English README](README.md)

contingency-dsl-py は、[contingency-dsl](https://github.com/OperantKit/contingency-dsl) の記法 (`Conc(VI 30-s, VI 60-s, COD=2-s)` など) で書かれた強化スケジュールと条件づけの手続きを読み、Python のオブジェクトや普通の辞書に変換します。contingency-dsl の Python のリファレンスパーサです。[OperantKit](https://github.com/OperantKit) の中では、[contingency-py](https://github.com/OperantKit/contingency-py) がこれで構文解析したスケジュールを実行し、[contingency-dsl2procedure](https://github.com/OperantKit/contingency-dsl2procedure) が構文解析の結果を方法セクション (Method 節) の文章にします。

**要点**

- 単純な `FR 5` から、切り替え遅延 (changeover delay, COD)・制限時間 (limited hold) つきの入れ子の複合スケジュール、二次スケジュール、複数フェーズのデザイン、レスポンデントの手続きまで読めます。
- 構文の誤りは構文解析の時点で行と列つきで報告し、構文としては通るが言語として誤りの値や名前 (`FR 0`、定義されていない名前など) は `analyze` が見つけます。どちらもセッションの後ではなくファイルを読んだ時点で見つかります。
- **注釈を自分で定義して足せます。** `@houselight("off", lux=5)` のように、研究室で記録したい項目に名前を付ければ、スケジュールと一緒に読み取って残します。[自分の注釈を足す](#自分の注釈を足す)を見てください。
- Python の標準ライブラリ以外は何も要りません。

## インストール

Python 3.11 以上が必要です。PyPI から入れます。配布名は `operantkit-contingency-dsl-py`、import 名は `contingency_dsl` です。

```bash
pip install operantkit-contingency-dsl-py
```

## 例

スケジュールを構文解析し、普通の辞書として中身を見て、テキストに書き戻します。

```python
from contingency_dsl import ParseError, format_program, from_dict, parse, to_dict

program = parse("Conc(VI30s, VI60s, COD=2s)")
ast = to_dict(program)  # 普通の dict。contingency-dsl の AST スキーマに従う
print(ast["schedule"]["combinator"])  # Conc
print([c["value"] for c in ast["schedule"]["components"]])  # [30.0, 60.0]
print(format_program(from_dict(ast)))  # Conc(VI30s, VI60s, COD=2s)

try:
    parse("Conc(VI30s,")
except ParseError as error:
    print(error)  # line 1, col 12: unexpected end of input
```

この辞書 (構文解析の結果。AST とも呼びます) が、OperantKit のパッケージどうしがやり取りする形式です。`to_dict` と `from_dict` はこの辞書と Python のオブジェクトを相互に変換し、`format_program` は正規の形のテキストを書き出します。

複数フェーズのデザイン (`phase` のブロックごとに移行の基準を持つ) と、`experiment` のブロックを並べた論文も、同じように辞書とテキストを行き来します。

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

## 値と名前の検査

`parse` が検査するのは構文だけです。`FR 0`・`VI 0-s`・どこにも定義されていない名前は `parse` を通ります。`analyze` は値と名前を検査し、`SemanticError` を出します。

```python
from contingency_dsl import SemanticError, analyze, parse

program = parse("FR 0")  # 構文は正しい
try:
    analyze(program)
except SemanticError as error:
    print(error)  # ATOMIC_NONPOSITIVE_VALUE: FR must have a positive value (got 0.0); use EXT for extinction

result = analyze(parse("FI 30"))
print([w.split(":")[0] for w in result.warnings])  # ['MISSING_TIME_UNIT']
```

時間の単位が無いなど、スケジュールを読むのを妨げない問題は `warnings` に返ります。

## アノテーション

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

### import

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

### 自分の注釈を足す

8 つの拡張に無い項目を記録したいときは、自分で定義します。`ExtensionModule` プロトコル (`contingency_dsl.extensions`) の要素を持つクラスを 1 つ書けば使えます。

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

同梱の拡張と一緒に `ExtensionRegistry.build` へ渡せば、両方を使えます。同じ名前の注釈を 2 つの拡張が持つと、`build` が `ValueError` を出します。

## 制限

- このパッケージはスケジュールを読むだけで、実行はしません。強化子をいつ提示するかを決めるには [contingency-py](https://github.com/OperantKit/contingency-py) を使います。
- アノテーションつきのテキストをレジストリなしで渡すと、拡張が無いという内容ではなく、`@` の位置の構文エラー (例: `unexpected token after schedule: AT '@'`) になります。
- 仕様のすべての構文を読めるわけではありません。レスポンデント用のアノテーション `@cs` と `@us` は同梱の 8 つの拡張では扱えず、[contingency-respondent-dsl](https://github.com/OperantKit/contingency-respondent-dsl) の Pavlov 型の手続き (`Renewal(...)` など) は読めません。`parse` は `Renewal(ABA)` を名前 2 つの二次スケジュールとして受け付け、`analyze` が定義されていない名前として止めます。

## 開発に参加する人へ

```bash
git clone https://github.com/OperantKit/contingency-dsl
git clone https://github.com/OperantKit/contingency-dsl-py
cd contingency-dsl-py
pip install -e '.[test]'
pytest
```

適合テストとスキーマのテストは、隣に置いた [contingency-dsl](https://github.com/OperantKit/contingency-dsl) の clone を読みます。clone が無いとそれらのテストは飛ばされます。この README と `README.md` の `python` ブロックは、すべて `tests/test_readme_examples.py` で実行されます。AI のコーディングエージェント向けの説明は [AGENTS.md](AGENTS.md) にあります。

## 引用とライセンス

このパッケージを引用するときは [CITATION.cff](CITATION.cff) を使ってください。MIT License です。[LICENSE](LICENSE) を参照してください。
