# contingency-dsl-py

:gb: [English README](README.md)

**contingency-dsl の Python 実装。**

[contingency-dsl](https://github.com/OperantKit/contingency-dsl) の式を構文木に写し、その構文木を検査し、式へ書き戻す。構文木は辞書として表され、OperantKit のパッケージはこの辞書を介して手続きを受け渡す。標準ライブラリのほかに依存を持たない。

```text
parse          : 文字列 → 構文木 | ParseError, SemanticError
analyze        : 構文木 → 警告の列 | SemanticError
format_program : 構文木 → 文字列
```

## 保証

| 性質 | 内容 |
|---|---|
| **全域性** | どの文字列も、構文木か、このパッケージの定めるエラーのどちらかになる。巨大な数と深い入れ子も例外としない。 |
| **位置の特定** | 構文エラーは行と列を示す。 |
| **往復可能性** | 書き戻した式を読むと、もとの構文木に戻る。 |
| **検査の分離** | 読めない書き方は `ParseError`、値・引数・名前の誤りは `SemanticError` とする。`parse` は、読みながら見つけた引数の誤りを報告する。`analyze` は残りの値と名前を検査し、手続きとして欠けている条件を警告として返す。 |
| **不活性** | `import` の出どころを取得せず、実行もしない。 |
| **適合性** | 構文木とエラーを、contingency-dsl の[適合テスト](https://github.com/OperantKit/contingency-dsl/tree/main/conformance)と照合する。 |

## インタフェース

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

入れ子の深さは 200 段、整数は 2^53 を上限とし、超えた式は `ParseError` とする。[構文解析・検査・書き戻し](docs/ja/reading-and-checking.md)

## 注釈

注釈は、被験体や装置のような Method 節の条件をスケジュールに添える。注釈の語彙は拡張が定め、拡張はレジストリとしてパーサに渡す。[同梱の拡張](docs/ja/annotations.md)

### 自分の注釈を足す

語彙は、拡張のクラスを 1 つ定義して広げる。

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

`validate` は値を検査し、メッセージを返す。複数の拡張は `ExtensionRegistry.build` にまとめて渡す。同じ名前を 2 つの拡張が定義することはできない。

レスポンデント条件づけの `@cs` と `@us` は、仕様にあるが同梱していない。同じ方法で、`frozenset({"cs", "us"})` として定義する。

## 導入

Python 3.11 以上を要する。

```bash
pip install operantkit-contingency-dsl-py
```

import 名は `contingency_dsl` である。

## 境界

- スケジュールを実行しない。
- 注釈を含む式には、レジストリを要する。レジストリがなければ `@` の位置で構文エラーとする。
- `Renewal(...)` のような多段階のレスポンデント手続きを、文字列からは読まない。これは [contingency-respondent-dsl](https://github.com/OperantKit/contingency-respondent-dsl) が定める。
- 二次スケジュールの成分を `let` の名前で書いた構文木は、`to_dict` で辞書にできるが、`from_dict` で戻せない。

## 位置

| 層 | パッケージ |
|---|---|
| 仕様 | [contingency-dsl](https://github.com/OperantKit/contingency-dsl) |
| **式の解析** | **contingency-dsl-py**、[contingency-dsl-rs](https://github.com/OperantKit/contingency-dsl-rs) |
| 強化の判定 | [contingency-py](https://github.com/OperantKit/contingency-py) |
| 文章との変換 | [contingency-dsl2procedure](https://github.com/OperantKit/contingency-dsl2procedure)、[contingency-procedure2dsl](https://github.com/OperantKit/contingency-procedure2dsl) |

## 検証

適合テストは contingency-dsl が持つ。隣に clone がないと、それを読むテストは飛ばされる。

```bash
git clone https://github.com/OperantKit/contingency-dsl
git clone https://github.com/OperantKit/contingency-dsl-py
cd contingency-dsl-py
pip install -e '.[test]'
pytest
```

## 文書

- [複数のフェーズと、複数の実験を含む論文](docs/ja/reading-and-checking.md#辞書にして書き戻す)
- [`import`](docs/ja/annotations.md#import)
- [AI のコーディングエージェント向けの案内](AGENTS.md)
- 引用: [CITATION.cff](CITATION.cff)

MIT ライセンス。[LICENSE](LICENSE)
