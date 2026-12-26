"""APAスタイルの図。

すべての図クラスは ApaElement を継承し、表（ApaTable）と同じ
number / title / note / specific_notes / probability_note を受け取る。
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import Any

import matplotlib as mpl
import numpy as np
from matplotlib.path import Path

from .element import ApaElement, new_figure
from .style import split_style_kwargs
from .text import cjk_safe, format_p, has_cjk, vertical_text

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
        # サブクラスの _draw が設定する：カテゴリーの軸、値の範囲、
        # 0 を基準にする軸（棒・ヒストグラムの縦軸）
        self._cat_axes = set()
        self._value_range = {}
        self._baseline_axes = set()
        self._size_warned = False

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
                fig = new_figure(self.style.rc,
                                 self.figsize or self.default_figsize,
                                 japanese_font=self.style.japanese_family)
                ax = fig.add_subplot()
            self._ax = ax

            levels = self._draw(ax) or set()

            ax.set_xlabel(cjk_safe(self.xlabel))
            self._set_ylabel(ax)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            self._apply_origin(ax)
            self._draw_axis_break(ax)

            self._place_caption(fig, levels)
        return fig

    # -------------------------------------------------------------- #
    # 縦軸ラベル
    # -------------------------------------------------------------- #
    def _set_ylabel(self, ax):
        """縦軸ラベルを付ける。和文は縦書きにできる（心理学研究 3.9.2(4)ii）。"""
        label = cjk_safe(self.ylabel)
        mode = self.style.ylabel_vertical
        vertical = (mode is True) or (mode == "auto" and has_cjk(label))
        if not (label and vertical):
            ax.set_ylabel(label)
            return
        text = vertical_text(label, has_glyph=self._glyph_checker())
        # 縦書きの文字は目盛りの数字に近づきやすいので、少し離す
        ax.set_ylabel(text, rotation=0, ha="right", va="center",
                      multialignment="center", linespacing=1.0,
                      labelpad=mpl.rcParams["axes.labelpad"] + 3)

    def _glyph_checker(self):
        """和文フォントに字形があるかを調べる関数を返す（なければ None）。"""
        family = getattr(self.style, "_jp_family", None)
        if not family:
            return None
        try:
            from matplotlib import font_manager
            from matplotlib.ft2font import FT2Font
            path = font_manager.findfont(
                font_manager.FontProperties(family=family),
                fallback_to_default=False)
            font = FT2Font(path)
        except Exception:
            return None
        return lambda ch: font.get_char_index(ord(ch)) != 0

    # -------------------------------------------------------------- #
    # 原点（0）の扱い
    # -------------------------------------------------------------- #
    _ORIGIN_PLAN = {"auto": ("auto", "auto"), "both": ("zero", "zero"),
                    "x": ("zero", "auto"), "y": ("auto", "zero"),
                    "none": ("none", "none")}

    def _apply_origin(self, ax):
        """style.origin にしたがって、軸の範囲に 0 を含めるかを決める。

        'auto' はサブクラスの既定の動き（棒・ヒストグラムは0から）のまま。
        """
        plan = self._ORIGIN_PLAN[self.style.origin]
        for axis, how in zip("xy", plan):
            if how == "auto" or axis in self._cat_axes:
                continue
            scale = ax.get_xscale() if axis == "x" else ax.get_yscale()
            if scale != "linear":
                continue                      # 対数軸などには 0 がない
            get_lim = ax.get_xlim if axis == "x" else ax.get_ylim
            set_lim = ax.set_xlim if axis == "x" else ax.set_ylim
            lo, hi = get_lim()
            vlo, vhi = self._value_range.get(axis) or (
                (ax.dataLim.x0, ax.dataLim.x1) if axis == "x"
                else (ax.dataLim.y0, ax.dataLim.y1))
            if how == "zero":
                if vlo >= 0:
                    set_lim(0, max(hi, 0))     # 軸を 0 から始める
                elif vhi <= 0:
                    set_lim(min(lo, 0), 0)
                else:
                    set_lim(min(lo, 0), max(hi, 0))
            elif how == "none" and axis in self._baseline_axes:
                # 棒・ヒストグラムも、値の範囲に合わせて切り詰める
                span = (vhi - vlo) or abs(vhi) or 1.0
                set_lim(vlo - 0.05 * span, hi)

    # -------------------------------------------------------------- #
    # 縦軸の省略の印（心理学研究 3.9.2(3)i）
    # -------------------------------------------------------------- #
    _BREAK_MARK = Path([(-1.0, -1.1), (1.0, -0.1), (-1.0, 0.1), (1.0, 1.1)],
                       [Path.MOVETO, Path.LINETO, Path.MOVETO, Path.LINETO])
    _BREAK_GAP = Path([(-1.0, -0.55), (1.0, -0.55), (1.0, 0.55), (-1.0, 0.55),
                       (-1.0, -0.55)],
                      [Path.MOVETO, Path.LINETO, Path.LINETO, Path.LINETO,
                       Path.CLOSEPOLY])

    _BREAK_ROOM = 0.08  # 省略の印のために軸の下端に空ける幅（軸の高さ比）

    def _draw_axis_break(self, ax):
        """縦軸が 0 から始まらないとき、軸の下端近くに省略の印を描く。

        印は、軸の下端と「いちばん下の目盛り・データ」の間に置く。
        間が狭いときは、目盛りを固定したうえで縦軸の下限を少し下げて
        場所をつくる（印が目盛りやデータに重ならないように）。
        """
        if not self.style.axis_break or ax.get_yscale() != "linear":
            return
        lo, hi = ax.get_ylim()
        vlo = (self._value_range.get("y") or (ax.dataLim.y0, None))[0]
        if not (lo > 0 and vlo >= 0) or hi <= lo:
            return
        ticks = [t for t in ax.get_yticks() if lo <= t <= hi]
        ref = min([vlo] + ticks[:1])
        room = self._BREAK_ROOM
        if (ref - lo) / (hi - lo) < room:
            new_lo = (ref - room * hi) / (1.0 - room)
            if new_lo > 0:
                if ticks:
                    ax.set_yticks(ticks)
                ax.set_ylim(new_lo, hi)
                lo = new_lo
        pos = max(0.02, min(0.04, (ref - lo) / (hi - lo) / 2.0))
        lw = self.style.width(self.style.axis_width)
        common = dict(transform=ax.transAxes, clip_on=False, linestyle="none")
        # 軸の線を少しだけ白で切り、その上に2本の斜線を描く
        ax.plot([0], [pos], marker=self._BREAK_GAP, markersize=9,
                markerfacecolor="white", markeredgewidth=0, zorder=5, **common)
        ax.plot([0], [pos], marker=self._BREAK_MARK, markersize=9,
                markerfacecolor="none", markeredgecolor="black",
                markeredgewidth=lw, zorder=6, **common)

    # -------------------------------------------------------------- #
    # 図の大きさの確認（心理学研究 3.9.1(3)）
    # -------------------------------------------------------------- #
    def size_check(self):
        """最小の文字を 7 pt にしたときの横幅を計算する。

        心理学研究では、図の中の一番小さな文字が 7 pt になるよう縮小／拡大
        したときの横幅が 7 cm 以内なら半ページ幅、14 cm 以内なら全幅になる。

        Returns
        -------
        dict
            smallest_pt（図中の最小の文字の大きさ）、width_cm_at_7pt
            （7 pt にしたときの横幅）、column（'half' / 'full' / 'too wide'）。
            番号・題・注の大きさは含めない（本文側で組まれることが多いため）。
        """
        s = self.style
        smallest = min(s.size(r) for r in ("label", "tick", "legend", "body"))
        width_in = self.render().get_size_inches()[0]
        width_cm = width_in * 2.54 * 7.0 / smallest
        column = ("half" if width_cm <= 7.0 else
                  "full" if width_cm <= 14.0 else "too wide")
        return {"smallest_pt": float(smallest),
                "width_cm_at_7pt": round(float(width_cm), 1),
                "column": column}

    def save(self, path, dpi=None, **kwargs):
        result = super().save(path, dpi=dpi, **kwargs)
        if self.style.size_check and not self._size_warned:
            info = self.size_check()
            if info["column"] == "too wide":
                self._size_warned = True
                warnings.warn(
                    f"{self.caption_text()} is {info['width_cm_at_7pt']} cm wide "
                    f"when its smallest text ({info['smallest_pt']:g} pt) is "
                    "scaled to 7 pt; 心理学研究 allows up to 14 cm "
                    "(執筆・投稿の手びき 3.9.1(3)). Make the figure narrower "
                    "or the text larger.", stacklevel=2)
        return result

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
        kw.setdefault("linewidth", s.width("medium") if s.plot_line_width is None
                      else s.plot_width())

        x_arr = np.asarray(self.x)
        if x_arr.dtype.kind in "USO":
            labels, positions = list(x_arr), np.arange(len(x_arr), dtype=float)
        else:
            labels, positions = None, x_arr.astype(float)

        y_arr = np.asarray(self.y, dtype=float)
        yerr = None if self.yerr is None else np.asarray(self.yerr, dtype=float)

        error_kw = dict(kw.pop("error_kw", None) or {})
        if s.plot_line_width is not None:
            # データの線の太さを決めている書式（心理学研究 3.9.2(3)ii）では、
            # エラーバーもその太さにそろえる
            error_kw.setdefault("elinewidth", s.plot_width())
            error_kw.setdefault("capthick", s.plot_width())
        kw.setdefault("capsize", 4)
        ax.bar(positions, y_arr, yerr=yerr, error_kw=error_kw, **kw)
        if labels is not None:
            ax.set_xticks(positions)
            ax.set_xticklabels([cjk_safe(v) for v in labels])
            self._cat_axes.add("x")
        self._baseline_axes.add("y")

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
                star = s.p_mark(bar.p)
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

        self._value_range["y"] = (float(np.min(lower)), float(np.max(upper)))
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
                s = self.style
                ax.plot(ends, slope * ends + intercept, "k--",
                        lw=(s.width("medium") if s.plot_line_width is None
                            else s.plot_width()))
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
            kw.setdefault("linewidth", s.plot_width())
            label = (cjk_safe(self.legend_labels[i])
                     if self.legend_labels and i < len(self.legend_labels)
                     else None)
            ax.plot(self.x, row, label=label, **kw)
        x_arr = np.asarray(self.x)
        if x_arr.dtype.kind in "USO":
            self._cat_axes.add("x")
        elif x_arr.dtype.kind in "iuf" and x_arr.size:
            # 回・セッションなど整数の横軸は、目盛りをデータの位置だけにする
            # （1.5 回のような目盛りを出さない）。
            values = np.unique(x_arr[np.isfinite(x_arr)])
            if (values.size <= 12
                    and np.allclose(values, np.round(values))):
                ax.set_xticks(values)
                ax.set_xticklabels([str(int(round(v))) for v in values])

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
        s = self.style
        kw.setdefault("linewidth", s.width("medium") if s.plot_line_width is None
                      else s.plot_width())
        counts, _, _ = ax.hist(self.data, bins=self.bins, **kw)
        counts = np.asarray(counts, dtype=float)
        self._value_range["y"] = (float(counts.min()), float(counts.max()))
        self._baseline_axes.add("y")
        ax.set_ylim(bottom=0)
        return set()
