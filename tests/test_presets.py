"""書式のプリセット（apa / jpa / jpa-en / jpr）と登録の仕組みのテスト。"""

import warnings

import pytest

import psytile
from psytile import (ApaStyle, ApaTable, apa_style, get_style, jpa_style,
                     jpr_style, list_styles, register_style, style_info)
from psytile.presets import _PRESETS


def quiet(fn, *args, **kwargs):
    """和文フォントがない環境の警告を無視して書式を作る。"""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return fn(*args, **kwargs)


@pytest.fixture
def clean_registry():
    """テスト中に登録した書式を、終わったら取り除く。"""
    before = dict(_PRESETS)
    yield
    _PRESETS.clear()
    _PRESETS.update(before)


# ----------------------------------------------------------------- 一覧
def test_builtin_presets_are_listed():
    names = list_styles()
    for name in ("apa", "jpa", "jpa-en", "jpr"):
        assert name in names


def test_style_info_names_the_source():
    info = style_info("jpa")
    assert "手びき" in info["source"]
    assert info["base"] == "apa"


def test_unknown_preset_is_reported():
    with pytest.raises(ValueError, match="jpa"):
        get_style("no-such-style")
    with pytest.raises(ValueError):
        style_info("no-such-style")


# ----------------------------------------------------------------- APA
def test_apa_matches_apa7():
    s = apa_style()
    assert s.preset == "apa"
    assert s.number_style.get("weight") == "bold"
    assert s.title_style.get("style") == "italic"
    assert s.note_label == "Note."
    assert s.p_note_separator == ". "
    assert s.origin == "auto"
    assert s.axis_break is False


def test_apa_with_japanese_warns_but_works():
    with pytest.warns(UserWarning, match="jpa_style"):
        quiet_s = ApaStyle(japanese=True)
    assert quiet_s.japanese is True


# ----------------------------------------------------------------- 心理学研究
def test_jpa_follows_the_jpa_manual():
    s = quiet(jpa_style)
    assert s.preset == "jpa"
    assert s.japanese is True
    assert s.table_label == "Table" and s.figure_label == "Figure"
    assert s.number_style.get("weight", "normal") == "normal"   # 番号は太字にしない
    assert s.title_style.get("style", "normal") == "normal"     # 和文の題は立体
    assert s.font_family == "serif"
    assert s.note_label == "注）"
    assert s.table_col_align == "decimal"
    assert s.font_size_min == 7.0
    assert s.size_check is True


def test_jpa_english_uses_italic_titles():
    s = jpa_style(language="en")
    assert s.preset == "jpa-en"
    assert s.japanese is False
    assert s.title_style.get("style") == "italic"
    assert s.note_label == "Note."
    assert s.number_style.get("weight", "normal") == "normal"


def test_jpa_rejects_unknown_language():
    with pytest.raises(ValueError, match="language"):
        jpa_style(language="fr")


def test_jpr_allows_dagger():
    s = jpr_style()
    assert s.font_family == "sans-serif"
    assert s.p_marks()[0] == "\u2020"
    assert s.p_mark(0.07) == "\u2020"
    assert quiet(jpa_style).p_mark(0.07) == "ns"     # † は使わない


def test_p_marks_are_ordered_by_level():
    s = quiet(jpa_style)
    assert s.p_marks() == ["*", "**", "***"]
    assert s.p_mark(0.0004) == "***"
    assert s.p_mark(0.03) == "*"


def test_overrides_are_applied_on_top_of_a_preset():
    s = quiet(jpa_style, figure_label="図", origin="both")
    assert s.figure_label == "図"
    assert s.origin == "both"
    assert s.note_label == "注）"


def test_style_can_be_given_by_name():
    t = quiet(ApaTable, data=[["a", 1]], headers=["x", "y"], style="jpa-en")
    assert t.style.preset == "jpa-en"


# ----------------------------------------------------------------- 登録
def test_register_style_builds_on_a_base(clean_registry):
    register_style("mylab", base="jpa-en", description="研究室の書式",
                   figure_label="Fig.")
    s = get_style("mylab")
    assert s.preset == "mylab"
    assert s.figure_label == "Fig."
    assert s.note_label == "Note."          # 元の書式を引き継ぐ


def test_register_style_rejects_unknown_fields(clean_registry):
    with pytest.raises(TypeError, match="figure_lable"):
        register_style("bad", base="apa", figure_lable="Fig.")


def test_register_style_rejects_unknown_base(clean_registry):
    with pytest.raises(ValueError, match="base"):
        register_style("bad", base="nope")


def test_register_style_does_not_overwrite_by_accident(clean_registry):
    with pytest.raises(ValueError, match="replace"):
        register_style("apa", base=None)


def test_presets_do_not_share_mutable_settings():
    a = apa_style()
    a.number_style["weight"] = "light"
    assert apa_style().number_style["weight"] == "bold"


def test_font_size_out_of_range_warns():
    with pytest.warns(UserWarning, match="text sizes"):
        ApaStyle(font_size=6)


def test_version_exported():
    assert psytile.__version__ == "0.4.0"
