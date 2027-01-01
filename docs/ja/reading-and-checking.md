# 読む・検査する・書き戻す

:gb: [English](../en/reading-and-checking.md)

## 辞書にして書き戻す

スケジュールを構文解析し、普通の辞書として中身を見て、テキストに書き戻します。

```python
from contingency_dsl import ParseError, format_program, from_dict, parse, to_dict

program = parse("Conc(VI 30-s, VI 60-s, COD=2-s)")
ast = to_dict(program)  # 普通の dict。contingency-dsl の AST スキーマに従う
print(ast["schedule"]["combinator"])  # Conc
print([c["value"] for c in ast["schedule"]["components"]])  # [30.0, 60.0]
print(format_program(from_dict(ast)))  # Conc(VI30s, VI60s, COD=2s)

try:
    parse("Conc(VI 30-s,")
except ParseError as error:
    print(error)  # line 1, col 14: unexpected end of input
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

`parse` が検査するのは、構文と、読みながら分かる引数の誤りです。`Lag -1` や、1 つの `Conc` に 2 回書いた `COD` は `SemanticError` になります。`FR 0`・`VI 0-s`・どこにも定義されていない名前は `parse` を通ります。`analyze` は値と名前を検査し、`SemanticError` を出します。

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
