"""psytile の使用例。

    python demo.py

output/apa/ に APA 第7版（英文）の図表、output/jpa/ に心理学研究（和文）の
図表が出力される。図表の数値はすべて説明用の架空のものである。
"""

import numpy as np

import psytile
from psytile import (ApaDocument, Rule, SigBar, Spanner, apa_num, apa_style,
                     jpa_style, sup)

# ======================================================================
# APA 第7版（英文）
# ======================================================================
# 書式と通し番号を1か所で決める。以降の図表はすべてこの設定を共有する。
doc = ApaDocument(style=apa_style(), font_size=10, font_family="sans-serif")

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
    probability_note=True,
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
# 横軸が 1, 2, 3 ... の整数なら、目盛りもその位置だけになる
fig3 = doc.line(
    x=[1, 2, 3, 4, 5],
    y=[[2.0, 3.1, 4.0, 4.6, 5.0], [1.8, 2.4, 2.9, 3.1, 3.2]],
    xlabel="Session", ylabel="Mean Accuracy",
    legend_labels=["Training", "Control"],
    origin="y",                       # 縦軸だけ 0 から始める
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
    # CI のような略語は斜体にしない（APA 第7版）。統計記号の SE などは斜体
    spanners=[Spanner("95% CI", 3, 4, style={"style": "normal"})],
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
    # 特定注は、一般注の次の段落にまとめて続けて書く（APA 第7版）
    specific_notes=["Hours per day, centered at the sample mean.",
                    "Self-rated on a 5-point scale."],
    probability_note=True,       # 表中のアスタリスクから水準を自動検出
)

paths = doc.save_all("output/apa", fmt="png")
for element, path in zip(doc.elements, paths):
    print(f"{element.caption_text():<10} -> {path}")

# 本文中での参照にはそのまま使える
print("\nAs shown in", fig1.caption_text() + ",", "recall improved with dose.")
print(apa_num(0.4531, 2, leading_zero=False))   # -> .45


# ======================================================================
# 心理学研究（日本心理学会『執筆・投稿の手びき』）・和文
# ======================================================================
# matplotlib には和文フォントが同梱されていないため、初回だけ用意が必要。
# download_fonts=True にすると、明朝体（Noto Serif JP、取得は約14MB）が無ければ取得する。
# オフライン環境では psytile/_fonts/ に置くか PSYTILE_FONT_DIR を設定する。
status = psytile.font_status()
print("\n使用可能な和文フォント:", status["japanese_available"] or "なし")

jp = ApaDocument(style=jpa_style(download_fonts=True), font_size=10)

# 番号は「Table 1」「Figure 1」（日本語の論文でも英語表記）、太字にしない。
# 題は次の行に立体で書き、末尾に句点を付けない。
jp.table(
    data=["学年",
          ["1年生", 18, "36.0", 16, "32.0"],
          [f"2年生以上{sup('a')}", 32, "64.0", 34, "68.0"]],
    headers=["参加者の特性", "$n$", "%", "$n$", "%"],   # 統計記号は斜体
    spanners=[Spanner("オンライン群", 1, 2), Spanner("対面群", 3, 4)],
    indent={1: 1, 2: 1},
    title="実施形態別の参加者の特性",
    # 和文の中でも $...$ で統計記号を斜体にできる
    note="$N$ = 100（各群 $n$ = 50）。数値は説明用の架空のものである。",
    specific_notes=["3年生以上を含む。"],
)
jp.bar(
    x=["統制群", "介入群"], y=[3.1, 4.6], yerr=[0.30, 0.35],
    xlabel="条件", ylabel="平均得点（点）",          # 和文の縦軸ラベルは縦書きになる
    significance_bars=[((0, 1), 0.004)],
    probability_note=True,                           # 「**p < .01.」
    title="条件別の平均得点",
    note="エラーバーは標準誤差を示す。",              # エラーバーの意味は必ず書く
)
jp.line(
    x=[1, 2, 3, 4], y=[[420, 380, 350, 330], [460, 430, 420, 400]],
    xlabel="セッション", ylabel="反応時間 (ms)",
    legend_labels=["訓練群", "統制群"],
    axis_break=True,                 # 縦軸が 0 から始まらないことを示す印
    title="セッションごとの反応時間",
    note="数値は架空のものである。",
)

# 心理学研究では、図の中の最小の文字を 7 pt にしたときの横幅で
# 掲載幅（半ページ 7 cm／全幅 14 cm）が決まる
for element in jp.elements:
    if hasattr(element, "size_check"):
        print(element.caption_text(), element.size_check())

# 投稿用にはベクター形式を推奨（Type 3 を避けた CID フォント埋め込みになる）
for path in jp.save_all("output/jpa", fmt="pdf"):
    print("  ->", path)
