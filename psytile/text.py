"""数値の整形と、文字幅の実測・折り返し。"""

from __future__ import annotations

import re

import matplotlib as mpl
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

__all__ = ["apa_num", "format_p", "sup", "Measurer"]

MINUS = "\u2212"   # APAの表記に合わせ、ハイフンではなくminus signを使う


def apa_num(value, digits=2, leading_zero=True, strip_trailing=False):
    """数値をAPA表記の文字列にする。

    相関係数・比率・p値など絶対値が1を超えない統計量は、先頭の0を落とす
    （APA 7th, 6.36）。

    >>> apa_num(0.453, 2, leading_zero=False)
    '.45'
    >>> apa_num(-0.08, 2, leading_zero=False)
    '−.08'
    """
    if value is None or value == "":
        return ""
    text = f"{float(value):.{digits}f}"
    if not leading_zero and text.startswith(("0.", "-0.")):
        text = text.replace("0.", ".", 1)
    text = text.replace("-", MINUS)
    if strip_trailing and "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def format_p(p, digits=3, with_label=True):
    """p値をAPA表記にする。'p = .023' / 'p < .001'。"""
    floor = 10 ** (-digits)
    body_floor = ("%.*f" % (digits, floor)).lstrip("0")
    if p < floor:
        return f"p < {body_floor}" if with_label else f"<{body_floor}"
    body = ("%.*f" % (digits, p)).lstrip("0")
    return f"p = {body}" if with_label else body


def sup(text):
    r"""上付き文字を作る。特定注の記号などに使う。

    文字は立体にする。APA・心理学研究・JPR のいずれも、注の記号の a, b, c は
    立体で示している。斜体では、小さい a がギリシャ文字の α と紛らわしい。
    斜体の上付き文字が必要なときは、``"$^{n}$"`` のように直接書く。

    >>> sup('a')
    '$^{\\mathrm{a}}$'
    """
    return rf"$^{{\mathrm{{{text}}}}}$"


class Measurer:
    """実際にテキストを描画して幅を測るためのスクラッチ図。

    折り返し幅の計算に使う。バックエンドに依存しないよう Agg を直接使う。
    """

    def __init__(self, style):
        self.style = style
        with mpl.rc_context(style.rc):
            self._fig = Figure(dpi=style.dpi)
            FigureCanvasAgg(self._fig)
            self._renderer = self._fig.canvas.get_renderer()
        self._rc = style.rc
        self._cache = {}

    def width(self, text, **kw):
        """文字列の幅（インチ）。"""
        if not text:
            return 0.0
        key = (text, tuple(sorted(kw.items())))
        if key in self._cache:
            return self._cache[key]
        if is_mixed(text):
            # 和文と数式が混ざる文字列は、描くときと同じく分けて測る
            w = sum(self.width(part, **kw) for part in split_math(text))
            self._cache[key] = w
            return w
        with mpl.rc_context(self._rc):
            t = self._fig.text(0, 0, text, **kw)
            w = t.get_window_extent(self._renderer).width / self._fig.dpi
            t.remove()
        self._cache[key] = w
        return w

    def draw_text(self, fig, x, y, text, ha="left", **kw):
        """fig.text と同じように文字列を置く。和文と数式が混ざっていても描ける。

        matplotlib は ``$...$`` を含む文字列を丸ごと数式用のフォントで描くため、
        和文が豆腐（□）になる。和文と数式が混ざる文字列は、数式の部分と
        それ以外に分けて、測った幅だけずらしながら横に並べて描く。

        x, y は fig.text と同じ図の座標（0〜1）。ha は left / center / right。
        """
        if not is_mixed(text):
            return [fig.text(x, y, text, ha=ha, **kw)]
        parts = split_math(text)
        widths = [self.width(part, **kw) for part in parts]
        fig_w = fig.get_size_inches()[0]
        shift = {"left": 0.0, "center": sum(widths) / 2,
                 "right": sum(widths)}[ha]
        x_in = x * fig_w - shift
        drawn = []
        for part, w in zip(parts, widths):
            drawn.append(fig.text(x_in / fig_w, y, part, ha="left", **kw))
            x_in += w
        return drawn

    def ascent(self, **kw):
        """通常の文字列で、行の上端からベースラインまでの距離（インチ）。

        上付き文字などの数式（mathtext）を含む文字列は、va="top" で置くと
        実際の字形の上端で揃うため、同じ行のほかのセルより下にずれる。
        すべての文字列をこの値を使ってベースラインで揃えると、数式の有無に
        かかわらず同じ高さに並ぶ。数式を含まない文字列の位置は変わらない。
        """
        key = ("\0ascent", tuple(sorted(kw.items())))
        if key in self._cache:
            return self._cache[key]
        with mpl.rc_context(self._rc):
            t = self._fig.text(0, 0, "lp", va="top", **kw)
            top = t.get_window_extent(self._renderer).y1
            t.set_verticalalignment("baseline")
            base = t.get_window_extent(self._renderer).y1
            t.remove()
        a = (base - top) / self._fig.dpi
        self._cache[key] = a
        return a

    def wrap(self, text, max_width, **kw):
        """指定幅（インチ）に収まるよう折り返す。

        欧文は単語単位、和文は文字単位で分割し、簡易的な禁則処理
        （行頭に句読点・閉じ括弧を置かない、行末に開き括弧を置かない）
        を適用する。
        """
        if text is None or text == "":
            return [""]
        lines = []
        for para in str(text).split("\n"):
            current = ""
            for unit, spaced in _split_units(para):
                sep = " " if (current and spaced) else ""
                trial = current + sep + unit
                if current and self.width(trial, **kw) > max_width:
                    if unit[0] in NO_LINE_START:
                        # 行頭に置けない文字は前の行に収める（追い込み）
                        current = trial
                        continue
                    while current and current[-1] in NO_LINE_END:
                        unit = current[-1] + sep + unit
                        current = current[:-1]
                    lines.append(current)
                    current = unit
                else:
                    current = trial
            lines.append(current)
        return lines or [""]


# 行頭・行末に置かない文字（簡易禁則）
NO_LINE_START = "。、，．・：；？！）］｝〕〉》」』】’”ぁぃぅぇぉっゃゅょゎ" \
                "ァィゥェォッャュョヮヵヶーゝゞヽヾ々,.!?:;%)"
NO_LINE_END = "（［｛〔〈《「『【‘“("


_SUP_TOKEN = re.compile(r"^\$\^\{[^$]*\}\$$")
# sup() の出力（立体）と、直接書かれた $^{a}$ の両方に合う
_SUP_ANY = re.compile(r"\$\^\{(?:\\mathrm\{([^${}]*)\}|([^$]*))\}\$")

# Unicode の上付き文字。matplotlib の数式（mathtext）は和文を描けないため、
# 和文を含む文字列では sup() の記号をこれに置き換える。
_SUPERSCRIPTS = dict(zip(
    "abcdefghijklmnoprstuvwxyz0123456789+-=()",
    "ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾"))
_SUPERSCRIPT_CHARS = set(_SUPERSCRIPTS.values())


_MATH_PART = re.compile(r"(\$[^$]+\$)")


def is_mixed(text):
    """和文と数式（$...$）が1つの文字列に混ざっているか。"""
    return bool(text) and "$" in text and has_cjk(text) \
        and _MATH_PART.search(text) is not None


def split_math(text):
    """文字列を、数式（$...$）の部分とそれ以外に分ける。"""
    return [part for part in _MATH_PART.split(text) if part]


def cjk_safe(text):
    """和文を含む文字列の上付きの記号を、Unicode の上付き文字に置き換える。

    matplotlib の数式（$...$）を含む文字列は全体が数式用のフォントで描かれ、
    和文が豆腐（□）になる。軸ラベルや凡例のように matplotlib に任せて描く
    文字列では、和文を含む場合だけ ``sup('a')`` の記号を ᵃ などに置き換え、
    通常の文字として描けるようにする。英文だけの文字列はそのまま。
    （表と注は Measurer.draw_text で分けて描くため、これを使わない。）
    """
    if text is None:
        return text
    text = str(text)
    if "$" not in text or not has_cjk(text):
        return text

    def repl(m):
        body = m.group(1) if m.group(1) is not None else m.group(2)
        if all(ch in _SUPERSCRIPTS for ch in body):
            return "".join(_SUPERSCRIPTS[ch] for ch in body)
        return m.group(0)

    out = _SUP_ANY.sub(repl, text)
    if "$" in out:
        import warnings
        warnings.warn(
            f"{text!r} mixes Japanese text with a math expression ($...$); "
            "matplotlib cannot draw Japanese inside math text, so some "
            "characters may appear as blank boxes.", stacklevel=3)
    return out


def _is_cjk(ch):
    code = ord(ch)
    return (0x3000 <= code <= 0x30FF        # 記号・かな
            or 0x3400 <= code <= 0x4DBF     # 漢字拡張A
            or 0x4E00 <= code <= 0x9FFF     # 漢字
            or 0xFF00 <= code <= 0xFF60     # 全角英数・記号
            or 0xFFE0 <= code <= 0xFFE6)


def _split_units(para):
    """段落を折り返しの最小単位に分割する。

    欧文は単語ごと、和文は1文字ごと。各単位について、元のテキストで
    直前に空白があったかどうかも返す（入力の空白をそのまま保つため）。

    Returns
    -------
    list of (str, bool)
    """
    units, i, n, spaced = [], 0, len(para), False
    while i < n:
        ch = para[i]
        if ch.isspace():
            spaced = True
            i += 1
        elif _is_cjk(ch):
            units.append((ch, spaced))
            spaced = False
            i += 1
        else:
            j = i
            while j < n and not para[j].isspace() and not _is_cjk(para[j]):
                if para[j] == "$":
                    # 数式（$...$）は途中で折り返さない
                    k = para.find("$", j + 1)
                    if k != -1:
                        j = k + 1
                        continue
                j += 1
            units.append((para[i:j], spaced))
            spaced = False
            i = j
    # 上付きの注の記号（sup() の出力）は、直後の文字と離さない
    merged = []
    for unit, sp in units:
        prev_unit = merged[-1][0] if merged else ""
        if (merged and not sp and (_SUP_TOKEN.match(prev_unit) or (
                prev_unit and all(c in _SUPERSCRIPT_CHARS for c in prev_unit)))):
            prev, prev_sp = merged.pop()
            merged.append((prev + unit, prev_sp))
        else:
            merged.append((unit, sp))
    return merged


# ============================================================================
# 縦書き（心理学研究 3.9.2(4)ii：縦軸は、日本語の場合は縦書き）
# ============================================================================
# 縦書きで向きの変わる記号は、Unicode の縦書き用の字形に置き換える。
_VERTICAL_FORMS = {
    "（": "︵", "）": "︶", "(": "︵", ")": "︶",
    "「": "﹁", "」": "﹂", "『": "﹃", "』": "﹄",
    "【": "︻", "】": "︼", "〔": "︹", "〕": "︺",
    "［": "﹇", "］": "﹈", "[": "﹇", "]": "﹈",
    "｛": "︷", "｝": "︸", "〈": "︿", "〉": "﹀", "《": "︽", "》": "︾",
    "、": "︑", "。": "︒", "，": "︐", "：": "︓", "；": "︔",
    "！": "︕", "？": "︖", "…": "︙", "‥": "︰",
    "ー": "︱", "—": "︱", "―": "︱", "－": "︲", "～": "︴", "〜": "︴",
}


def has_cjk(text):
    """和文（かな・漢字・全角記号）を含むか。"""
    return any(_is_cjk(ch) for ch in str(text))


def vertical_text(text, has_glyph=None):
    """文字を縦に積んだ文字列（縦書き）を返す。

    和文は1字ずつ縦に並べ、括弧・句読点・長音符などは縦書き用の字形に
    置き換える。欧文や数字のまとまり（例：ms、SD）は横向きのまま1行に
    置く（縦中横に近い扱い）。

    Parameters
    ----------
    has_glyph : callable, optional
        文字を受け取り、フォントにその字形があるかを返す関数。字形がない
        場合は縦書き用の字形に置き換えない（豆腐にならないように）。
    """
    def convert(ch):
        alt = _VERTICAL_FORMS.get(ch)
        if alt is None or (has_glyph is not None and not has_glyph(alt)):
            return ch
        return alt

    lines = []
    for match in re.finditer(r"[\u3000-\u30ff\u3400-\u4dbf\u4e00-\u9fff"
                             r"\uff00-\uff60\uffe0-\uffe6]|[^\u3000-\u30ff"
                             r"\u3400-\u4dbf\u4e00-\u9fff\uff00-\uff60"
                             r"\uffe0-\uffe6]+", str(text)):
        unit = match.group(0)
        if len(unit) == 1 and (_is_cjk(unit) or unit in _VERTICAL_FORMS):
            lines.append("\u3000" if unit == "\u3000" else convert(unit))
            continue
        unit = unit.strip()
        if not unit:
            continue
        if (len(unit) > 2 and unit[0] in "([" and unit[-1] in ")]"
                and unit[1:-1].strip()):
            # 「(ms)」は括弧だけ縦向きにして、中身は横向きのまま置く
            lines += [convert(unit[0]), unit[1:-1].strip(), convert(unit[-1])]
            continue
        lines.append(convert(unit) if len(unit) == 1 else unit)
    return "\n".join(lines)
