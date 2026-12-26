"""フォントの形式（TrueType / CFF）の扱いのテスト。通信は行わない。

小さなテスト用フォントをその場で作って確かめる
（https://github.com/sogenai/psytile/issues/1）。
"""

import io
import shutil
import warnings

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from matplotlib import font_manager

from psytile import ApaStyle, ApaTable, BarFigure, element, fonts


# ----------------------------------------------------------------- テスト用フォント
def _draw(pen):
    pen.moveTo((100, 100))
    pen.lineTo((100, 700))
    pen.lineTo((500, 700))
    pen.lineTo((500, 100))
    pen.closePath()


def make_font(path, family, style="Regular", weight=400, cff=False,
              variable=False):
    """'A' だけを持つ小さなフォントを作る。"""
    fb = FontBuilder(1000, isTTF=not cff)
    order = [".notdef", "space", "A"]
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({32: "space", 65: "A"})
    ps = f"{family.replace(' ', '')}-{style}"
    if cff:
        glyphs = {}
        for name in order:
            pen = T2CharStringPen(600, None)
            _draw(pen)
            glyphs[name] = pen.getCharString()
        fb.setupCFF(ps, {"FullName": f"{family} {style}"}, glyphs, {})
        lsb = {n: glyphs[n].calcBounds(None)[0] for n in order}
    else:
        glyphs = {}
        for name in order:
            pen = TTGlyphPen(None)
            _draw(pen)
            glyphs[name] = pen.glyph()
        fb.setupGlyf(glyphs)
        lsb = {n: fb.font["glyf"][n].xMin for n in order}
    fb.setupHorizontalMetrics({n: (600, lsb[n]) for n in order})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": family, "styleName": style,
                       "psName": ps})
    fb.setupOS2(sTypoAscender=800, usWinAscent=800, usWinDescent=200,
                usWeightClass=weight)
    fb.setupPost()
    if variable:
        fb.setupFvar([("wght", 100, 200, 900, "Weight")], [])
    fb.save(str(path))
    return path


# ----------------------------------------------------------------- 形式の判定
def test_outline_format(tmp_path):
    tt = make_font(tmp_path / "a.ttf", "Psy Format A")
    cff = make_font(tmp_path / "b.otf", "Psy Format B", cff=True)
    assert fonts._outline_format(str(tt)) == "truetype"
    assert fonts._outline_format(str(cff)) == "cff"
    assert fonts._outline_format(str(tmp_path / "missing.ttf")) is None


def test_truetype_twin_is_preferred(tmp_path, clean_font_manager):
    """同じ名前の CFF 版と TrueType 版があれば、TrueType 版が使われる。"""
    cff = make_font(tmp_path / "Twin-Regular.otf", "Psy Twin", cff=True)
    tt = make_font(tmp_path / "Twin-Regular.ttf", "Psy Twin")
    fonts._register_files([cff])          # 古い CFF 版が先に登録されていても
    fonts._register_files([tt])
    path = font_manager.findfont(
        font_manager.FontProperties(family="Psy Twin"),
        fallback_to_default=False)
    assert path == str(tt)
    assert fonts.font_format("Psy Twin") == "truetype"


# ----------------------------------------------------------------- 取得
def test_install_makes_static_truetype_fonts(tmp_path, monkeypatch,
                                             clean_font_manager):
    variable = make_font(tmp_path / "var.ttf", "Psy Var Test", style="Thin",
                         weight=200, variable=True)
    spec = fonts.FontSource(key="psy-test", family="Psy Var Test",
                            generic="serif", url="https://example.com/v.ttf",
                            sha256="0" * 64, size=1, stem="PsyVarTest")
    monkeypatch.setitem(fonts.SOURCES, "psy-test", spec)
    calls = []

    def fake_download(url, dest, sha256=None, **kwargs):
        calls.append(url)
        shutil.copy(variable, dest)
        return dest

    monkeypatch.setattr(fonts, "_download", fake_download)
    dest = tmp_path / "fonts"
    family = fonts.install_japanese_font(source="psy-test", dest=dest,
                                         progress=False)
    assert family == "Psy Var Test"
    assert sorted(p.name for p in dest.iterdir()) == [
        "PsyVarTest-Bold.ttf", "PsyVarTest-Regular.ttf"]   # 可変フォントは残さない
    for weight, value in (("Regular", 400), ("Bold", 700)):
        font = TTFont(str(dest / f"PsyVarTest-{weight}.ttf"))
        assert "fvar" not in font                             # 太さが固定されている
        assert font["OS/2"].usWeightClass == value
        assert font["name"].getDebugName(1) == "Psy Var Test"
        assert font["name"].getDebugName(2) == weight
    bold = font_manager.findfont(
        font_manager.FontProperties(family="Psy Var Test", weight="bold"),
        fallback_to_default=False)
    assert bold.endswith("PsyVarTest-Bold.ttf")

    # 2回目は取得しない
    fonts.install_japanese_font(source="psy-test", dest=dest, progress=False)
    assert len(calls) == 1


# ----------------------------------------------------------------- PDF の警告
def _style_with(family):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ApaStyle(japanese=True, english_only=False,
                        japanese_font=family)


@pytest.mark.parametrize("cff, fmt, warns", [
    (True, "pdf", True),
    (True, "eps", True),
    (True, "png", False),       # PNG には影響しない
    (False, "pdf", False),      # TrueType なら問題ない
])
def test_pdf_warns_about_cff_japanese_font(tmp_path, monkeypatch,
                                           clean_font_manager, cff, fmt,
                                           warns):
    monkeypatch.setattr(element, "_warned_fonts", set())
    family = f"Psy Embed {'CFF' if cff else 'TT'}"
    path = make_font(tmp_path / ("f.otf" if cff else "f.ttf"), family, cff=cff)
    fonts._register_files([path])
    style = _style_with(family)
    assert style.japanese_family == family
    t = ApaTable(data=[["A", 1]], headers=["A", "A"], style=style)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        t.save(io.BytesIO(), format=fmt)
    hits = [w for w in caught if "CFF outlines" in str(w.message)]
    assert bool(hits) is warns


def test_pdf_warning_is_shown_once(tmp_path, monkeypatch, clean_font_manager):
    monkeypatch.setattr(element, "_warned_fonts", set())
    path = make_font(tmp_path / "f.otf", "Psy Once CFF", cff=True)
    fonts._register_files([path])
    style = _style_with("Psy Once CFF")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for _ in range(3):
            ApaTable(data=[["A", 1]], headers=["A", "A"], style=style).save(
                tmp_path / "t.pdf")
    assert len([w for w in caught if "CFF outlines" in str(w.message)]) == 1


# ----------------------------------------------------------------- フォントの指定
def test_japanese_font_can_be_named(tmp_path, clean_font_manager):
    path = make_font(tmp_path / "n.ttf", "Psy Named JP")
    fonts._register_files([path])
    assert _style_with("Psy Named JP").japanese_family == "Psy Named JP"


def test_unknown_japanese_font_warns():
    with pytest.warns(UserWarning, match="was not found"):
        ApaStyle(japanese=True, english_only=False,
                 japanese_font="No Such Font JP")


def test_truetype_japanese_font_is_chosen_first(tmp_path, monkeypatch,
                                                clean_font_manager):
    """明朝体が CFF 版と TrueType 版の両方あれば、TrueType 版を使う。"""
    cff = make_font(tmp_path / "c.otf", "Psy CFF Mincho", cff=True)
    tt = make_font(tmp_path / "t.ttf", "Psy TT Mincho")
    fonts._register_files([cff, tt])
    monkeypatch.setattr(fonts, "available_japanese_families",
                        lambda register=True: ["Psy CFF Mincho",
                                               "Psy TT Mincho"])
    style = ApaStyle(japanese=True, english_only=False, font_family="serif")
    assert style.japanese_family == "Psy TT Mincho"


def test_download_failure_falls_back_to_cff_font(tmp_path, monkeypatch,
                                                 clean_font_manager):
    """取得できないときは、書体の合う CFF 方式のフォントで続ける。"""
    cff = make_font(tmp_path / "c.otf", "Psy Offline Mincho", cff=True)
    fonts._register_files([cff])
    monkeypatch.setattr(fonts, "available_japanese_families",
                        lambda register=True: ["Psy Offline Mincho"])

    def offline(*args, **kwargs):
        raise OSError("no network")

    monkeypatch.setattr(fonts, "install_japanese_font", offline)
    with pytest.warns(UserWarning, match="Could not download"):
        style = ApaStyle(japanese=True, english_only=False,
                         font_family="serif", download_fonts=True)
    assert style.japanese_family == "Psy Offline Mincho"


def test_download_failure_uses_any_japanese_font(tmp_path, monkeypatch,
                                                 clean_font_manager):
    """取得できず、書体の合うフォントもないときは、ある和文フォントで続ける。"""
    tt = make_font(tmp_path / "g.ttf", "Psy Offline Gothic")
    fonts._register_files([tt])
    monkeypatch.setattr(fonts, "available_japanese_families",
                        lambda register=True: ["Psy Offline Gothic"])

    def offline(*args, **kwargs):
        raise OSError("no network")

    monkeypatch.setattr(fonts, "install_japanese_font", offline)
    with pytest.warns(UserWarning, match="Could not download"):
        style = ApaStyle(japanese=True, english_only=False,
                         font_family="serif", download_fonts=True)
    assert style.japanese_family == "Psy Offline Gothic"


# ----------------------------------------------------------------- 途中で切れたフォント
def test_truncated_font_is_fetched_again(tmp_path, monkeypatch,
                                         clean_font_manager):
    """保存が途中で終わったフォント（ドライブの同期など）は使わず、取り直す。"""
    variable = make_font(tmp_path / "var.ttf", "Psy Trunc Test", style="Thin",
                         weight=200, variable=True)
    spec = fonts.FontSource(key="psy-trunc", family="Psy Trunc Test",
                            generic="serif", url="https://example.com/v.ttf",
                            sha256="0" * 64, size=1, stem="PsyTruncTest")
    monkeypatch.setitem(fonts.SOURCES, "psy-trunc", spec)
    calls = []

    def fake_download(url, dest, sha256=None, **kwargs):
        calls.append(url)
        shutil.copy(variable, dest)
        return dest

    monkeypatch.setattr(fonts, "_download", fake_download)
    dest = tmp_path / "fonts"
    dest.mkdir()
    whole = make_font(tmp_path / "whole.ttf", "Psy Trunc Test").read_bytes()
    for weight in ("Regular", "Bold"):
        (dest / f"PsyTruncTest-{weight}.ttf").write_bytes(
            whole[:len(whole) - 40])
    assert not fonts._is_complete_truetype(dest / "PsyTruncTest-Regular.ttf")

    fonts.install_japanese_font(source="psy-trunc", dest=dest, progress=False)
    assert len(calls) == 1
    assert fonts._is_complete_truetype(dest / "PsyTruncTest-Regular.ttf")
    assert sorted(p.name for p in dest.iterdir()) == [
        "PsyTruncTest-Bold.ttf", "PsyTruncTest-Regular.ttf"]  # 書きかけを残さない


def test_other_fonts_of_the_user_are_left_alone(tmp_path, clean_font_manager):
    """和文でも psytile のものでもないフォントは、CFF 版でも一覧から外さない。"""
    cff = make_font(tmp_path / "u.otf", "Psy Users Latin", cff=True)
    tt = make_font(tmp_path / "u.ttf", "Psy Users Latin")
    for path in (cff, tt):
        font_manager.fontManager.addfont(str(path))
    fonts.available_japanese_families()
    names = [e.fname for e in font_manager.fontManager.ttflist
             if e.name == "Psy Users Latin"]
    assert sorted(names) == sorted([str(cff), str(tt)])


def test_pdf_warning_also_covers_a_users_own_axes(tmp_path, monkeypatch,
                                                  clean_font_manager):
    """自分で作った Axes（ax=）に描いて save() したときも警告する。"""
    import matplotlib.pyplot as plt

    monkeypatch.setattr(element, "_warned_fonts", set())
    path = make_font(tmp_path / "f.otf", "Psy Axes CFF", cff=True)
    fonts._register_files([path])
    _, ax = plt.subplots()
    fig = BarFigure(x=["A"], y=[1], ax=ax, style=_style_with("Psy Axes CFF"))
    with pytest.warns(UserWarning, match="CFF outlines"):
        fig.save(tmp_path / "f.pdf")
