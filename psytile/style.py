"""共通の書式設定。図と表はこの ApaStyle を共有する。"""

from __future__ import annotations

import difflib
import warnings
from dataclasses import dataclass, field, fields, replace
from typing import Any

__all__ = ["ApaStyle", "text_kwargs", "merge_styles", "split_style_kwargs",
           "SANS_FONTS", "SERIF_FONTS", "JP_FONTS", "ORIGIN_MODES"]


# APA 7th 7.7: 図中の文字はサンセリフ体・8〜14ポイント。
SANS_FONTS = ["Arial", "Helvetica", "Calibri", "Lucida Sans Unicode", "DejaVu Sans"]
# STIXGeneral は matplotlib に同梱されている Times 系の書体なので、
# Times New Roman が入っていない環境でも Times に近い字形になる。
SERIF_FONTS = ["Times New Roman", "Times", "Liberation Serif", "Nimbus Roman",
               "STIXGeneral", "DejaVu Serif"]
JP_FONTS = ["Noto Sans JP", "Noto Sans CJK JP", "IPAexGothic",
            "Hiragino Sans", "Yu Gothic", "Meiryo", "MS Gothic",
            "Noto Serif JP", "Noto Serif CJK JP", "IPAexMincho"]

# 線の太さの共通語彙。表の罫線、図の軸・有意差バーのすべてで使う。
WEIGHT_NAMES = ("hairline", "thin", "medium", "thick")

# 図の原点（0）の扱い
ORIGIN_MODES = ("auto", "both", "x", "y", "none")

# 和文フォント名から書体の種類を判定するための語
_JP_SERIF_WORDS = ("Serif", "Mincho", "明朝")
_JP_SANS_WORDS = ("Sans", "Gothic", "Meiryo", "ゴシック")


@dataclass
class ApaStyle:
    """図と表に共通する書式。

    どの要素クラス（BarFigure, ApaTable など）のコンストラクタにも、
    ここのフィールド名をそのままキーワード引数として渡せる。

        ApaTable(..., font_size=9, note_size=8)
        BarFigure(..., font_size=9, origin="both")

    Notes
    -----
    サイズ系のフィールドは None のとき font_size から導出される。
    学会ごとの既定値の組み合わせは ``psytile.presets`` にまとめてあり、
    ``apa_style()`` / ``jpa_style()`` / ``jpr_style()`` で作れる。
    何も指定しない ``ApaStyle()`` は APA（英文）の書式になる。
    """

    # --- どの規定の書式か ---
    preset: str = "apa"                      # プリセット名（表示・警告用）
    english_only: bool = True                # 英文用の規定か（和文指定時に警告）

    # --- フォント ---
    font_family: str = "sans-serif"          # 'sans-serif' | 'serif'
    font_list: list | None = None
    japanese: bool = False
    japanese_font: str | None = None         # 和文フォントを名前で指定する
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

    # --- 注 ---
    specific_notes_inline: bool = True
    """特定注を1つの段落に続けて書くか。

    APA 第7版・心理学研究・JPR のいずれも、特定注は全体の注の次の段落から
    始め、2つ目以降は改行せずに続ける。False にすると1つずつ改行する。
    """

    # --- 確率注の文言 ---
    p_levels: dict = field(default_factory=lambda: {"*": ".05", "**": ".01",
                                                    "***": ".001"})
    """有意水準の記号と水準。図の有意差バーの記号の判定にも使う。"""
    p_note_separator: str = ". "             # 確率注の項目の区切り
    p_note_terminator: str = "."             # 確率注の末尾

    # --- 表 ---
    table_col_align: str = "center"
    """表の数値列の既定の揃え（'center' / 'decimal' / 'left' / 'right'）。

    'decimal' は列の中央に置いたうえで小数点の位置を揃える。
    """

    # --- 図 ---
    origin: Any = "auto"
    """軸の範囲に 0 を含めるか。

    'auto'  : 棒グラフ・ヒストグラムはデータが0以上なら縦軸を0から始め、
              散布図・折れ線は matplotlib の自動の範囲にする（既定）
    'both'  : 横軸・縦軸とも 0 を含める。データが0以上なら軸が (0, 0) で交わる
    'x'/'y' : 指定した軸だけ 'both' と同じ扱いにする
    'none'  : 0 を強制しない（棒グラフ・ヒストグラムも値の範囲に合わせる）
    True は 'both'、False は 'none' と同じ。
    """
    axis_break: bool = False
    """縦軸が0から始まらないとき、軸の下端に省略の印（斜線）を描くか。"""
    ylabel_vertical: Any = False
    """縦軸ラベルを縦書きにするか。'auto' なら和文を含むときだけ縦書きにする。"""
    plot_line_width: Any = None
    """折れ線などデータの線の太さ。None は従来どおり（軸の1.2倍）、
    'axis' は軸と同じ太さ、名前や数値はその太さ。"""
    size_check: bool = False
    """保存時に、心理学研究の図の大きさの規定（最小の文字を7ptにしたときの
    横幅が14cm以内）に収まるかを確かめ、超えていれば警告する。"""

    # --- 文字の大きさの許容範囲（範囲外なら警告。None は確認しない）---
    font_size_min: float | None = 8.0
    font_size_max: float | None = 14.0

    # --- レイアウト ---
    margin: float = 0.12                     # 外周の余白（インチ）
    caption_gap: float = 0.5                 # キャプションと本体の間隔（行数）
    note_gap: float = 0.6                    # 本体と注の間隔（行数）
    dpi: int = 300

    # --- 出力 ---
    embed_fonttype: int = 42
    """PDF/EPS に埋め込むフォントの形式。

    42 は TrueType としての埋め込みで、文字の検索とコピーができ、多くの
    学術誌が拒否する Type 3 を避けられる。CFF 方式の OpenType フォントは
    正しく埋め込めないため、和文は TrueType 方式のフォントを使う。matplotlib の既定は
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
        self.origin = _normalize_origin(self.origin)
        self._check_font_sizes()
        if self.japanese and self.english_only:
            warnings.warn(
                f"The {self.preset!r} style is meant for English manuscripts. "
                "For Japanese figures and tables use psytile.jpa_style() "
                "(日本心理学会『執筆・投稿の手びき』準拠).", stacklevel=3)
        if self.japanese:
            self._resolve_japanese_font()

    def _check_font_sizes(self):
        """各役割の文字の大きさが、規定の範囲に収まるかを確かめる。"""
        lo, hi = self.font_size_min, self.font_size_max
        if lo is None and hi is None:
            return
        roles = ("body", "title", "note", "header", "label", "tick", "legend")
        sizes = {r: self.size(r) for r in roles}
        bad = {r: v for r, v in sizes.items()
               if (lo is not None and v < lo) or (hi is not None and v > hi)}
        if bad:
            rng = (f"{lo:g}–{hi:g} pt" if lo is not None and hi is not None
                   else f"at least {lo:g} pt" if lo is not None
                   else f"at most {hi:g} pt")
            detail = ", ".join(f"{r}={v:g}" for r, v in bad.items())
            warnings.warn(f"The {self.preset!r} style expects text sizes of "
                          f"{rng} (got {detail}).", stacklevel=3)

    def _resolve_japanese_font(self):
        """和文フォントを探し、必要なら取得する。

        優先順:
        1. ``japanese_font`` で名前を指定したフォント
        2. 本文の書体（明朝／ゴシック）に合い、TrueType 方式のもの
        3. ``download_fonts=True`` なら、TrueType 方式のフォントを取得
           （取得できなければ、警告を出して 4 か 5 で続ける）
        4. 本文の書体に合う CFF 方式のもの（PDF に保存すると警告が出る）
        5. 書体の合わないもの（警告つき）
        """
        from . import fonts as _fonts

        available = _fonts.available_japanese_families()
        if self.japanese_font:
            if self.japanese_font in _fonts.installed_families():
                self._jp_family = self.japanese_font
                return
            warnings.warn(
                f"The Japanese font {self.japanese_font!r} was not found, so "
                "another one is used. Check the name with "
                "psytile.font_status() or matplotlib's font list.",
                stacklevel=3)

        serif = self.font_family == "serif"
        words = _JP_SERIF_WORDS if serif else _JP_SANS_WORDS
        source = "noto-serif-jp" if serif else "noto-sans-jp"

        def truetype_first(names):
            # PDF に埋め込んで正しく表示される TrueType 方式のものを先に
            return sorted(names,
                          key=lambda n: _fonts.font_format(n) != "truetype")

        preferred = truetype_first(
            [n for n in available if any(w in n for w in words)])
        if preferred and _fonts.font_format(preferred[0]) == "truetype":
            self._jp_family = preferred[0]
            return

        if self.download_fonts:
            try:
                self._jp_family = _fonts.install_japanese_font(source=source)
                return
            except OSError as exc:
                if not available:
                    raise
                # 取得できなくても、手元にある和文フォントで続ける
                warnings.warn(
                    f"Could not download a Japanese font ({exc}). "
                    "A Japanese font already on this system is used instead.",
                    stacklevel=3)

        if preferred:
            # CFF 方式しかない。PNG では問題ないので、PDF の保存時に警告する
            self._jp_family = preferred[0]
            return

        if available:
            kind = "明朝体（serif）" if serif else "ゴシック体（sans-serif）"
            other = truetype_first(available)[0]
            warnings.warn(
                f"No Japanese {kind} font was found, so {other!r} is "
                f"used instead. To get a matching font, run "
                f"psytile.install_japanese_font(source={source!r}).",
                stacklevel=3)
            self._jp_family = other
            return

        size = "14" if serif else "10"
        warnings.warn(
            "japanese=True but no Japanese font was found, so Japanese "
            "characters will render as blank boxes. Fix it with one of:\n"
            f"  1. psytile.install_japanese_font(source={source!r})"
            f"   # download once (~{size} MB)\n"
            f"  2. psytile.get_style({self.preset!r}, download_fonts=True)\n"
            "  3. set PSYTILE_FONT_DIR to a directory holding a .ttf\n"
            "  4. pass japanese_font='...' naming a font installed on this "
            "system\n"
            "Run psytile.font_status() to see what is currently visible.",
            stacklevel=3)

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

    def plot_width(self):
        """折れ線などデータの線の太さ（pt）。"""
        value = self.plot_line_width
        if value is None:
            return self.width("medium") * 1.2
        if value == "axis":
            return self.width(self.axis_width)
        return self.width(value)

    # -------------------------------------------------------------- #
    def p_marks(self):
        """有意水準の記号を、水準の大きい順（†、*、**、***）に返す。"""
        return sorted(self.p_levels, key=lambda m: -float(self.p_levels[m]))

    def p_mark(self, p):
        """p値に対応する記号を返す。どの水準にも届かなければ 'ns'。"""
        for mark in reversed(self.p_marks()):       # 厳しい水準から順に
            if p < float(self.p_levels[mark]):
                return mark
        return "ns"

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
        # 欧文フォントを先に、和文フォントを後に並べる。matplotlib は
        # 文字ごとに、その字形を持つ最初のフォントを使うので、欧文は欧文書体、
        # 和文は和文書体で描かれる（和欧混植）。和文フォントの中では、
        # 実際に見つかったものを先頭に置く。
        found = getattr(self, "_jp_family", None)
        jp = ([found] if found else []) + [f for f in JP_FONTS if f != found]
        return [f for f in fonts if f not in jp] + jp

    @property
    def japanese_family(self):
        """和文に使うフォントの名前（和文を使わないとき・見つからないときは None）。"""
        return getattr(self, "_jp_family", None) if self.japanese else None

    def font_stack(self):
        """実際に入っているフォントだけを、優先順に並べたリスト。

        入っていない名前を含めると matplotlib が警告を大量に出すため除く。
        最後に matplotlib 同梱の DejaVu を置き、どの環境でも字形の不足を補う。
        """
        from matplotlib import font_manager
        installed = {f.name for f in font_manager.fontManager.ttflist}
        stack = [f for f in self.fonts if f in installed]
        last = "DejaVu Serif" if self.font_family == "serif" else "DejaVu Sans"
        if last not in stack:
            stack.append(last)
        return stack

    def context(self):
        """この書式を一時的に matplotlib 全体に当てる ``with`` 文用の入れ物。

        自分で作った Axes（``ax=``）に描くときは、図を作ってから保存・表示
        するまでをこの中で行うと、目盛りの数字などの書式もそろう::

            style = psytile.jpa_style()
            with style.context():
                fig, axes = plt.subplots(1, 2)
                psytile.BarFigure(x=..., y=..., ax=axes[0], style=style)
                fig.savefig("fig.pdf")
        """
        import matplotlib as mpl
        return mpl.rc_context(self.rc)

    @property
    def rc(self):
        """matplotlib の rcParams として渡す辞書。"""
        return {
            # 総称（serif など）ではなく、入っているフォントの名前を並べて
            # 指定する。こうすると matplotlib が文字ごとに字形のあるフォントへ
            # 切り替える（欧文は欧文書体、和文は和文書体）。
            "font.family": self.font_stack(),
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
                                 else "stix"),
            "axes.unicode_minus": not self.japanese,
            # 利用者が LaTeX での描画を有効にしていても使わない。表の文字列が
            # LaTeX の命令として実行されるのを防ぎ、和文も描けるようにする
            "text.usetex": False,
        }


def _normalize_origin(value):
    """origin の指定を 'auto' / 'both' / 'x' / 'y' / 'none' にそろえる。"""
    if value is True:
        return "both"
    if value is False or value is None:
        return "none" if value is False else "auto"
    value = str(value).lower()
    if value == "xy":
        value = "both"
    if value not in ORIGIN_MODES:
        raise ValueError(f"origin must be one of {ORIGIN_MODES} "
                         f"(or True / False), got {value!r}")
    return value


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
