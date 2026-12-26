# PsyTile

心理学の論文向けの**三線表**と**図**を、学会の書式に合わせて matplotlib で作るための Python パッケージです。

- 書式は**プリセット**で選べます：APA 第7版（英文）、日本心理学会『執筆・投稿の手びき』の「心理学研究」（和文・英文の図表）、Japanese Psychological Research
- 表番号・題・本体・注（一般注・特定注・確率注）の構造を、書式の規定どおりに組みます
- 罫線は上端・見出し下・下端の3本に加え、任意の行・列範囲に細線／太線を追加できます
- 複数列にまたがる見出し（スパナ見出し）、小数点揃え、行ごとの字下げに対応します
- 図（棒グラフ・散布図・折れ線・ヒストグラム）と表で、通し番号と書式を共有できます
- 和文の表・図に対応します（明朝体・ゴシック体の取得機能、縦軸の縦書き、和文中の斜体の統計記号）

<table>
  <tr>
    <th>APA 第7版（英文）</th>
    <th>心理学研究（和文）</th>
  </tr>
  <tr>
    <td valign="top"><img src="docs/images/apa-table.png" width="338" alt="APA 第7版の三線表の見本"></td>
    <td valign="top"><img src="docs/images/jpa-table.png" width="243" alt="心理学研究の三線表の見本"></td>
  </tr>
  <tr>
    <td valign="top"><img src="docs/images/apa-figure.png" width="336" alt="APA 第7版の棒グラフの見本"></td>
    <td valign="top"><img src="docs/images/jpa-figure.png" width="336" alt="心理学研究の棒グラフの見本"></td>
  </tr>
</table>

図表の数値はすべて説明用の架空のものです。画像は `docs/make_images.py` で作り直せます。

## インストール

```bash
pip install git+https://github.com/sogenai/psytile.git@v0.4.1
```

Python 3.9 以上、matplotlib 3.6 以上、numpy、fonttools 4.60.2 以上が必要です（足りないものは自動で入ります）。古い Python では、修正済みの新しい Pillow（matplotlib が使う画像ライブラリ）が入らないことがあるため、Python 3.11 以上をおすすめします。

**PyPI では配布していません。** `pip install psytile` は使わないでください（同じ名前のパッケージが PyPI に現れても、本パッケージとは関係ありません）。

## 書式（プリセット）

| 名前 | 作り方 | 対象 | 番号 | 題 | 注 | 確率注 |
|---|---|---|---|---|---|---|
| `apa` | `apa_style()` | APA 第7版（英文） | **Table 1**（太字） | *斜体* | *Note.* | \*p < .05. \*\*p < .01. |
| `jpa` | `jpa_style()` | 心理学研究（和文の図表） | Table 1（太字にしない） | 立体 | 注） | \*p < .05, \*\*p < .01. |
| `jpa-en` | `jpa_style(language="en")` | 心理学研究（英文の図表） | Table 1（太字にしない） | *斜体* | *Note.* | \*p < .05, \*\*p < .01. |
| `jpr` | `jpr_style()` | Japanese Psychological Research | Table 1（太字にしない） | *斜体* | *Note.* | †p < .10, \*p < .05. |

```python
import psytile
psytile.list_styles()          # 登録されている書式の一覧
psytile.style_info("jpa")      # 根拠にした規定と、すべての設定値
```

書式の項目は、プリセットの上から個別に変えられます（例：`jpa_style(font_size=9)`）。
`apa` は英文用の書式です。`apa_style(japanese=True)` のように和文と組み合わせると、`jpa_style()` を使うよう警告が出ます（描画はそのまま行います）。

## 使い方

### 表（APA 第7版）

```python
from psytile import ApaDocument, Spanner, Rule, apa_style, sup

doc = ApaDocument(style=apa_style(), font_size=10)

# 数値は説明用の架空のものです
doc.table(
    data=[
        "Fixed effects",                                   # 文字列だけの行は全幅の小見出し
        ["Intercept", "2.41***", ".18", "2.06", "2.76"],
        [f"Study time{sup('a')}", ".32**", ".11", ".10", ".54"],
        ["Sleep quality", "−.15*", ".07", "−.29", "−.01"],
        "Random effects",
        ["Class-level variance", ".21***", ".05", ".11", ".31"],
    ],
    headers=["Effect", "Estimate", "SE", "LL", "UL"],
    spanners=[Spanner("95% CI", 3, 4)],                    # 3〜4列目にまたがる見出し
    indent={1: 1, 2: 1, 3: 1, 5: 1},
    col_align="decimal",                                   # 小数点で揃える
    rules=[Rule(row=5, where="above", cols=(1, 4), weight="hairline")],
    title="Multilevel Model Predicting Test Scores",
    note="CI = confidence interval; LL = lower limit; UL = upper limit.",
    specific_notes=["Hours per day, centered at the sample mean."],
    probability_note=True,                                 # 表中のアスタリスクから自動生成
)
```

罫線の太さは `'hairline'`・`'thin'`・`'medium'`・`'thick'` または pt 値で指定します。上端・見出し下・下端の3本は `top_rule`・`header_rule`・`bottom_rule` で変えられ、`None` にすると引きません。

注は「一般注 → 特定注 → 確率注」の順に、それぞれ新しい段落で始めます。特定注が複数あるときは、改行せずに続けて書きます（APA 第7版、心理学研究とも）。1つずつ改行したい場合は `specific_notes_inline=False` を指定します。

### 図

```python
doc.bar(
    x=["Control", "Low dose", "High dose"],
    y=[3.1, 4.4, 5.6], yerr=[0.35, 0.42, 0.38],
    xlabel="Condition", ylabel="Mean Recall Score",
    significance_bars=[((0, 1), 0.031), ((0, 2), 0.0004)],
    probability_note=True,
    title="Mean Recall Scores as a Function of Dose Condition",
    note="Error bars represent 95% confidence intervals.",
)

doc.save_all("output", fmt="pdf")   # table1.pdf, figure1.pdf ...
```

### 心理学研究（和文の図表）

```python
from psytile import ApaDocument, Spanner, jpa_style, sup

# 明朝体の和文フォントが無ければ、初回だけ Noto Serif JP を取得します（約14MB、1分ほど）
jp = ApaDocument(style=jpa_style(download_fonts=True), font_size=10)

jp.table(
    data=["学年",
          ["1年生", 18, "36.0", 16, "32.0"],
          [f"2年生以上{sup('a')}", 32, "64.0", 34, "68.0"]],
    headers=["参加者の特性", "$n$", "%", "$n$", "%"],      # 統計記号は $...$ で斜体
    spanners=[Spanner("オンライン群", 1, 2), Spanner("対面群", 3, 4)],
    indent={1: 1, 2: 1},
    title="実施形態別の参加者の特性",                       # 末尾に句点を付けない
    note="$N$ = 100（各群 $n$ = 50）。数値は架空のものである。",
    specific_notes=["3年生以上を含む。"],
)

jp.bar(
    x=["統制群", "介入群"], y=[3.1, 4.6], yerr=[0.30, 0.35],
    xlabel="条件", ylabel="平均得点（点）",                 # 縦軸の和文ラベルは縦書き
    significance_bars=[((0, 1), 0.004)], probability_note=True,
    title="条件別の平均得点",
    note="エラーバーは標準誤差を示す。",
)
```

`jpa_style()` は『執筆・投稿の手びき（2022年版）』の次の規定に合わせています。

- 番号は和文の論文でも「Table 1」「Figure 1」と書き、太字にしません。題は番号の次の行に書き、末尾に句点を付けません（句点で終わる題には警告が出ます）
- 和文の題は立体（斜体にしない）です。斜体にするのは英語の題だけです
- 全体の注は「注）」で始めます。特定注と確率注は、それぞれ改行せずに続けます。確率注は「\*p < .05, \*\*p < .01.」の形です（\*\*\* も使えます）
- 文字は明朝体（欧文は Times 系）、表の数値は小数点の位置で揃えます
- 縦軸のラベルは、日本語なら縦書きにします（括弧は縦書き用の字形になり、「(ms)」のような欧文は横向きのまま入ります）。英語のラベルは下から上へ書きます
- データの線（折れ線・棒の枠・エラーバー）の太さを、座標軸と同じにします
- 図の中の最小の文字を 7 pt にしたときの横幅が 14 cm を超えると、保存時に警告が出ます（下の「図の大きさの確認」）

手びきでは、論文内の図表は英語か日本語のどちらかに統一し、**原則として英語が望ましい**とされています。英語で作る場合は `jpa_style(language="en")` を使います。また、エラーバーを描く場合は、それが何を表すか（標準誤差、95% 信頼区間など）を注に必ず書いてください。

和文の中に `$N$` や `sup('a')` のような数式を混ぜても、和文が豆腐（□）にならないように、数式の部分とそれ以外を分けて描きます（表・題・注）。軸ラベルと凡例では、`sup()` の記号は ᵃ のような上付きの文字に置き換えます。

### 図のオプション

| 項目 | 値 | 内容 |
|---|---|---|
| `origin` | `"auto"`（既定）・`"both"`・`"x"`・`"y"`・`"none"` | 軸を 0 から始めるか。`"both"` で原点 (0, 0) を含めます。`True` は `"both"`、`False` は `"none"` と同じです |
| `axis_break` | `False`（既定）・`True` | 縦軸が 0 から始まらないとき、軸の下端に省略の印（2本の斜線）を描きます |
| `ylabel_vertical` | `False`・`True`・`"auto"` | 縦軸のラベルを縦書きにするか。`"auto"` は和文のときだけ縦書き（`jpa` の既定） |

```python
doc.scatter(x, y, origin="both")                         # 原点 (0, 0) を含める
doc.bar(x=["A", "B"], y=[52, 61], origin="none",         # 棒グラフの縦軸を途中から
        axis_break=True)
```

`"auto"` では、棒グラフとヒストグラムの縦軸は 0 から始め、そのほかは matplotlib にまかせます。負の値があるときや、カテゴリーの軸（棒グラフの横軸など）は 0 に合わせません。棒グラフの縦軸を途中から始めると差が大きく見えるため、使う場合は `axis_break=True` で省略を示すことをおすすめします。

### 図の大きさの確認（心理学研究）

```python
fig = jp.bar(...)
fig.size_check()
# {'smallest_pt': 9.0, 'width_cm_at_7pt': 10.9, 'column': 'full'}
```

心理学研究では、図の中の最小の文字が 7 pt になるよう縮小したときの横幅が、7 cm 以内なら半ページ幅、14 cm 以内なら全幅で掲載されます。`column` が `'too wide'` のときは、`figsize` を小さくするか文字を大きくしてください。

### ノートブック（Jupyter・Google Colab）での表示

表や図をセルの最後に置くと、その場に表示されます。途中で表示したいときは `.show()` を使います。

```python
t = doc.table(...)
t            # セルの最後に置くと表示される
t.show()     # 途中で表示する
```

psytile の図は matplotlib の `pyplot` に登録しないため、`plt.show()` では表示されません（ほかの図と混ざって書式が崩れるのを防ぐためです）。保存は `.save()` か `doc.save_all()` を使ってください。`.figure.savefig()` で直接保存しても、書式（フォント）は保たれます。

自分で作った Axes に描く場合（`ax=`）は、図を作ってから保存するまでを `style.context()` の中で行うと、目盛りの数字なども同じ書式になります。

```python
import matplotlib.pyplot as plt
style = psytile.jpa_style()
with style.context():
    fig, axes = plt.subplots(1, 2, figsize=(7, 3))
    psytile.BarFigure(x=["A", "B"], y=[1, 2], ax=axes[0], style=style)
    psytile.LineFigure(x=[1, 2, 3], y=[3, 2, 1], ax=axes[1], style=style)
    fig.savefig("figure.pdf")
```

### 書式の追加

学会や研究室の書式は、既存の書式との差分として登録できます。

```python
psytile.register_style(
    "mylab", base="jpa",
    description="研究室の卒業論文の書式",
    table_label="表", figure_label="図",
)
doc = psytile.ApaDocument(style="mylab")
```

### 和文フォント

matplotlib には和文フォントが入っていません。OS に和文フォントがあればそれを使い、無い場合は初回だけ取得します。

```python
import psytile
psytile.install_japanese_font(source="noto-serif-jp")   # 明朝体：Noto Serif JP（取得は約14MB）
psytile.install_japanese_font(source="noto-sans-jp")    # ゴシック体：Noto Sans JP（取得は約10MB）
psytile.font_status()                                    # 使われるフォントと、その形式の確認
```

取得するのは、Google Fonts が配布している TrueType 方式のフォントです。太さを自由に変えられる形式（可変フォント）で配布されているため、初回だけ Regular と Bold の2つの太さを取り出して保存します（1つ10〜30秒ほど。保存されるのは明朝体で約16MB、ゴシック体で約12MB）。2回目からは、保存したものが psytile の作ったファイルと同じ中身かを確かめて使うので、取得も作成もしません。途中で切れていたり別物に変わっていたりしたら、取得し直して置き換えます。

`jpa_style(download_fonts=True)` のように指定すると、書式に合う和文フォント（`jpa` は明朝体）が無いときに自動で取得します。`download_fonts` を指定せず、合うフォントが無い場合は、ほかの和文フォント（ゴシック体など）を警告つきで使います。オフライン環境では、フォントファイルを `psytile/_fonts/` に置くか、環境変数 `PSYTILE_FONT_DIR` でフォルダを指定してください。

使う和文フォントを名前で決めることもできます。

```python
style = psytile.jpa_style(japanese_font="Yu Mincho")     # Windows の游明朝
```

#### PDF に保存するときのフォントの形式

和文フォントには、文字の形の収め方が TrueType 方式のものと CFF 方式のもの（Linux によく入っている Noto Sans CJK / Noto Serif CJK など）があります。matplotlib は CFF 方式のフォントを PDF に正しく埋め込めないため、**CFF 方式の和文フォントで作った PDF は、一部の PDF ビューア（MuPDF を使うものなど）で和文が表示されません**（[#1](https://github.com/sogenai/psytile/issues/1)）。PNG には影響しません。

そのため psytile は、和文フォントが複数あるときは TrueType 方式のものを優先して使います。CFF 方式の和文フォントしかない状態で PDF に保存すると、警告が出ます。その場合は `install_japanese_font()` で TrueType 方式のフォントを取得するか、`japanese_font=` で TrueType 方式のフォントを指定してください。手元のフォントの形式は `psytile.font_status()["japanese_formats"]` で確認できます（`'truetype'` なら問題ありません）。なお、自分で作った図（`ax=`）を `fig.savefig()` で保存するときは警告が出ないので、形式を先に確かめてください。

#### Google Colab で使う

Colab はセッションが終わると中身が消えるため、フォントは毎回取得し直しになります。Google ドライブにフォントの置き場所を作っておくと、2回目からはそこにあるものを使います。

```python
from google.colab import drive
drive.mount("/content/drive")

import os
os.environ["PSYTILE_FONT_DIR"] = "/content/drive/MyDrive/psytile-fonts"   # import psytile より前に

import psytile
psytile.install_japanese_font(source="noto-serif-jp")
```

ほかのフォントを URL から取得する場合は `install_font_from_url()` を使います。取得したフォントは matplotlib が読み込むので、信頼できる配布元の https の URL を使い、配布元が公開している SHA-256 を `sha256=` に渡してください。指定しないと内容を照合できないため、警告が出ます。保存先に同じ名前のファイルがあるときも照合し、違っていれば取得し直して置き換えます。受け取る大きさは 200 MB までです（`max_bytes=` で変えられます）。

`psytile/_fonts/` と `PSYTILE_FONT_DIR` のフォルダにあるフォントは、自分で置いたものも含めてすべて読み込みます（中身の照合はしません）。**他人が書き込めるフォルダは指定しないでください。**

より詳しい例は `demo.py` を参照してください。

## テスト

```bash
pip install pytest
pytest
```

## 注意

- PDF には TrueType（Type 42）でフォントを埋め込みます。Type 3 フォントを受け付けない学術誌にも投稿できます。
- 文字は、欧文の書体を先に、和文の書体を後に並べて指定しています。欧文は欧文書体（Times 系・Arial 系）、和文は和文書体で描かれます。
- 和文フォントは TrueType 方式のものを使ってください。CFF 方式の和文フォントで作った PDF は、一部の PDF ビューアで和文が表示されません（上の「PDF に保存するときのフォントの形式」を参照）。
- 文字列は LaTeX では描きません。matplotlib の `text.usetex` を有効にしていても、psytile の図表では無効になります（表の文字列が LaTeX の命令として実行されるのを防ぐためです）。
- 書式の判断は最終的に、投稿先の最新の規定を確認してください。

## 免責事項

本パッケージは American Psychological Association（APA）および公益社団法人日本心理学会とは関係がなく、その承認や推奨を受けたものではありません。「APA Style」は APA の登録商標です。書式の最終的な判断は、*Publication Manual of the American Psychological Association*（第7版）、日本心理学会『執筆・投稿の手びき』、投稿先の規定を確認してください。

## ライセンス

MIT License（`LICENSE` を参照）。

フォント本体は同梱していません。`install_japanese_font()` で取得する Noto Serif JP / Noto Sans JP は SIL Open Font License 1.1 で提供されています。フォントを同梱して再配布する場合は、ライセンス全文もあわせて同梱してください（`psytile/_fonts/README.md` を参照）。

変更履歴は `CHANGELOG.md` を参照してください。
