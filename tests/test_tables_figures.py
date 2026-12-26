"""表と図が描画・保存できるかを確かめるテスト。"""

import pytest

import psytile
from psytile import (ApaDocument, ApaTable, BarFigure, Rule, Spanner, apa_num,
                     format_p, sup)


def make_table(**kwargs):
    return ApaTable(
        data=[
            "Fixed effects",
            ["Intercept", "2.41***", ".18", "2.06", "2.76"],
            [f"Study time{sup('a')}", ".32**", ".11", ".10", ".54"],
            "Random effects",
            ["Class-level variance", ".21*", ".05", ".11", ".31"],
        ],
        headers=["Effect", "Estimate", "SE", "LL", "UL"],
        spanners=[Spanner("95% CI", 3, 4)],
        indent={1: 1, 2: 1, 4: 1},
        col_align="decimal",
        rules=[Rule(row=4, where="above", cols=(1, 4), weight="hairline")],
        title="Example Table",
        note="The data are fictitious.",
        specific_notes=["Hours per day."],
        probability_note=True,
        **kwargs,
    )


def test_version():
    assert psytile.__version__ == "0.4.1"


# ----------------------------------------------------------------- 数値の整形
@pytest.mark.parametrize("args, expected", [
    ((0.453, 2, False), ".45"),
    ((-0.08, 2, False), "\u2212.08"),      # ハイフンではなくマイナス記号
    ((1.5, 1), "1.5"),
    ((-2.0, 2), "\u22122.00"),
])
def test_apa_num(args, expected):
    assert apa_num(*args) == expected


@pytest.mark.parametrize("p, kwargs, expected", [
    (0.0234, {}, "p = .023"),
    (0.0001, {}, "p < .001"),
    (0.5, {"with_label": False}, ".500"),
])
def test_format_p(p, kwargs, expected):
    assert format_p(p, **kwargs) == expected


# ----------------------------------------------------------------- 表
def test_table_saves_png_and_pdf(tmp_path):
    table = make_table(number=1)
    png = table.save(tmp_path / "t.png")
    pdf = table.save(tmp_path / "t.pdf")
    assert png.stat().st_size > 0
    data = pdf.read_bytes()
    assert data.startswith(b"%PDF")
    # 学術誌が受け付けない Type 3 フォントを埋め込んでいないこと
    assert b"/Type3" not in data


def test_probability_levels_are_detected_from_cells():
    table = make_table()
    cells = [["Intercept", "2.41***"], ["Study time", ".32**"], ["x", ".21*"]]
    assert table._detect_p_levels(cells) == {"*", "**", "***"}
    assert table._detect_p_levels([["a", "1.0***"]]) == {"***"}


def test_only_used_levels_appear_in_probability_note():
    table = make_table()
    text = table.caption.probability_text({"*", "***"})
    assert "*$p$ < .05." in text
    assert "***$p$ < .001." in text
    assert ".01" not in text


def test_cells_with_superscripts_share_the_row_baseline():
    table = make_table()
    fig = table.render()
    y = {t.get_text(): t.get_position()[1] for t in fig.texts}
    stub = next(k for k in y if k.startswith("Study time"))
    assert y[stub] == pytest.approx(y[".32**"])
    assert y[stub] == pytest.approx(y[".54"])


def test_rule_out_of_range_warns():
    table = make_table()
    table.rules.append(Rule(row=99))
    with pytest.warns(UserWarning, match="out of range"):
        table.render()


def test_rules_can_be_turned_off(tmp_path):
    table = make_table(top_rule=None, header_rule="thick", bottom_rule=1.2)
    table.save(tmp_path / "t.png")


# ----------------------------------------------------------------- 図
def test_figures_save(tmp_path):
    doc = ApaDocument(auto_number=True)
    doc.bar(x=["A", "B", "C"], y=[3.1, 4.4, 5.6], yerr=[0.3, 0.4, 0.3],
            significance_bars=[((0, 1), 0.03), ((0, 2), 0.0004)],
            title="Bar", note="Error bars represent standard errors.")
    doc.scatter([1, 2, 3, 4], [2, 3, 5, 4], trendline=True, title="Scatter")
    doc.line(x=["1", "2", "3"], y=[[1, 2, 3], [1, 1.5, 2]],
             legend_labels=["A", "B"], title="Line")
    doc.histogram([1, 2, 2, 3, 3, 3, 4], bins=4, title="Histogram")
    paths = doc.save_all(tmp_path, fmt="png")
    assert [p.name for p in paths] == ["figure1.png", "figure2.png",
                                       "figure3.png", "figure4.png"]
    assert all(p.stat().st_size > 0 for p in paths)


def test_bar_with_negative_values_keeps_lower_part():
    fig = BarFigure(x=["A", "B"], y=[-1.2, 2.4], yerr=[0.3, 0.3])
    bottom, _ = fig.ax.get_ylim()
    assert bottom < -1.2


def test_misspelled_style_option_is_reported():
    with pytest.raises(TypeError, match="font_size"):
        BarFigure(x=["A", "B"], y=[1, 2], fontsize=9)


# ----------------------------------------------------------------- 通し番号
def test_figures_and_tables_are_numbered_separately(tmp_path):
    doc = ApaDocument(auto_number=True)
    f1 = doc.bar(x=["A", "B"], y=[1, 2])
    t1 = doc.table(data=[["a", 1]], headers=["x", "n"])
    f2 = doc.bar(x=["A", "B"], y=[2, 1])
    assert f1.caption_text() == "Figure 1"
    assert t1.caption_text() == "Table 1"
    assert f2.caption_text() == "Figure 2"
    names = [p.name for p in doc.save_all(tmp_path, fmt="png")]
    assert names == ["figure1.png", "table1.png", "figure2.png"]


def test_japanese_labels(tmp_path, recwarn):
    if not psytile.available_japanese_families():
        pytest.skip("和文フォントがない環境")
    doc = ApaDocument(style="jpa", figure_label="図", table_label="表")
    t = doc.table(data=["学年", ["1年生", 18, 36]], headers=["特性", "n", "%"],
                  title="参加者の特性", note="数値は架空のものである。")
    assert t.caption_text() == "表 1"
    t.save(tmp_path / "jp.png")
    assert not [w for w in recwarn if "missing from font" in str(w.message)]
