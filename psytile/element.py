"""図・表に共通する基底クラスと、通し番号の管理。"""

from __future__ import annotations

import matplotlib as mpl
import matplotlib.pyplot as plt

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
    style : ApaStyle, optional
        書式。省略時は既定値。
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
        base = style if style is not None else ApaStyle()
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
        フォントの実体はテキストの生成時ではなく描画時に解決されるため、
        保存もこのメソッド（rcParams を適用した状態）から行う必要がある。
        `element.figure.savefig(...)` を直接呼ぶと既定フォントに戻る。
        """
        fig = self.render()
        with mpl.rc_context(self.style.rc):
            fig.savefig(path, dpi=dpi or self.style.dpi,
                        facecolor="white", **kwargs)
        return path

    def close(self):
        """pyplot が保持している Figure を解放する。"""
        if self._fig is not None:
            plt.close(self._fig)
            self._fig = None

    def __repr__(self):
        n = self._number if self._number is not None else self._requested_number
        return (f"<{type(self).__name__} {self.label} {n}: "
                f"{(self.caption.title or '')[:40]!r}>")
