"""図・表に共通する基底クラスと、通し番号の管理。"""

from __future__ import annotations

import io
import os
import warnings

import matplotlib as mpl
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from .caption import Caption
from .style import ApaStyle
from .text import Measurer

__all__ = ["ApaElement", "Numbering"]


class Numbering:
    """図と表の通し番号。APAでは図と表を別々に数える。

    Parameters
    ----------
    auto : bool
        True の場合、number を省略した要素に自動で番号を振る。
    start : int
        開始番号。
    """

    def __init__(self, auto=False, start=1):
        self.auto = auto
        self._counters = {"figure": start, "table": start}
        self._start = start

    def next(self, kind):
        if not self.auto:
            return None
        n = self._counters[kind]
        self._counters[kind] = n + 1
        return n

    def reset(self, kind=None, start=None):
        start = self._start if start is None else start
        for k in ([kind] if kind else list(self._counters)):
            self._counters[k] = start


class StyledFigure(Figure):
    """psytile の書式（rcParams）を、描画のたびに必ず適用する Figure。

    matplotlib はフォントなどを「描画する時点」の rcParams で決めるため、
    psytile の外（ノートブックの自動表示や ``figure.savefig()`` の直接呼び出し）で
    描かれると既定のフォントに戻り、和文が豆腐になる。書式を Figure 自身に
    持たせ、描画・保存・範囲計算のたびに適用することで、誰がいつ描いても
    同じ結果になるようにする。
    """

    def __init__(self, *args, psytile_rc=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._psytile_rc = dict(psytile_rc or {})

    def draw(self, renderer):
        with mpl.rc_context(self._psytile_rc):
            return super().draw(renderer)

    def get_tightbbox(self, *args, **kwargs):
        with mpl.rc_context(self._psytile_rc):
            return super().get_tightbbox(*args, **kwargs)


class StyledCanvas(FigureCanvasAgg):
    """保存処理の全体（PDF のフォント埋め込みを含む）に書式を適用するキャンバス。"""

    def print_figure(self, *args, **kwargs):
        _check_embedded_font(
            getattr(self.figure, "_psytile_japanese_font", None),
            args[0] if args else None, kwargs.get("format"))
        with mpl.rc_context(getattr(self.figure, "_psytile_rc", {})):
            return super().print_figure(*args, **kwargs)


# フォントを埋め込む形式。CFF 方式の和文フォントは、これらで正しく表示
# されないことがある（https://github.com/sogenai/psytile/issues/1）。
_EMBEDDING_FORMATS = {"pdf", "ps", "eps"}
_warned_fonts = set()


def _check_embedded_font(family, target, fmt):
    """CFF 方式の和文フォントを PDF などに埋め込むときに警告する（1回だけ）。"""
    if not family or family in _warned_fonts:
        return
    if fmt is None:
        try:
            fmt = os.path.splitext(os.fspath(target))[1].lstrip(".") or None
        except TypeError:                     # BytesIO など
            fmt = None
    fmt = (fmt or mpl.rcParams["savefig.format"]).lower()
    if fmt not in _EMBEDDING_FORMATS:
        return
    from . import fonts
    if fonts.font_format(family) != "cff":
        return
    _warned_fonts.add(family)
    warnings.warn(
        f"The Japanese font {family!r} stores its glyphs as CFF outlines. "
        f"matplotlib embeds such fonts in {fmt.upper()} files in a way that "
        "some viewers (e.g. MuPDF-based ones) cannot display, so Japanese "
        "text may disappear there. PNG output is not affected. Use a "
        "TrueType Japanese font instead: run "
        "psytile.install_japanese_font(source='noto-serif-jp') "
        "(or 'noto-sans-jp'), or pass japanese_font='...'. "
        "See https://github.com/sogenai/psytile/issues/1", stacklevel=4)


def coerce_style(style):
    """style 引数（None / プリセット名 / ApaStyle）を ApaStyle にそろえる。"""
    if style is None:
        return ApaStyle()
    if isinstance(style, str):
        from .presets import get_style
        return get_style(style)
    return style


def new_figure(rc, figsize, japanese_font=None):
    """pyplot に登録しない Figure を作る。

    pyplot に登録しないので、ノートブックがセルの最後に勝手に表示したり、
    図を大量に作ったときに開きっぱなしになったりしない。
    ``japanese_font`` は、PDF に保存するときのフォント形式の確認に使う。
    """
    fig = StyledFigure(figsize=figsize, psytile_rc=rc)
    fig._psytile_japanese_font = japanese_font
    StyledCanvas(fig)
    return fig


class ApaElement:
    """図と表の共通の親クラス。

    どの要素も同じキャプション引数を取り、同じ `render()` / `save()` /
    `figure` インターフェースを持つ。

    Parameters
    ----------
    number : int, str, None, or False
        番号。None は未指定（Numbering の設定に従う）、False は明示的に省略。
    title : str, optional
        イタリック体のタイトル。
    note : str, optional
        一般注。誤差バーの意味や N など、読者が図表だけで理解するのに
        必要な情報はここに書く。
    specific_notes : dict or list, optional
        特定注。dict なら {'a': '...'}、list なら順に a, b, c…。
    probability_note : bool, str, or iterable
        確率注。False で非表示、True なら本体から検出した水準のみ表示、
        文字列ならそのまま使用、{'*', '**'} なら該当水準のみ。
    style : ApaStyle or str, optional
        書式。プリセット名（'apa' / 'jpa' / 'jpa-en' / 'jpr' など）も使える。
        省略時は APA（英文）。
    numbering : Numbering, optional
        通し番号の管理オブジェクト。ApaDocument から渡される。
    **style_kwargs
        ApaStyle のフィールド名（font_size, japanese, note_label など）を
        直接渡して上書きできる。
    """

    kind = "element"          # 'figure' | 'table'

    def __init__(self, number=None, title=None, note=None, specific_notes=None,
                 probability_note=False, style=None, numbering=None,
                 **style_kwargs):
        base = coerce_style(style)
        self.style = base.derive(**style_kwargs) if style_kwargs else base
        self.numbering = numbering if numbering is not None else Numbering()
        self.measurer = Measurer(self.style)

        self._requested_number = number
        self._number = None
        self.caption = Caption(
            self.style, self.measurer, self.label,
            number=None, title=title, note=note,
            specific_notes=specific_notes, probability_note=probability_note)
        self._fig = None

    # -------------------------------------------------------------- #
    @property
    def label(self):
        return (self.style.figure_label if self.kind == "figure"
                else self.style.table_label)

    @property
    def number(self):
        """確定した番号（未確定なら解決してから返す）。"""
        if self._number is None:
            n = self._requested_number
            if n is None:
                n = self.numbering.next(self.kind)
            elif n is False or n == "":
                n = False
            self._number = n
            self.caption.number = None if n is False else n
        return self._number

    @property
    def title(self):
        return self.caption.title

    @property
    def note(self):
        return self.caption.note

    def caption_text(self):
        """本文中で参照するための「Figure 1」等の文字列。"""
        n = self.number
        return f"{self.label} {n}" if n not in (None, False) else self.label

    # -------------------------------------------------------------- #
    def render(self, force=False):
        """図を組み立てて matplotlib の Figure を返す。"""
        if self._fig is None or force:
            self._fig = self._render()
        return self._fig

    def _render(self):
        raise NotImplementedError

    @property
    def figure(self):
        return self.render()

    def save(self, path, dpi=None, **kwargs):
        """PNG / PDF / SVG などとして保存する。

        投稿用にはベクター形式（.pdf / .eps / .svg）を推奨。

        Notes
        -----
        ``element.figure.savefig(...)`` で直接保存しても書式は保たれる
        （図そのものが書式を持っているため）。
        """
        fig = self.render()
        if not isinstance(fig, StyledFigure):
            # 利用者が作った図（ax=）。psytile の図は StyledCanvas が確かめる
            _check_embedded_font(self.style.japanese_family, path,
                                 kwargs.get("format"))
        with mpl.rc_context(self.style.rc):
            fig.savefig(path, dpi=dpi or self.style.dpi,
                        facecolor="white", **kwargs)
        return path

    def close(self):
        """描画済みの Figure を手放す（次に使うときに作り直す）。"""
        self._fig = None

    # -------------------------------------------------------------- #
    # 表示
    # -------------------------------------------------------------- #
    _DISPLAY_DPI = 100          # 画面上の大きさの基準（1インチ = 100px）

    def to_png(self, dpi=None):
        """保存するときと同じ書式で描いた PNG のバイト列を返す。"""
        buf = io.BytesIO()
        self.save(buf, dpi=dpi, format="png")
        return buf.getvalue()

    def _repr_png_(self):
        """Jupyter / Colab で、セルの最後に置いたときの表示。

        保存結果と同じものを高解像度で描き、画面上は実寸で表示する。
        """
        w, h = self.render().get_size_inches()
        data = self.to_png(dpi=2 * self._DISPLAY_DPI)
        return data, {"width": round(w * self._DISPLAY_DPI),
                      "height": round(h * self._DISPLAY_DPI)}

    def show(self):
        """画面に表示する。

        ノートブックではセルの出力に、スクリプトでは matplotlib のウィンドウに表示する。
        """
        try:
            from IPython import get_ipython
            if get_ipython() is not None and \
                    "IPKernelApp" in get_ipython().config:
                from IPython.display import display
                display(self)
                return
        except ImportError:
            pass
        import matplotlib.image as mpimg
        import matplotlib.pyplot as plt
        img = mpimg.imread(io.BytesIO(self.to_png(dpi=self._DISPLAY_DPI)),
                           format="png")
        h, w = img.shape[:2]
        viewer = plt.figure(figsize=(w / self._DISPLAY_DPI,
                                     h / self._DISPLAY_DPI),
                            dpi=self._DISPLAY_DPI)
        viewer.figimage(img)
        plt.show()

    def __repr__(self):
        n = self._number if self._number is not None else self._requested_number
        return (f"<{type(self).__name__} {self.label} {n}: "
                f"{(self.caption.title or '')[:40]!r}>")
