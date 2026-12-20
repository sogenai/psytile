"""APAスタイルの図。

すべての図クラスは ApaElement を継承し、表（ApaTable）と同じ
number / title / note / specific_notes / probability_note を受け取る。
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import Any

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

from .element import ApaElement
from .style import split_style_kwargs
from .text import format_p

__all__ = ["ApaFigure", "BarFigure", "ScatterFigure", "LineFigure",
           "HistogramFigure", "SigBar"]


@dataclass
class SigBar:
    """有意差バー。表の Rule と同じ語彙で太さを指定する。

    Parameters
    ----------
    col_start, col_end : int
        比較する2群のインデックス（x の位置）。
    p : float
        p値。
    weight : str or float
        'hairline' / 'thin' / 'medium' / 'thick' またはpt値。
    label : str, optional
        バーの上に出す文字列。省略時は p_display の設定に従う。
    color : str
    """
    col_start: int
    col_end: int
    p: float
    weight: Any = "thin"
    label: str | None = None
    color: str = "black"

    @classmethod
    def coerce(cls, item):
        """((i, j), p) 形式のタプルも受け付ける。"""
        if isinstance(item, cls):
            return item
        (i, j), p = item
        return cls(i, j, p)


def _stars(p):
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return "ns"


class ApaFigure(ApaElement):
    """図の共通処理（軸の設定・キャプションの配置・余白の確保）。

    Parameters
    ----------
    xlabel, ylabel : str
        軸ラベル。
    figsize : (float, float), optional
        図のサイズ（インチ）。
    ax : matplotlib.axes.Axes, optional
        既存のAxesに描く場合に指定する。
    layout : dict, optional
        subplots_adjust の一部を上書きする（left / right / top / bottom）。
    **kwargs
        ApaStyle のフィールドはスタイルへ、それ以外は matplotlib の
        描画関数（bar / scatter / plot / hist）へ渡される。
    """

    kind = "figure"
    default_figsize = (5.5, 4.2)

    def __init__(self, xlabel="", ylabel="", figsize=None, ax=None, layout=None,
                 number=None, title=None, note=None, specific_notes=None,
                 probability_note=False, style=None, numbering=None, **kwargs):
        style_kw, plot_kw = split_style_kwargs(kwargs)
        super().__init__(number=number, title=title, note=note,
                         specific_notes=specific_notes,
                         probability_note=probability_note,
                         style=style, numbering=numbering, **style_kw)
        self.xlabel = xlabel
        self.ylabel = ylabel
        self.figsize = figsize
        self.layout = dict(layout or {})
        self._given_ax = ax
        self.plot_kwargs = plot_kw
        self._ax = None

    # -------------------------------------------------------------- #
    @property
    def ax(self):
        """描画済みのAxes。細部を後から調整するために公開している。"""
        self.render()
        return self._ax

    def _draw(self, ax):
        """サブクラスが実装する。検出した有意水準の集合を返してよい。"""
        raise NotImplementedError

    def _render(self):
        with mpl.rc_context(self.style.rc):
            if self._given_ax is not None:
                ax = self._given_ax
                fig = ax.get_figure()
            else:
                fig, ax = plt.subplots(
                    figsize=self.figsize or self.default_figsize)
            self._ax = ax

            levels = self._draw(ax) or set()

            ax.set_xlabel(self.xlabel)
            ax.set_ylabel(self.ylabel)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)

            self._place_caption(fig, levels)
        return fig

    def _place_caption(self, fig, levels):
        s = self.style
        fig_w, fig_h = fig.get_size_inches()
        width = fig_w - 2 * s.margin
        _ = self.number                       # 番号を確定させる

        header = self.caption.header_lines(width)
        footer = self.caption.note_lines(width, levels)

        self.caption.draw(fig, header, s.margin, s.margin, fig_w, fig_h)

        h_head = self.caption.height(header)
        h_foot = self.caption.height(footer)
        if footer:
            y0 = fig_h - s.margin - h_foot
            self.caption.draw(fig, footer, s.margin, y0, fig_w, fig_h)

        gap_top = s.line_height("title") * s.caption_gap
        gap_bottom = s.line_height("note") * s.note_gap
        axis_space = 0.55                     # 目盛り＋軸ラベルの実測相当

        params = {"left": 0.15, "right": 0.97}
        params["top"] = (1 - (s.margin + h_head + gap_top) / fig_h
                         if header else 0.95)
        params["bottom"] = ((s.margin + h_foot + gap_bottom + axis_space) / fig_h
                            if footer else (s.margin + axis_space) / fig_h)
        params.update(self.layout)

        if params["top"] > params["bottom"]:
            fig.subplots_adjust(**params)
        else:
            warnings.warn(
                "Not enough vertical space for the caption; "
                "increase figsize or shorten the title/note.")


# ============================================================================
class BarFigure(ApaFigure):
    """棒グラフ。

    Parameters
    ----------
    x : array-like
        カテゴリ名（文字列可）または数値位置。
    y : array-like
        棒の高さ。
    yerr : array-like, optional
        誤差バー。(2, N) の非対称誤差にも対応する。
        誤差バーが SD / SE / 95% CI のどれを表すかは note に必ず書くこと。
    significance_bars : list, optional
        SigBar のリスト、または ((i, j), p) のタプルのリスト。
    p_display : {'stars', 'exact', 'both'}
        有意差バーの上に何を表示するか。
    """

    default_figsize = (5.5, 4.5)

    def __init__(self, x, y, yerr=None, significance_bars=None,
                 p_display="stars", **kwargs):
        super().__init__(**kwargs)
        self.x = x
        self.y = y
        self.yerr = yerr
        self.significance_bars = [SigBar.coerce(b)
                                  for b in (significance_bars or [])]
        self.p_display = p_display

    def _draw(self, ax):
        s = self.style
        kw = dict(self.plot_kwargs)
        kw.setdefault("color", "lightgray")
        kw.setdefault("edgecolor", "black")
        kw.setdefault("linewidth", s.width("medium"))

        x_arr = np.asarray(self.x)
        if x_arr.dtype.kind in "USO":
            labels, positions = list(x_arr), np.arange(len(x_arr), dtype=float)
        else:
            labels, positions = None, x_arr.astype(float)

        y_arr = np.asarray(self.y, dtype=float)
        yerr = None if self.yerr is None else np.asarray(self.yerr, dtype=float)

        ax.bar(positions, y_arr, yerr=yerr, capsize=4, **kw)
        if labels is not None:
            ax.set_xticks(positions)
            ax.set_xticklabels(labels)

        if yerr is None:
            upper, lower = y_arr, y_arr
        elif yerr.ndim == 2:
            upper, lower = y_arr + yerr[1], y_arr - yerr[0]
        else:
            upper, lower = y_arr + yerr, y_arr - yerr

        levels = set()
        if self.significance_bars:
            span = float(np.max(upper) - min(0.0, float(np.min(y_arr))))
            step = span * 0.09 if span > 0 else 0.1
            level = float(np.max(upper)) + step * 0.8

            for bar in self.significance_bars:
                if not (0 <= bar.col_start < len(positions)
                        and 0 <= bar.col_end < len(positions)):
                    warnings.warn(
                        f"Significance bar ({bar.col_start}, {bar.col_end}) "
                        "is out of range; skipped.")
                    continue
                star = _stars(bar.p)
                if bar.label is not None:
                    text = bar.label
                elif self.p_display == "stars":
                    if star == "ns":
                        continue
                    text = star
                elif self.p_display == "exact":
                    text = format_p(bar.p)
                else:
                    text = (f"{star} ({format_p(bar.p)})" if star != "ns"
                            else format_p(bar.p))
                if star != "ns":
                    levels.add(star)

                x1, x2 = positions[bar.col_start], positions[bar.col_end]
                tick = step * 0.18
                ax.plot([x1, x1, x2, x2],
                        [level, level + tick, level + tick, level],
                        lw=s.width(bar.weight), c=bar.color, clip_on=False)
                ax.text((x1 + x2) / 2, level + tick * 1.2, text,
                        ha="center", va="bottom", fontsize=s.size("body"))
                level += step
            ax.set_ylim(top=level + step * 0.3)

        if np.min(lower) >= 0:
            ax.set_ylim(bottom=0)      # 正値データのみゼロ起点にする
        return levels


class ScatterFigure(ApaFigure):
    """散布図。

    Parameters
    ----------
    trendline : bool
        最小二乗回帰直線を破線で重ねる。相関係数などは note に書く。
    """

    default_figsize = (5.0, 4.2)

    def __init__(self, x, y, trendline=False, **kwargs):
        super().__init__(**kwargs)
        self.x = x
        self.y = y
        self.trendline = trendline

    def _draw(self, ax):
        kw = dict(self.plot_kwargs)
        if "c" not in kw and "color" not in kw:
            kw["c"] = "black"
        kw.setdefault("s", 28)
        ax.scatter(self.x, self.y, **kw)

        if self.trendline:
            xf = np.asarray(self.x, dtype=float)
            yf = np.asarray(self.y, dtype=float)
            mask = np.isfinite(xf) & np.isfinite(yf)
            if mask.sum() >= 2:
                slope, intercept = np.polyfit(xf[mask], yf[mask], 1)
                ends = np.array([xf[mask].min(), xf[mask].max()])
                ax.plot(ends, slope * ends + intercept, "k--",
                        lw=self.style.width("medium"))
            else:
                warnings.warn(
                    "Trendline skipped: fewer than two valid data points.")
        return set()


class LineFigure(ApaFigure):
    """折れ線グラフ。

    y は1系列なら1次元、複数系列ならその並び。白黒印刷を想定し、
    線種とマーカーで系列を区別する。
    """

    default_figsize = (5.5, 4.2)

    def __init__(self, x, y, legend_labels=None, legend_title=None,
                 legend_loc="best", **kwargs):
        super().__init__(**kwargs)
        self.x = x
        self.y = y
        self.legend_labels = legend_labels
        self.legend_title = legend_title
        self.legend_loc = legend_loc

    def _draw(self, ax):
        s = self.style
        series = np.asarray(self.y, dtype=float)
        if series.ndim == 1:
            series = series[np.newaxis, :]

        linestyles = ["-", "--", ":", "-."]
        markers = ["o", "s", "^", "D", "v", "P", "X"]

        for i, row in enumerate(series):
            kw = dict(self.plot_kwargs)
            kw.setdefault("color", "black")
            kw.setdefault("linestyle", linestyles[i % len(linestyles)])
            kw.setdefault("marker", markers[i % len(markers)])
            kw.setdefault("markerfacecolor", "white" if i % 2 else "black")
            kw.setdefault("markersize", 5)
            kw.setdefault("linewidth", s.width("medium") * 1.2)
            label = (self.legend_labels[i]
                     if self.legend_labels and i < len(self.legend_labels)
                     else None)
            ax.plot(self.x, row, label=label, **kw)

        if self.legend_labels and any(self.legend_labels):
            ax.legend(frameon=False, loc=self.legend_loc, title=self.legend_title)
        return set()


class HistogramFigure(ApaFigure):
    """ヒストグラム。"""

    default_figsize = (5.5, 4.2)

    def __init__(self, data, bins=10, **kwargs):
        super().__init__(**kwargs)
        self.data = data
        self.bins = bins

    def _draw(self, ax):
        kw = dict(self.plot_kwargs)
        kw.setdefault("color", "lightgray")
        kw.setdefault("edgecolor", "black")
        kw.setdefault("linewidth", self.style.width("medium"))
        ax.hist(self.data, bins=self.bins, **kw)
        ax.set_ylim(bottom=0)
        return set()
