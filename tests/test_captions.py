"""番号・題・注の書き方が、書式ごとの規定どおりになるかのテスト。"""

import warnings

import pytest

from psytile import (ApaTable, BarFigure, apa_style, jpa_style, jpr_style,
                     sup)


def quiet(fn, *args, **kwargs):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return fn(*args, **kwargs)


def table(style, **kwargs):
    kwargs.setdefault("title", "Example")
    return quiet(ApaTable, data=[["a", "1.0*"], ["b", "2.0**"]],
                 headers=["x", "y"], number=1, style=style, **kwargs)


def note_texts(element, levels=None, width=6.0):
    return [line.text for line in element.caption.note_lines(width, levels)]


# ----------------------------------------------------------------- 確率注
def test_apa_probability_note_uses_periods():
    t = table(apa_style(), probability_note=True)
    assert t.caption.probability_text({"*", "**"}) == \
        "*$p$ < .05. **$p$ < .01."


def test_jpa_probability_note_uses_commas():
    t = table(quiet(jpa_style), probability_note=True)
    assert t.caption.probability_text({"*", "**"}) == \
        "*$p$ < .05, **$p$ < .01."


def test_jpr_probability_note_includes_dagger():
    t = table(jpr_style(), probability_note=True)
    assert t.caption.probability_text({"\u2020", "*"}) == \
        "\u2020$p$ < .10, *$p$ < .05."


def test_dagger_is_detected_in_jpr_cells():
    t = quiet(ApaTable, data=[["a", "0.31\u2020"], ["b", "0.52**"]],
              headers=["x", "y"], style="jpr")
    assert t._detect_p_levels([["a", "0.31\u2020"], ["b", "0.52**"]]) == \
        {"\u2020", "**"}


# ----------------------------------------------------------------- 注
def test_apa_note_label_is_italic_and_followed_by_a_space():
    t = quiet(ApaTable, data=[["a", "1.0", "2.0", "3.0"]],
              headers=["Variable", "Mean", "Median", "Mode"], number=1,
              title="Example", note="Fictitious data.")
    assert note_texts(t)[0] == "Note. Fictitious data."
    t.render()
    label = next(x for x in t.figure.texts if x.get_text() == "Note.")
    body = next(x for x in t.figure.texts
                if x.get_text() == " Fictitious data.")
    assert label.get_fontstyle() == "italic"
    assert body.get_fontstyle() == "normal"
    assert label.get_position()[0] < body.get_position()[0]


def test_jpa_note_label_has_no_space():
    t = table(quiet(jpa_style), note="数値は架空のものである。")
    assert note_texts(t)[0].startswith("注）数値は")


def test_specific_notes_run_in_one_paragraph():
    t = table(apa_style(), specific_notes=["One.", "Two."])
    texts = note_texts(t)
    assert len(texts) == 1
    assert texts[0] == f"{sup('a')}One. {sup('b')}Two."


def test_specific_notes_can_be_one_per_line():
    t = table(apa_style(specific_notes_inline=False),
              specific_notes=["One.", "Two."])
    assert note_texts(t) == [f"{sup('a')}One.", f"{sup('b')}Two."]


def test_japanese_specific_notes_join_without_spaces():
    t = table(quiet(jpa_style), specific_notes=["補足1。", "補足2。"])
    assert note_texts(t) == [f"{sup('a')}補足1。{sup('b')}補足2。"]


def test_notes_come_in_the_order_general_specific_probability():
    t = table(apa_style(), note="General.", specific_notes=["Specific."],
              probability_note=True)
    texts = note_texts(t, {"*"})
    assert texts[0].endswith("General.")
    assert texts[1].endswith("Specific.")
    assert texts[2].startswith("*$p$")


# ----------------------------------------------------------------- 番号と題
def test_apa_number_is_bold_and_title_italic():
    t = table(apa_style())
    t.render()
    num = next(x for x in t.figure.texts if x.get_text() == "Table 1")
    title = next(x for x in t.figure.texts if x.get_text() == "Example")
    assert num.get_fontweight() in ("bold", 700)
    assert title.get_fontstyle() == "italic"


def test_jpa_number_and_japanese_title_are_regular():
    t = table(quiet(jpa_style), title="参加者の特性")
    t.render()
    num = next(x for x in t.figure.texts if x.get_text() == "Table 1")
    # 題は表の幅で折り返されることがあるので、書き出しで探す
    title = next(x for x in t.figure.texts
                 if x.get_text().startswith("参加者"))
    assert num.get_fontweight() in ("normal", 400)
    assert title.get_fontstyle() == "normal"


def test_title_ending_with_a_period_warns():
    t = table(quiet(jpa_style), title="参加者の特性。")
    with pytest.warns(UserWarning, match="period"):
        t.render()


def test_figure_caption_labels_follow_the_preset():
    fig = quiet(BarFigure, x=["A", "B"], y=[1, 2], number=2, style="jpa")
    assert fig.caption_text() == "Figure 2"


def test_many_specific_notes_get_letters_beyond_l():
    """特定注が13個以上あっても、記号が m, n, … z, aa と続く。"""
    t = table(apa_style(specific_notes_inline=False),
              specific_notes=["Note."] * 28)
    texts = note_texts(t)
    assert texts[12].startswith(sup('m'))
    assert texts[25].startswith(sup('z'))
    assert texts[26].startswith(sup('aa'))
    assert texts[27].startswith(sup('ab'))
