"""共通の書式設定。図と表はこの ApaStyle を共有する。"""

from __future__ import annotations

import difflib
import warnings
from dataclasses import dataclass, field, fields, replace
from typing import Any

__all__ = ["ApaStyle", "text_kwargs", "merge_styles", "split_style_kwargs",
           "SANS_FONTS", "SERIF_FONTS", "JP_FONTS"]


# APA 7th 7.7: 図中の文字はサンセリフ体・8〜14ポイント。
SANS_FONTS = ["Arial", "Helvetica", "Calibri", "Lucida Sans Unicode", "DejaVu Sans"]
SERIF_FONTS = ["Times New Roman", "Times", "DejaVu Serif"]
JP_FONTS = ["Noto Sans JP", "Noto Sans CJK JP", "IPAexGothic",
            "Hiragino Sans", "Yu Gothic", "Meiryo", "MS Gothic",
            "Noto Serif JP", "Noto Serif CJK JP", "IPAexMincho"]

# 線の太さの共通語彙。表の罫線、図の軸・有意差バーのすべてで使う。
WEIGHT_NAMES = ("hairline", "thin", "medium", "thick")


@dataclass
class ApaStyle:
    """図と表に共通する書式。

    どの要素クラス（BarFigure, ApaTable など）のコンストラクタにも、
    ここのフィールド名をそのままキーワード引数として渡せる。

        ApaTable(..., font_size=9, japanese=True)
        BarFigure(..., font_size=9, japanese=True)

    Notes
    -----
    サイズ系のフィールドは None のとき font_size から導出される。
    """

    # --- フォント ---
    font_family: str = "sans-serif"          # 'sans-serif' | 'serif'
    font_list: list | None = None
    japanese: bool = False
    font_size: float = 10.0                  # 基準サイズ（本体・データラベル）
    title_size: float | None = None          # 表番号・図番号・タイトル
    note_size: float | None = None           # 注
    header_size: float | None = None         # 表の列見出し
    label_size: float | None = None          # 図の軸ラベル
    tick_size: float | None = None           # 図の目盛りラベル
    legend_size: float | None = None         # 図の凡例
    line_spacing: float = 1.35

    # --- 線の太さ（pt）---
    hairline_width: float = 0.4
    thin_width: float = 0.6
    medium_width: float = 1.0
    thick_width: float = 1.4
    axis_width: Any = "medium"               # 図の軸・目盛りの太さ
    rule_color: str = "black"                # 表の罫線の色

    # --- 見出し語（和文化用）---
    figure_label: str = "Figure"
    table_label: str = "Table"
    note_label: str = "Note."

    # --- キャプションの文字装飾 ---
    number_style: dict = field(default_factory=lambda: {"weight": "bold"})
    title_style: dict = field(default_factory=lambda: {"style": "italic"})
    note_style: dict = field(default_factory=dict)

    # --- 確率注の文言 ---
    p_levels: dict = field(default_factory=lambda: {"*": ".05", "**": ".01",
                                                    "***": ".001"})

    # --- レイアウト ---
    margin: float = 0.12                     # 外周の余白（インチ）
    caption_gap: float = 0.5                 # キャプションと本体の間隔（行数）
    note_gap: float = 0.6                    # 本体と注の間隔（行数）
    dpi: int = 300

    # --- 出力 ---
    embed_fonttype: int = 42
    """PDF/EPS に埋め込むフォントの形式。

    42 は TrueType / OpenType としての埋め込みで、文字の検索とコピーが
    でき、多くの学術誌が拒否する Type 3 を避けられる。matplotlib の既定は
    3 なので、ここで明示的に上書きしている。
    """

    download_fonts: bool = False
    """japanese=True で和文フォントが見つからないとき、自動で取得するか。

    既定は False（勝手に通信しない）。True にすると
    ``install_japanese_font()`` を呼ぶのと同じ動作になる。
    """

    def __post_init__(self):
        self._jp_family = None
        if self.font_family not in ("sans-serif", "serif"):
            raise ValueError("font_family must be 'sans-serif' or 'serif'")
        if not 8 <= self.font_size <= 14:
            warnings.warn(
                "APA 7th requires figure and table text between 8 and 14 points "
                f"(got font_size={self.font_size})."
            )
        if self.japanese:
            self._resolve_japanese_font()

    def _resolve_japanese_font(self):
        """和文フォントを探し、必要なら取得する。"""
        from . import fonts as _fonts

        available = _fonts.available_japanese_families()
        if available:
            # 本文の書体（sans-serif / serif）に合うものを優先する
            want = "Serif" if self.font_family == "serif" else "Sans"
            preferred = [n for n in available if want in n] or available
            self._jp_family = preferred[0]
            return

        if self.download_fonts:
            source = ("noto-serif-jp" if self.font_family == "serif"
                      else "noto-sans-jp")
            self._jp_family = _fonts.install_japanese_font(source=source)
            return

        warnings.warn(
            "japanese=True but no Japanese font was found, so Japanese "
            "characters will render as blank boxes. Fix it with one of:\n"
            "  1. psytile.install_japanese_font()   # download once (~9 MB)\n"
            "  2. ApaStyle(japanese=True, download_fonts=True)\n"
            "  3. set PSYTILE_FONT_DIR to a directory holding a .otf/.ttf\n"
            "  4. pass font_list=[...] naming a font installed on this system\n"
            "Run psytile.font_status() to see what is currently visible."
        )

    # -------------------------------------------------------------- #
    def derive(self, **overrides):
        """一部のフィールドだけを差し替えた複製を返す。"""
        known = {f.name for f in fields(self)}
        unknown = set(overrides) - known
        if unknown:
            raise TypeError(
                f"unknown style option(s): {', '.join(sorted(unknown))}. "
                f"Valid options are: {', '.join(sorted(known))}")
        return replace(self, **{k: v for k, v in overrides.items()})

    def split_kwargs(self, kwargs):
        """キーワード引数をスタイル用とそれ以外に分ける。"""
        known = {f.name for f in fields(self)}
        style_kw = {k: kwargs.pop(k) for k in list(kwargs) if k in known}
        return style_kw, kwargs

    # -------------------------------------------------------------- #
    def size(self, role="body"):
        """役割ごとのフォントサイズを解決する。"""
        table = {
            "body": self.font_size,
            "title": self.title_size,
            "note": self.note_size,
            "header": self.header_size,
            "label": self.label_size,
            "tick": self.tick_size,
            "legend": self.legend_size,
        }
        if role not in table:
            raise ValueError(f"unknown size role {role!r}")
        value = table[role]
        if value is not None:
            return value
        # 既定の導出規則
        return {"tick": self.font_size - 1,
                "legend": self.font_size - 1}.get(role, self.font_size)

    def width(self, weight):
        """線の太さ指定（名前 / 数値 / None）を pt に解決する。"""
        if weight is None or weight is False:
            return 0.0
        if isinstance(weight, str):
            key = f"{weight}_width"
            if not hasattr(self, key):
                raise ValueError(
                    f"unknown line weight {weight!r}; "
                    f"use one of {WEIGHT_NAMES} or a number in points")
            return float(getattr(self, key))
        return float(weight)

    def line_height(self, role="body"):
        """1行分の高さ（インチ）。"""
        return self.size(role) * self.line_spacing / 72.0

    # -------------------------------------------------------------- #
    @property
    def fonts(self):
        fonts = list(self.font_list) if self.font_list else (
            SANS_FONTS if self.font_family == "sans-serif" else SERIF_FONTS)
        if not self.japanese:
            return fonts
        # 実際に見つかった和文フォントを先頭に置く
        found = getattr(self, "_jp_family", None)
        head = ([found] if found else []) + [f for f in JP_FONTS if f != found]
        return head + [f for f in fonts if f not in head]

    @property
    def rc(self):
        """matplotlib の rcParams として渡す辞書。"""
        return {
            "font.family": self.font_family,
            f"font.{self.font_family}": self.fonts,
            "font.size": self.font_size,
            "axes.labelsize": self.size("label"),
            "axes.titlesize": self.size("title"),
            "xtick.labelsize": self.size("tick"),
            "ytick.labelsize": self.size("tick"),
            "legend.fontsize": self.size("legend"),
            "axes.linewidth": self.width(self.axis_width),
            "axes.edgecolor": "black",
            "axes.facecolor": "white",
            "axes.grid": False,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.direction": "out",
            "ytick.direction": "out",
            "xtick.major.size": 4,
            "ytick.major.size": 4,
            "xtick.major.width": self.width(self.axis_width),
            "ytick.major.width": self.width(self.axis_width),
            "figure.facecolor": "white",
            "savefig.facecolor": "white",
            "savefig.dpi": self.dpi,
            # 既定の Type 3 は多くの学術誌が受け付けないため 42 にする
            "pdf.fonttype": self.embed_fonttype,
            "ps.fonttype": self.embed_fonttype,
            "mathtext.fontset": ("dejavusans" if self.font_family == "sans-serif"
                                 else "dejavuserif"),
            "axes.unicode_minus": not self.japanese,
        }


def split_style_kwargs(kwargs):
    """キーワード引数を「ApaStyle のもの」と「それ以外」に振り分ける。

    これにより、どの要素にも書式オプションと matplotlib のオプションを
    混ぜて渡せる::

        BarFigure(x, y, font_size=9, color="steelblue")
        #            ^ style        ^ ax.bar() へ
    """
    names = {f.name for f in fields(ApaStyle)}
    style_kw = {k: kwargs[k] for k in list(kwargs) if k in names}
    rest = {k: v for k, v in kwargs.items() if k not in names}

    # 書式オプションの綴り間違いは、matplotlib 側で分かりにくいエラーになる
    # ため、ここで気づけるようにする（例: fontsize -> font_size）。
    for key in rest:
        close = difflib.get_close_matches(key, names, n=1, cutoff=0.8)
        if close:
            raise TypeError(
                f"unknown keyword {key!r}; did you mean {close[0]!r}? "
                "(style options use snake_case, e.g. font_size, note_size)")
    return style_kw, rest


def merge_styles(*dicts):
    """文字装飾の辞書を順に上書きしてまとめる。"""
    out = {}
    for d in dicts:
        if d:
            out.update(d)
    return out


def text_kwargs(style, default_size):
    """装飾辞書を matplotlib の Text キーワードに変換する。

    装飾辞書のキー: size, weight, style, color, family
    （align, indent はレイアウト側で解釈するのでここでは無視する）
    """
    style = style or {}
    kw = dict(
        fontsize=style.get("size", default_size),
        fontweight=style.get("weight", "normal"),
        style=style.get("style", "normal"),
        color=style.get("color", "black"),
    )
    if style.get("family"):
        kw["family"] = style["family"]
    return kw
