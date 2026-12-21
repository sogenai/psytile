"""図の追加オプション（原点・軸の省略の印・縦書きラベル・大きさの確認）のテスト。"""

import warnings

import matplotlib.pyplot as plt
import pytest

import psytile
from psytile import (ApaTable, BarFigure, HistogramFigure, LineFigure,
                     ScatterFigure, jpa_style, sup)
from psytile.element import StyledFigure


def quiet(fn, *args, **kwargs):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return fn(*args, **kwargs)


def lims(fig):
    ax = fig.ax
    return ax.get_xlim(), ax.get_ylim()


# ----------------------------------------------------------------- 原点
@pytest.mark.parametrize("origin, x_zero, y_zero", [
    ("both", True, True),
    ("x", True, False),
    ("y", False, True),
    ("auto", False, False),
])
def test_scatter_origin_modes(origin, x_zero, y_zero):
    fig = ScatterFigure([3, 4, 5], [10, 12, 15], origin=origin)
    (x0, _), (y0, _) = lims(fig)
    assert bool(x0 == 0) is x_zero
    assert bool(y0 == 0) is y_zero


def test_origin_true_means_both_and_false_means_none():
    assert psytile.ApaStyle(origin=True).origin == "both"
    assert psytile.ApaStyle(origin=False).origin == "none"
    with pytest.raises(ValueError, match="origin"):
        psytile.ApaStyle(origin="z")


def test_bar_keeps_zero_baseline_by_default():
    fig = BarFigure(x=["A", "B"], y=[52, 61])
    assert fig.ax.get_ylim()[0] == 0


def test_bar_origin_none_truncates_the_value_axis():
    fig = BarFigure(x=["A", "B"], y=[52, 61], origin="none")
    lo, _ = fig.ax.get_ylim()
    assert 0 < lo < 52


def test_origin_never_hides_negative_values():
    fig = ScatterFigure([-2, 1, 3], [-5, 2, 4], origin="both")
    (x0, x1), (y0, y1) = lims(fig)
    assert x0 < -2 and y0 < -5
    assert x1 > 0 and y1 > 0


def test_origin_does_not_touch_categorical_axes():
    fig = BarFigure(x=["A", "B", "C"], y=[1, 2, 3], origin="both")
    x0, _ = fig.ax.get_xlim()
    assert x0 < 0          # 棒の位置（0, 1, 2）の左側の余白はそのまま


def test_histogram_counts_start_at_zero():
    fig = HistogramFigure([5, 6, 6, 7, 7, 7], bins=3, origin="none")
    lo, _ = fig.ax.get_ylim()
    assert lo < 1


# ----------------------------------------------------------------- 軸の省略の印
def _break_markers(fig):
    return [ln for ln in fig.ax.lines
            if ln.get_transform() == fig.ax.transAxes]


def test_axis_break_is_drawn_when_the_axis_does_not_start_at_zero():
    fig = LineFigure(x=[1, 2, 3], y=[420, 380, 350], axis_break=True)
    fig.render()
    assert len(_break_markers(fig)) == 2


def test_axis_break_sits_below_the_lowest_tick_and_data():
    fig = LineFigure(x=[1, 2, 3], y=[420, 380, 330], axis_break=True)
    fig.render()
    lo, hi = fig.ax.get_ylim()
    pos = _break_markers(fig)[0].get_ydata()[0]
    lowest = min([330] + [t for t in fig.ax.get_yticks() if lo <= t <= hi])
    assert lo + pos * (hi - lo) < lowest


def test_axis_break_is_not_drawn_when_zero_is_shown():
    fig = BarFigure(x=["A", "B"], y=[1, 2], axis_break=True)
    fig.render()
    assert _break_markers(fig) == []


def test_axis_break_is_off_by_default():
    fig = LineFigure(x=[1, 2, 3], y=[420, 380, 350])
    fig.render()
    assert _break_markers(fig) == []


# ----------------------------------------------------------------- 目盛り・線
def test_line_with_integer_x_uses_integer_ticks():
    fig = LineFigure(x=[1, 2, 3, 4], y=[1, 2, 3, 2])
    fig.render()
    assert [t.get_text() for t in fig.ax.get_xticklabels()] == \
        ["1", "2", "3", "4"]


def test_jpa_plot_lines_match_the_axis_width():
    style = quiet(jpa_style)
    fig = LineFigure(x=[1, 2, 3], y=[1, 2, 3], style=style)
    fig.render()
    axis_w = style.width(style.axis_width)
    assert fig.ax.lines[0].get_linewidth() == pytest.approx(axis_w)
    bar = BarFigure(x=["A", "B"], y=[1, 2], yerr=[0.1, 0.1], style=style)
    bar.render()
    err = [c for c in bar.ax.collections][0]
    assert err.get_linewidth()[0] == pytest.approx(axis_w)
    assert bar.ax.patches[0].get_linewidth() == pytest.approx(axis_w)


def test_jpa_lines_follow_a_thicker_axis():
    style = quiet(jpa_style, axis_width=1.5)
    bar = BarFigure(x=["A", "B"], y=[1, 2], style=style)
    bar.render()
    assert bar.ax.patches[0].get_linewidth() == pytest.approx(1.5)


# ----------------------------------------------------------------- 縦書きのラベル
def test_japanese_ylabel_is_written_vertically():
    fig = quiet(BarFigure, x=["A", "B"], y=[1, 2], ylabel="平均得点（点）",
                style="jpa")
    fig.render()
    label = fig.ax.yaxis.label
    assert label.get_rotation() == 0
    assert label.get_text() == "平\n均\n得\n点\n︵\n点\n︶"


def test_english_ylabel_stays_rotated_in_jpa():
    fig = quiet(BarFigure, x=["A", "B"], y=[1, 2], ylabel="Score", style="jpa")
    fig.render()
    assert fig.ax.yaxis.label.get_rotation() == 90


def test_apa_never_writes_vertically():
    fig = BarFigure(x=["A", "B"], y=[1, 2], ylabel="Score")
    fig.render()
    assert fig.ax.yaxis.label.get_rotation() == 90


# ----------------------------------------------------------------- 大きさの確認
def test_size_check_reports_the_column_width():
    fig = quiet(BarFigure, x=["A", "B"], y=[1, 2], style="jpa",
                figsize=(3.0, 2.5))
    info = fig.size_check()
    assert info["smallest_pt"] > 0
    assert info["column"] in ("half", "full", "too wide")
    assert info["width_cm_at_7pt"] == pytest.approx(
        fig.figure.get_size_inches()[0] * 2.54 * 7 / info["smallest_pt"],
        abs=0.1)


def test_too_wide_jpa_figure_warns_on_save(tmp_path):
    fig = quiet(BarFigure, x=["A", "B"], y=[1, 2], style="jpa",
                figsize=(9.0, 4.0))
    with pytest.warns(UserWarning, match="14 cm"):
        fig.save(tmp_path / "wide.png")


def test_apa_does_not_check_the_size(tmp_path, recwarn):
    BarFigure(x=["A", "B"], y=[1, 2], figsize=(9.0, 4.0)).save(
        tmp_path / "wide.png")
    assert not [w for w in recwarn if "14 cm" in str(w.message)]


# ----------------------------------------------------------------- ノートブックでの表示
def test_figures_are_not_registered_with_pyplot():
    plt.close("all")
    BarFigure(x=["A", "B"], y=[1, 2]).render()
    ApaTable(data=[["a", 1]], headers=["x", "y"]).render()
    assert plt.get_fignums() == []


def test_elements_display_themselves_in_notebooks():
    t = ApaTable(data=[["a", 1]], headers=["x", "y"])
    data, meta = t._repr_png_()
    assert data.startswith(b"\x89PNG")
    assert meta["width"] > 0 and meta["height"] > 0
    assert isinstance(t.figure, StyledFigure)


def test_figure_keeps_its_fonts_outside_psytile(tmp_path, recwarn):
    """psytile の外で保存し直しても、書式（フォント）が保たれる。"""
    if not psytile.available_japanese_families():
        pytest.skip("和文フォントがない環境")
    fig = quiet(BarFigure, x=["統制群", "介入群"], y=[1, 2],
                ylabel="得点", title="条件別の得点", style="jpa")
    fig.render().savefig(tmp_path / "again.pdf")      # matplotlib の関数で直接
    data = (tmp_path / "again.pdf").read_bytes()
    assert b"/Type3" not in data
    assert not [w for w in recwarn if "missing from font" in str(w.message)]


def test_japanese_text_with_math_does_not_turn_into_boxes(recwarn):
    """和文と数式（上付きの記号・斜体の記号）が混ざっても豆腐にならない。"""
    if not psytile.available_japanese_families():
        pytest.skip("和文フォントがない環境")
    t = quiet(ApaTable, data=[[f"2年生以上{sup('a')}", 32]],
              headers=["特性", "$n$"], specific_notes=["3年生を含む。"],
              note="$N$ = 100（各群 $n$ = 50）。", style="jpa")
    t.to_png()
    texts = [x.get_text() for x in t.figure.texts]
    assert "2年生以上" in texts and "$^{a}$" in texts
    assert "注）" in texts and "$N$" in texts
    assert not [w for w in recwarn if "missing from font" in str(w.message)
                or "dummy" in str(w.message)]


def test_mixed_text_pieces_are_placed_side_by_side():
    style = quiet(jpa_style)
    t = ApaTable(data=[[f"2年生以上{sup('a')}", 32]], headers=["特性", "n"],
                 style=style)
    t.render()
    pieces = {x.get_text(): x for x in t.figure.texts}
    left = pieces["2年生以上"].get_position()[0]
    right = pieces["$^{a}$"].get_position()[0]
    width = t.measurer.width("2年生以上",
                             **t._tk(t._style_for(0, 0, t.body_style), "body"))
    fig_w = t.figure.get_size_inches()[0]
    assert right - left == pytest.approx(width / fig_w, rel=0.05)
