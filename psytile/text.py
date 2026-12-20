"""数値の整形と、文字幅の実測・折り返し。"""

from __future__ import annotations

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
    """上付き文字を作る。特定注のマーカーなどに使う。sup('a') -> '$^{a}$'"""
    return rf"$^{{{text}}}$"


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
        with mpl.rc_context(self._rc):
            t = self._fig.text(0, 0, text, **kw)
            w = t.get_window_extent(self._renderer).width / self._fig.dpi
            t.remove()
        self._cache[key] = w
        return w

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
NO_LINE_START = "。、，．・）］｝〕〉》」』】’”ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮ" \
                "ヵヶーぐ,.!?:;%）"
NO_LINE_END = "（［｛〔〈《「『【‘“（"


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
                j += 1
            units.append((para[i:j], spaced))
            spaced = False
            i = j
    return units
