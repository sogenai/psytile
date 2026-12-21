"""README の見本画像（docs/images/*.png）を作り直す。

    python docs/make_images.py

数値はすべて説明用の架空のものである。
"""

from pathlib import Path

from psytile import (ApaDocument, Rule, Spanner, apa_style, jpa_style, sup)

OUT = Path(__file__).resolve().parent / "images"
OUT.mkdir(exist_ok=True)
DPI = 200            # 画像の解像度（README では縮小して表示する）
README_PX_PER_IN = 80  # README での表示倍率（1インチ = 80px。表と図で共通）

# ---------------------------------------------------------- 心理学研究（和文）
jp = ApaDocument(style=jpa_style(download_fonts=True), font_size=10)
table = jp.table(
    data=["学年",
          ["1年生", 18, "36.0", 16, "32.0"],
          [f"2年生以上{sup('a')}", 32, "64.0", 34, "68.0"],
          "居住形態",
          ["家族と同居", 27, "54.0", 31, "62.0"],
          ["一人暮らし", 23, "46.0", 19, "38.0"]],
    headers=["参加者の特性", "$n$", "%", "$n$", "%"],
    spanners=[Spanner("オンライン群", 1, 2), Spanner("対面群", 3, 4)],
    indent={1: 1, 2: 1, 4: 1, 5: 1},
    title="実施形態別の参加者の特性",
    note="$N$ = 100（各群 $n$ = 50）。数値は架空のものである。",
    specific_notes=["3年生以上を含む。"],
)
figure = jp.bar(
    x=["統制群", "介入群"], y=[3.1, 4.6], yerr=[0.30, 0.35],
    xlabel="条件", ylabel="平均得点（点）",
    significance_bars=[((0, 1), 0.004)], probability_note=True,
    figsize=(4.2, 3.4),
    title="条件別の平均得点",
    note="エラーバーは標準誤差を示す。数値は架空のものである。",
)
table.save(OUT / "jpa-table.png", dpi=DPI)
figure.save(OUT / "jpa-figure.png", dpi=DPI)

# ---------------------------------------------------------- APA 第7版（英文）
en = ApaDocument(style=apa_style(), font_size=10)
en_table = en.table(
    data=[
        "Fixed effects",
        ["Intercept", "2.41***", ".18", "2.06", "2.76"],
        [f"Study time{sup('a')}", ".32**", ".11", ".10", ".54"],
        [f"Sleep quality{sup('b')}", "−.15*", ".07", "−.29", "−.01"],
        "Random effects",
        ["Class-level variance", ".21***", ".05", ".11", ".31"],
    ],
    headers=["Effect", "Estimate", "$SE$", "$LL$", "$UL$"],
    spanners=[Spanner("95% CI", 3, 4)],
    indent={1: 1, 2: 1, 3: 1, 5: 1},
    col_align="decimal",
    rules=[Rule(row=5, where="above", cols=(1, 4), weight="hairline",
                linestyle=":")],
    title="Multilevel Model Predicting Test Scores",
    note="CI = confidence interval; LL = lower limit; UL = upper limit. "
         "The data are fictitious.",
    specific_notes=["Hours per day, centered at the sample mean.",
                    "Self-rated on a 5-point scale."],
    probability_note=True,
)
en_figure = en.bar(
    x=["Control", "Low dose", "High dose"],
    y=[3.1, 4.4, 5.6], yerr=[0.35, 0.42, 0.38],
    xlabel="Condition", ylabel="Mean Recall Score",
    significance_bars=[((0, 1), 0.031), ((0, 2), 0.0004)],
    probability_note=True,
    figsize=(4.2, 3.4),
    title="Mean Recall Scores by Dose Condition",
    note="Error bars represent standard errors. The data are fictitious.",
)
en_table.save(OUT / "apa-table.png", dpi=DPI)
en_figure.save(OUT / "apa-figure.png", dpi=DPI)

# README の <img width="..."> に書く幅。どの画像も同じ倍率で縮小するので、
# 表と図の文字の大きさがそろって見える。
for element, name in [(en_table, "apa-table"), (table, "jpa-table"),
                      (en_figure, "apa-figure"), (figure, "jpa-figure")]:
    width_in = element.render().get_size_inches()[0]
    size_kb = (OUT / f"{name}.png").stat().st_size // 1024
    print(f"{name}.png  {size_kb} KB  README width={round(width_in * README_PX_PER_IN)}")
