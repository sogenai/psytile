# PsyTile

APA第7版の書式に沿った**三線表**と**図**を matplotlib で作るための Python パッケージです。

- 表番号（太字）・タイトル（斜体）・本体・注（一般注・特定注・確率注）の構造を自動で組みます
- 罫線は上端・見出し下・下端の3本に加え、任意の行・列範囲に細線／太線を追加できます
- 複数列にまたがる見出し（スパナ見出し）、小数点揃え、行ごとの字下げに対応します
- 図（棒グラフ・散布図・折れ線・ヒストグラム）と表で、通し番号と書式を共有できます
- 和文の表・図にも対応します（日本語フォントの取得機能つき）

## インストール

```bash
pip install git+https://github.com/sogenai/psytile.git
```

Python 3.9 以上、matplotlib、numpy が必要です。

## 使い方

### 表

```python
from psytile import ApaDocument, Spanner, Rule, sup

doc = ApaDocument(auto_number=True, font_size=10)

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

### 図

```python
doc.bar(
    x=["Control", "Low dose", "High dose"],
    y=[3.1, 4.4, 5.6], yerr=[0.35, 0.42, 0.38],
    xlabel="Condition", ylabel="Mean Recall Score",
    significance_bars=[((0, 1), 0.031), ((0, 2), 0.0004)],
    title="Mean Recall Scores as a Function of Dose Condition",
    note="Error bars represent 95% confidence intervals.",
)

doc.save_all("output", fmt="pdf")   # table1.pdf, figure1.pdf ...
```

### 和文の表・図

matplotlib には和文フォントが入っていないため、初回だけフォントを用意します。

```python
import psytile
psytile.install_japanese_font()    # Noto Sans JP（Regular・Bold、約9MB）を取得
psytile.font_status()              # 使われるフォントの確認

jp = psytile.ApaDocument(japanese=True, download_fonts=True,
                         figure_label="図", table_label="表", note_label="注.")
```

OS に和文フォントが入っていれば、ダウンロードは行いません。オフライン環境では、フォントファイルを `psytile/_fonts/` に置くか、環境変数 `PSYTILE_FONT_DIR` でフォルダを指定してください。

ほかのフォントを URL から取得する場合は `install_font_from_url()` を使います。取得したフォントは matplotlib が読み込むので、信頼できる配布元の https の URL を使い、配布元が公開している SHA-256 を `sha256=` に渡してください。指定しないと内容を照合できないため、警告が出ます。

より詳しい例は `demo.py` を参照してください。

## テスト

```bash
pip install pytest
pytest
```

## 注意

- PDF には TrueType（Type 42）でフォントを埋め込みます。Type 3 フォントを受け付けない学術誌にも投稿できます。
- 和文フォントには斜体がないため、和文タイトルは立体で描画されます。

## 免責事項

本パッケージは American Psychological Association（APA）とは関係がなく、APA の承認や推奨を受けたものではありません。「APA Style」は APA の登録商標です。書式の最終的な判断は、*Publication Manual of the American Psychological Association*（第7版）や投稿先の規定を確認してください。

## ライセンス

MIT License（`LICENSE` を参照）。

フォント本体は同梱していません。`install_japanese_font()` で取得する Noto CJK は SIL Open Font License 1.1 で提供されています。フォントを同梱して再配布する場合は、ライセンス全文もあわせて同梱してください（`psytile/_fonts/README.md` を参照）。

変更履歴は `CHANGELOG.md` を参照してください。
