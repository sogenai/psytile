"""psytile の使用例。

    python demo.py

output/ に figure1〜3, table1〜2 が出力される。
図表の数値はすべて説明用の架空のものである。
"""

import numpy as np

from psytile import ApaDocument, Rule, SigBar, Spanner, apa_num, sup

# 書式と通し番号を1か所で決める。以降の図表はすべてこの設定を共有する。
doc = ApaDocument(auto_number=True, font_size=10, font_family="sans-serif")

# ---------------------------------------------------------------- Figure 1
fig1 = doc.bar(
    x=["Control", "Low dose", "High dose"],
    y=[3.1, 4.4, 5.6],
    yerr=[0.35, 0.42, 0.38],
    xlabel="Condition",
    ylabel="Mean Recall Score",
    significance_bars=[
        ((0, 1), 0.031),                               # タプルでも渡せる
        SigBar(0, 2, p=0.0004, weight="medium"),       # 太さを個別に指定
    ],
    title="Mean Recall Scores as a Function of Dose Condition",
    note="Error bars represent 95% confidence intervals. N = 126.",
    specific_notes={"a": "Two participants were excluded for incomplete data."},
)
fig1.ax.set_yticks(range(0, 9, 2))        # 描画後の微調整はいつでも可能

# ---------------------------------------------------------------- Figure 2
rng = np.random.default_rng(0)
xs = rng.normal(50, 10, 80)
ys = 0.8 * xs + rng.normal(0, 8, 80)
fig2 = doc.scatter(
    xs, ys,
    xlabel="Working Memory Span", ylabel="Comprehension Score",
    trendline=True,
    title="Association Between Working Memory Span and Comprehension",
    note="The dashed line represents the least-squares regression line, "
         "r = .72, p < .001.",
)

# ---------------------------------------------------------------- Figure 3
fig3 = doc.line(
    x=["1", "2", "3", "4", "5"],
    y=[[2.0, 3.1, 4.0, 4.6, 5.0], [1.8, 2.4, 2.9, 3.1, 3.2]],
    xlabel="Session", ylabel="Mean Accuracy",
    legend_labels=["Training", "Control"],
    title="Mean Accuracy Across Sessions by Group",
    note="Error bars are omitted for clarity.",
)

# ---------------------------------------------------------------- Table 1
tbl1 = doc.table(
    data=[
        "Year in school",                                  # 文字列だけの行は全幅の小見出し
        ["First year", 18, 36, 16, 32, 34, 34],
        ["Second year", 20, 40, 21, 42, 41, 41],
        ["Third year or above", 12, 24, 13, 26, 25, 25],
        "Living situation",
        ["With family", 27, 54, 31, 62, 58, 58],
        ["Alone", 23, 46, 19, 38, 42, 42],
        [f"Part-time job{sup('a')}", 29, 58, 33, 66, 62, 62],
    ],
    headers=["Characteristic", "n", "%", "n", "%", "n", "%"],
    spanners=[Spanner("Online program", 1, 2),
              Spanner("Face-to-face program", 3, 4),
              Spanner("Total", 5, 6)],
    indent={1: 1, 2: 1, 3: 1, 5: 1, 6: 1},
    header_style={"style": "italic"},
    cell_styles={(-1, 0): {"style": "normal"}},
    title="Participant Characteristics by Program Format",
    note="N = 100 (n = 50 per program). The data are fictitious.",
    specific_notes={"a": "Participants who reported working at least "
                         "1 hr per week."},
)

# ---------------------------------------------------------------- Table 2
tbl2 = doc.table(
    data=[
        "Fixed effects",
        ["Intercept", "2.41***", ".18", "2.06", "2.76"],
        [f"Study time{sup('a')}", ".32**", ".11", ".10", ".54"],
        [f"Sleep quality{sup('b')}", "−.15*", ".07", "−.29", "−.01"],
        "Random effects",
        ["Class-level variance", ".21***", ".05", ".11", ".31"],
    ],
    headers=["Effect", "Estimate", "SE", "LL", "UL"],
    spanners=[Spanner("95% CI", 3, 4)],
    indent={1: 1, 2: 1, 3: 1, 5: 1},
    col_align="decimal",
    header_style={"style": "italic"},
    cell_styles={(-1, 0): {"style": "normal"}, (-1, 1): {"style": "normal"}},
    rules=[Rule(row=5, where="above", cols=(1, 4), weight="hairline",
                linestyle=":")],
    title="Multilevel Model Predicting Test Scores",
    note="Number of students = 640, number of classes = 32. "
         "CI = confidence interval; LL = lower limit; UL = upper limit. "
         "The data are fictitious.",
    specific_notes=["Hours per day, centered at the sample mean.",
                    "Self-rated on a 5-point scale."],
    probability_note=True,       # 表中のアスタリスクから水準を自動検出
)

paths = doc.save_all("output", fmt="png")
for element, path in zip(doc.elements, paths):
    print(f"{element.caption_text():<10} -> {path}")

# 本文中での参照にはそのまま使える
print("\nAs shown in", fig1.caption_text() + ",", "recall improved with dose.")
print(apa_num(0.4531, 2, leading_zero=False))   # -> .45


# ================================================================= 日本語
# matplotlib には和文フォントが同梱されていないため、初回だけ用意が必要。
#   psytile.install_japanese_font()              # 明示的に取得（約9MB）
#   ApaDocument(japanese=True, download_fonts=True)  # 無ければ自動で取得
# オフライン環境では psytile/_fonts/ に置くか PSYTILE_FONT_DIR を設定する。
import psytile

status = psytile.font_status()
print("\n使用可能な和文フォント:", status["japanese_available"] or "なし")

jp = ApaDocument(japanese=True, download_fonts=True, font_size=10,
                 figure_label="図", table_label="表", note_label="注.")

jp.table(
    data=["学年",
          ["1年生", 18, 36, 16, 32],
          ["2年生以上", 32, 64, 34, 68]],
    headers=["参加者の特性", "n", "%", "n", "%"],
    spanners=[Spanner("オンライン群", 1, 2), Spanner("対面群", 3, 4)],
    indent={1: 1, 2: 1},
    header_style={"style": "italic"},
    cell_styles={(-1, 0): {"style": "normal"}},
    title="実施形態別の参加者の特性",
    note="N = 100（各群 n = 50）。数値は説明用の架空のものである。",
)
jp.bar(
    x=["統制群", "介入群"], y=[3.1, 4.6], yerr=[0.30, 0.35],
    xlabel="条件", ylabel="平均得点",
    significance_bars=[((0, 1), 0.004)],
    title="条件別の平均得点",
    note="エラーバーは95%信頼区間を示す。数値は架空のものである。",
)

# 投稿用にはベクター形式を推奨（Type 3 を避けた CID フォント埋め込みになる）
for path in jp.save_all("output/ja", fmt="pdf"):
    print("  ->", path)
