"""和文の扱い（縦書き・上付き文字・禁則処理）のテスト。"""

import matplotlib as mpl
import numpy as np
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from psytile import sup
from psytile import ApaStyle
from psytile.text import (NO_LINE_END, NO_LINE_START, Measurer, _split_units,
                          cjk_safe, has_cjk, vertical_text)


@pytest.mark.parametrize("text, expected", [
    ("平均得点（点）", "平\n均\n得\n点\n︵\n点\n︶"),
    ("反応時間 (ms)", "反\n応\n時\n間\n︵\nms\n︶"),
    ("正答率（%）", "正\n答\n率\n︵\n%\n︶"),
    ("長さ ー 短さ", "長\nさ\n︱\n短\nさ"),
])
def test_vertical_text(text, expected):
    assert vertical_text(text) == expected


def test_vertical_text_falls_back_when_the_font_lacks_vertical_forms():
    assert vertical_text("得点（点）", has_glyph=lambda ch: False) == \
        "得\n点\n（\n点\n）"


def test_has_cjk():
    assert has_cjk("平均")
    assert not has_cjk("Mean score")
    assert not has_cjk(None)


def test_cjk_safe_converts_superscripts_only_in_japanese_text():
    assert cjk_safe(f"2年生以上{sup('a')}") == "2年生以上ᵃ"
    assert cjk_safe(f"Study time{sup('a')}") == f"Study time{sup('a')}"
    assert cjk_safe("平均") == "平均"
    # $^{a}$ と直接書いた場合も同じ
    assert cjk_safe("2年生以上$^{a}$、3年生$^{12}$") == "2年生以上ᵃ、3年生¹²"


def test_cjk_safe_warns_about_other_math_in_japanese_text():
    with pytest.warns(UserWarning, match="math"):
        cjk_safe(r"平均 $\alpha$")


def _draw(text, fontset, letters):
    """数式の既定の書体を letters（"it" は斜体、"rm" は立体）にして描く。"""
    with mpl.rc_context({"mathtext.fontset": fontset,
                         "mathtext.default": letters}):
        fig = Figure(figsize=(1, 0.5), dpi=200)
        canvas = FigureCanvasAgg(fig)
        fig.text(0.2, 0.3, text, fontsize=20)
        canvas.draw()
        return np.array(canvas.buffer_rgba())


@pytest.mark.parametrize("fontset", ["stix", "dejavusans"])
def test_note_markers_are_upright(fontset):
    """注の記号 a は立体。斜体では、小さい a が α に見える。"""
    marker = _draw(sup("a"), fontset, "it")
    assert np.array_equal(marker, _draw("$^{a}$", fontset, "rm"))
    assert not np.array_equal(marker, _draw("$^{a}$", fontset, "it"))


def test_line_breaks_keep_punctuation_off_the_line_start():
    m = Measurer(ApaStyle(japanese=True, english_only=False))
    text = "数値は架空のものである。（各群）。数値は架空のものである。"
    for width in (0.6, 0.8, 1.0, 1.3):
        lines = m.wrap(text, width)
        assert "".join(lines) == text
        assert not any(line[0] in NO_LINE_START for line in lines[1:])
        assert not any(line[-1] in NO_LINE_END for line in lines[:-1])


def test_superscript_marker_stays_with_the_next_word():
    units = [u for u, _ in _split_units(f"{sup('a')}Hours per day.")]
    assert units[0].endswith("Hours")
    units = [u for u, _ in _split_units("ᵃ3年生を含む。")]
    assert units[0] == "ᵃ3"
