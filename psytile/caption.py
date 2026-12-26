"""図番号・表番号、タイトル、注のレイアウト。図と表で完全に共通。

APAでは図も表も同じ構造を持つ（APA 7th, 7.5節/7.8節）::

    Table 1 / Figure 1          <- 番号: 太字・左揃え
    Title                       <- タイトル: イタリック・左揃え
    [ 本 体 ]
    Note. General note.         <- 一般注
    ^a Specific note.           <- 特定注
    *p < .05.                   <- 確率注
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field

from .style import merge_styles, text_kwargs
from .text import sup

__all__ = ["Caption", "CaptionLine"]

_LETTERS = "abcdefghijklmnopqrstuvwxyz"


def _note_marker(index):
    """特定注の記号：a, b, …, z, aa, ab, …"""
    index = int(index)
    if index < len(_LETTERS):
        return _LETTERS[index]
    return (_LETTERS[index // len(_LETTERS) - 1]
            + _LETTERS[index % len(_LETTERS)])


@dataclass
class CaptionLine:
    text: str
    style: dict
    size: float
    # 行頭の語だけ書体を変える場合（「Note.」を斜体にするなど）
    lead: str = ""
    lead_style: dict = field(default_factory=dict)


class Caption:
    """番号・タイトル・注のレイアウトを担当する。

    Parameters
    ----------
    style : ApaStyle
    measurer : Measurer
    label : str
        'Figure' / 'Table' など。style から渡される。
    number : int, str, None, or False
        番号。None は「未指定」、False は「明示的に省略」。
    title : str, optional
    note : str, optional
        一般注。
    specific_notes : dict or list, optional
        特定注。dict なら {'a': '...'}、list なら順に a, b, c…。
    probability_note : bool, str, or iterable
        False で非表示。True なら本体から検出した水準のみ表示。
        文字列ならそのまま使用。{'*', '**'} なら該当水準のみ。
    """

    def __init__(self, style, measurer, label, number=None, title=None,
                 note=None, specific_notes=None, probability_note=False):
        self.style = style
        self.m = measurer
        self.label = label
        self.number = number
        self.title = title
        self.note = note
        self.specific_notes = specific_notes
        self.probability_note = probability_note

    # -------------------------------------------------------------- #
    def header_lines(self, width):
        """番号とタイトルの行を返す。"""
        s = self.style
        size = s.size("title")
        lines = []
        if self.number is not None and self.number is not False and self.number != "":
            lines.append(CaptionLine(f"{self.label} {self.number}",
                                     s.number_style, size))
        if self.title:
            if str(self.title).rstrip().endswith((".", "。", "．")):
                warnings.warn(
                    "Table and figure titles should not end with a period "
                    "(APA 7th; 執筆・投稿の手びき 3.8.3(1)).", stacklevel=4)
            kw = text_kwargs(s.title_style, size)
            for line in self.m.wrap(self.title, width, **kw):
                lines.append(CaptionLine(line, s.title_style, size))
        return lines

    def note_lines(self, width, detected_levels=None):
        """一般注・特定注・確率注の行を返す。"""
        s = self.style
        size = s.size("note")
        base = s.note_style
        kw = text_kwargs(base, size)
        lines = []

        if self.note:
            # 見出し語を含めた状態で折り返し、描くときに1行目の見出し語だけ
            # 斜体にする（欧文の「Note.」。和文の「注）」は立体のまま）。
            # 欧文の「Note.」のあとは空白を入れ、和文の「注）」のあとは詰める。
            sep = " " if s.note_label.isascii() else ""
            plain = f"{s.note_label}{sep}{self.note}"
            wrapped = self.m.wrap(plain, width, **kw)
            lines += [CaptionLine(t, base, size) for t in wrapped]
            if s.note_label.isascii() and wrapped[0].startswith(s.note_label):
                lines[-len(wrapped)].lead = s.note_label
                lines[-len(wrapped)].lead_style = {"style": "italic"}

        if self.specific_notes:
            items = (self.specific_notes.items()
                     if isinstance(self.specific_notes, dict)
                     else enumerate(self.specific_notes))
            items = [(key if isinstance(key, str) else _note_marker(key),
                      str(body).strip()) for key, body in items]
            if s.specific_notes_inline:
                # 全体の注の次の段落から始め、2つ目以降は改行せずに続ける
                # （APA 7th 7.14、執筆・投稿の手びき 3.8.4(2), 3.9.4(2)）。
                text = ""
                for marker, body in items:
                    if text:
                        text += " " if text[-1].isascii() else ""
                    text += sup(marker) + body
                lines += [CaptionLine(t, base, size)
                          for t in self.m.wrap(text, width, **kw)]
            else:
                for marker, body in items:
                    marker_w = self.m.width(sup(marker), **kw)
                    wrapped = self.m.wrap(body, width - marker_w, **kw)
                    wrapped[0] = sup(marker) + wrapped[0]
                    lines += [CaptionLine(t, base, size) for t in wrapped]

        text = self.probability_text(detected_levels)
        if text:
            lines += [CaptionLine(t, base, size)
                      for t in self.m.wrap(text, width, **kw)]
        return lines

    def probability_text(self, detected_levels=None):
        """確率注の文字列を組み立てる。表示しない場合は空文字。"""
        pn = self.probability_note
        if pn is False or pn is None:
            return ""
        if isinstance(pn, str):
            return pn
        s = self.style
        levels = set(detected_levels or ()) if pn is True else set(pn)
        items = [f"{m}$p$ < {s.p_levels[m]}" for m in s.p_marks() if m in levels]
        if not items:
            return ""
        # APA：「*p < .05. **p < .01.」／心理学研究：「*p < .05, **p < .01.」
        return s.p_note_separator.join(items) + s.p_note_terminator

    # -------------------------------------------------------------- #
    @staticmethod
    def block_height(lines):
        """行のリストの合計高さ（インチ）。"""
        return sum(line.size * 1.35 / 72.0 for line in lines) if lines else 0.0

    def height(self, lines):
        """style の line_spacing を使った合計高さ（インチ）。"""
        return sum(line.size * self.style.line_spacing / 72.0 for line in lines)

    def draw(self, fig, lines, x_in, y_in, fig_w, fig_h, extra_style=None):
        """行を左揃えで上から順に描画し、次の y 位置（インチ）を返す。"""
        y = y_in
        for line in lines:
            kw = text_kwargs(merge_styles(line.style, extra_style), line.size)
            # ベースラインで揃える（上付き文字を含む行が下にずれないように）
            baseline = y + self.m.ascent(**kw)
            x, text = x_in, line.text
            if line.lead and text.startswith(line.lead):
                lead_kw = text_kwargs(merge_styles(line.style, extra_style,
                                                   line.lead_style), line.size)
                fig.text(x / fig_w, 1.0 - baseline / fig_h, line.lead,
                         ha="left", va="baseline", **lead_kw)
                x += self.m.width(line.lead, **lead_kw)
                text = text[len(line.lead):]
            if text:
                self.m.draw_text(fig, x / fig_w, 1.0 - baseline / fig_h,
                                 text, ha="left", va="baseline", **kw)
            y += line.size * self.style.line_spacing / 72.0
        return y
