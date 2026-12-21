"""図と表をまとめて扱うためのファサード。

書式と通し番号を1か所で決め、同じ操作感で図も表も作れるようにする::

    doc = ApaDocument(style=jpa_style(), font_size=10)
    fig1 = doc.bar(x=..., y=..., title="...")     # Figure 1
    tbl1 = doc.table(data=..., headers=...)       # Table 1
    doc.save_all("output/", fmt="pdf")
"""

from __future__ import annotations

from pathlib import Path

from .element import Numbering, coerce_style
from .figure import BarFigure, HistogramFigure, LineFigure, ScatterFigure
from .table import ApaTable

__all__ = ["ApaDocument"]


class ApaDocument:
    """共通の書式と通し番号を持つ、図表のファクトリ。

    Parameters
    ----------
    style : ApaStyle or str, optional
        書式。``apa_style()`` / ``jpa_style()`` / ``jpr_style()`` の結果か、
        プリセット名（'apa' / 'jpa' / 'jpa-en' / 'jpr'）。省略時は APA（英文）。
    auto_number : bool
        True なら number を省略した図表に自動で連番を振る
        （図と表は別々に数える）。
    start_number : int
        連番の開始番号。
    **style_kwargs
        ApaStyle のフィールドをそのまま渡して上書きできる。
    """

    def __init__(self, style=None, auto_number=True, start_number=1,
                 **style_kwargs):
        base = coerce_style(style)
        self.style = base.derive(**style_kwargs) if style_kwargs else base
        self.numbering = Numbering(auto=auto_number, start=start_number)
        self.elements = []

    # -------------------------------------------------------------- #
    def _make(self, cls, args, kwargs):
        kwargs.setdefault("style", self.style)
        kwargs.setdefault("numbering", self.numbering)
        element = cls(*args, **kwargs)
        self.elements.append(element)
        return element

    def bar(self, *args, **kwargs):
        """棒グラフ（BarFigure）を作る。"""
        return self._make(BarFigure, args, kwargs)

    def scatter(self, *args, **kwargs):
        """散布図（ScatterFigure）を作る。"""
        return self._make(ScatterFigure, args, kwargs)

    def line(self, *args, **kwargs):
        """折れ線グラフ（LineFigure）を作る。"""
        return self._make(LineFigure, args, kwargs)

    def histogram(self, *args, **kwargs):
        """ヒストグラム（HistogramFigure）を作る。"""
        return self._make(HistogramFigure, args, kwargs)

    def table(self, *args, **kwargs):
        """三線表（ApaTable）を作る。"""
        return self._make(ApaTable, args, kwargs)

    def add(self, element):
        """外部で作った要素をこのドキュメントに登録する。"""
        self.elements.append(element)
        return element

    # -------------------------------------------------------------- #
    @property
    def figures(self):
        return [e for e in self.elements if e.kind == "figure"]

    @property
    def tables(self):
        return [e for e in self.elements if e.kind == "table"]

    def save_all(self, directory, fmt="pdf", **kwargs):
        """登録済みの図表をまとめて保存する。

        ファイル名は figure1.pdf / table1.pdf のように、
        種別と番号から自動で決まる（番号がなければ通し索引を使う）。
        """
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        paths = []
        for i, element in enumerate(self.elements, start=1):
            n = element.number
            stem = f"{element.kind}{n if n not in (None, False) else i}"
            path = directory / f"{stem}.{fmt}"
            element.save(path, **kwargs)
            paths.append(path)
        return paths

    def close_all(self):
        """保持している Figure をすべて解放する。"""
        for element in self.elements:
            element.close()

    def reset_numbering(self, kind=None, start=None):
        self.numbering.reset(kind, start)

    def __repr__(self):
        return (f"<ApaDocument figures={len(self.figures)} "
                f"tables={len(self.tables)}>")
