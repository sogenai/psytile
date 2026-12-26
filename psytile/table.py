"""APAスタイルの三線表。

図（ApaFigure 系）と同じ ApaElement を継承しており、
number / title / note / specific_notes / probability_note の扱いは共通。
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from typing import Any

import matplotlib as mpl
from matplotlib.lines import Line2D

from .element import ApaElement, new_figure
from .style import merge_styles, text_kwargs

__all__ = ["ApaTable", "Rule", "Spanner", "SectionRow"]


@dataclass
class Spanner:
    """複数列にまたがる見出し（スパナ見出し）。

    Parameters
    ----------
    text : str
    col_start, col_end : int
        またがる列の範囲（両端を含む、0始まり）。
    rule : bool
        直下にスパナルールを引くか。
    weight : str, float, or None
        線の太さ。'hairline' / 'thin' / 'medium' / 'thick' またはpt値。
        None なら表の spanner_rule 設定に従う。
    style : dict, optional
        この見出しだけの文字装飾（size / weight / style / color / family）。
    align : {'center', 'left', 'right'}
    """
    text: str
    col_start: int
    col_end: int
    rule: bool = True
    weight: Any = None
    style: dict | None = None
    align: str = "center"


@dataclass
class Rule:
    """任意の位置に引く罫線。

    Parameters
    ----------
    row : int or str
        基準行。本体行なら0始まりのインデックス。
        'top' / 'spanner' / 'header' / 'bottom' も指定できる。
    where : {'above', 'below'}
    cols : None, int, or (int, int)
        None なら表全幅、int なら単一列、(i, j) なら i〜j 列。
    weight : str or float
        'hairline' / 'thin' / 'medium' / 'thick' またはpt値。
    linestyle : str
    color : str, optional
        省略時は style.rule_color。
    pad : float
        基準位置からの上下オフセット（インチ）。
    """
    row: Any = 0
    where: str = "above"
    cols: Any = None
    weight: Any = "thin"
    linestyle: str = "-"
    color: str | None = None
    pad: float = 0.0


@dataclass
class SectionRow:
    """本体中に置く、全幅の見出し行。data に文字列を渡した場合と同じ。"""
    text: str
    style: dict = field(default_factory=dict)
    indent: int = 0


class ApaTable(ApaElement):
    """三線表。

    Parameters
    ----------
    data : sequence of sequence
        表本体。要素に文字列（または SectionRow）を渡すと全幅の見出し行になる。
    headers : sequence
        列見出し。
    spanners : list of Spanner, or list of list of Spanner, optional
        スパナ見出し。入れ子にする場合は上の階層から順にリストで渡す。

    罫線
    ----
    top_rule, header_rule, bottom_rule : str, float, or None
        全幅の罫線の太さ。None で非表示。
    spanner_rule : str or float
        スパナルールの既定の太さ。
    rules : list of Rule, optional
        追加の罫線。

    体裁
    ----
    col_align : str or list, optional
        'left' / 'center' / 'right' / 'decimal'。文字列1つなら第1列以降に適用。
        省略時は書式の table_col_align（APA は 'center'、心理学研究と JPR は
        小数点を揃える 'decimal'）。
    col_widths : dict or list, optional
        列幅（インチ）。指定した列は自動で折り返す。
    max_col_width : float
        自動決定時の列幅の上限（インチ）。
    column_styles, row_styles, cell_styles : dict, optional
        {col: style} / {row: style} / {(row, col): style} の文字装飾。
        見出し行は row=-1 で参照する。
    header_style, body_style : dict, optional
        見出し行・本体行の既定の文字装飾。
    indent : dict, optional
        {行番号: インデント段数}。第0列（stub）に適用。
    formatters : dict, optional
        {列番号: 書式文字列 or 関数}。

    その他は ApaElement（number / title / note / specific_notes /
    probability_note / style / **style_kwargs）と共通。
    """

    kind = "table"

    def __init__(self, data, headers, spanners=None,
                 top_rule="thick", header_rule="thin", bottom_rule="thick",
                 spanner_rule="thin", rules=None,
                 col_align=None, col_widths=None, max_col_width=2.6,
                 column_styles=None, row_styles=None, cell_styles=None,
                 header_style=None, body_style=None, indent=None,
                 formatters=None, cell_pad=0.09, row_pad=0.05,
                 indent_width=0.16, **kwargs):
        super().__init__(**kwargs)

        self.data = list(data)
        self.headers = list(headers)
        self.ncols = len(self.headers)
        self.spanner_levels = self._normalize_spanners(spanners)

        self.top_rule = top_rule
        self.header_rule = header_rule
        self.bottom_rule = bottom_rule
        self.spanner_rule = spanner_rule
        self.rules = list(rules or [])

        if col_align is None:
            col_align = self.style.table_col_align   # 書式の既定（jpa は decimal）
        if isinstance(col_align, str):
            self.col_align = ["left"] + [col_align] * (self.ncols - 1)
        else:
            self.col_align = list(col_align)
            self.col_align += ["center"] * (self.ncols - len(self.col_align))

        if isinstance(col_widths, dict) or col_widths is None:
            self.col_widths = dict(col_widths or {})
        else:
            self.col_widths = {i: w for i, w in enumerate(col_widths) if w}
        self.max_col_width = max_col_width

        self.column_styles = dict(column_styles or {})
        self.row_styles = dict(row_styles or {})
        self.cell_styles = dict(cell_styles or {})
        self.header_style = dict(header_style or {})
        self.body_style = dict(body_style or {})
        self.indent = dict(indent or {})
        self.formatters = dict(formatters or {})

        self.cell_pad = cell_pad
        self.row_pad = row_pad
        self.indent_width = indent_width

    # ------------------------------------------------------------------ #
    # 前処理
    # ------------------------------------------------------------------ #
    @staticmethod
    def _normalize_spanners(spanners):
        if not spanners:
            return []
        if isinstance(spanners[0], Spanner):
            return [list(spanners)]
        return [list(level) for level in spanners]

    def _cell_text(self, value, col):
        if value is None:
            return ""
        fmt = self.formatters.get(col)
        if fmt is None:
            return str(value)
        if callable(fmt):
            return str(fmt(value))
        try:
            return format(value, fmt)
        except (TypeError, ValueError):
            return str(value)

    def _style_for(self, row, col, base):
        return merge_styles(base,
                            self.column_styles.get(col),
                            self.row_styles.get(row),
                            self.cell_styles.get((row, col)))

    def _tk(self, style, role):
        return text_kwargs(style, self.style.size(role))

    def _build_rows(self):
        rows = []
        for i, raw in enumerate(self.data):
            if isinstance(raw, SectionRow):
                rows.append(("section", raw.text, raw.style, raw.indent))
            elif isinstance(raw, str):
                rows.append(("section", raw, {}, self.indent.get(i, 0)))
            else:
                cells = list(raw)
                if len(cells) < self.ncols:
                    cells += [""] * (self.ncols - len(cells))
                rows.append(("data", cells, {}, self.indent.get(i, 0)))
        return rows

    def _detect_p_levels(self, body_cells):
        found = set()
        texts = [str(h) for h in self.headers]
        for cells in body_cells:
            if cells:
                texts.extend(cells)
        # 長い記号から順に探して取り除く（*** の中の * を数えないように）
        marks = sorted(self.style.p_levels, key=len, reverse=True)
        for text in texts:
            s = str(text)
            for mark in marks:
                if mark in s:
                    found.add(mark)
                    s = s.replace(mark, "")
        return found

    # ------------------------------------------------------------------ #
    # レイアウト
    # ------------------------------------------------------------------ #
    def _layout(self):
        m = self.measurer
        pad = self.cell_pad
        rows = self._build_rows()

        header_cells = [str(h) for h in self.headers]
        body_cells = []
        for kind, payload, _, _ in rows:
            body_cells.append(None if kind == "section"
                              else [self._cell_text(v, j)
                                    for j, v in enumerate(payload)])

        # --- 列幅 ---
        widths = [0.0] * self.ncols
        for j in range(self.ncols):
            if j in self.col_widths:
                widths[j] = self.col_widths[j]
                continue
            w = m.width(header_cells[j],
                        **self._tk(self._style_for(-1, j, self.header_style),
                                   "header"))
            for i, cells in enumerate(body_cells):
                if cells is None:
                    continue
                extra = rows[i][3] * self.indent_width if j == 0 else 0.0
                w = max(w, m.width(cells[j],
                                   **self._tk(self._style_for(i, j, self.body_style),
                                              "body")) + extra)
            widths[j] = min(w, self.max_col_width)

        # スパナ見出しが収まらない場合は該当列を広げる
        for level in self.spanner_levels:
            for sp in level:
                st = merge_styles(self.header_style, sp.style)
                need = m.width(sp.text, **self._tk(st, "header")) + 2 * pad
                ncols = sp.col_end - sp.col_start + 1
                span = sum(widths[sp.col_start:sp.col_end + 1]) + 2 * pad * ncols
                if need > span:
                    for j in range(sp.col_start, sp.col_end + 1):
                        widths[j] += (need - span) / ncols

        col_w = [w + 2 * pad for w in widths]
        table_w = sum(col_w)
        col_x = [0.0]
        for w in col_w:
            col_x.append(col_x[-1] + w)

        # --- 折り返し ---
        header_lines = [
            m.wrap(header_cells[j], widths[j],
                   **self._tk(self._style_for(-1, j, self.header_style), "header"))
            for j in range(self.ncols)]

        body_lines = []
        for i, cells in enumerate(body_cells):
            if cells is None:
                st = merge_styles(self.body_style, rows[i][2])
                body_lines.append(m.wrap(rows[i][1], table_w - 2 * pad,
                                         **self._tk(st, "body")))
                continue
            row_lines = []
            for j in range(self.ncols):
                avail = widths[j] - (rows[i][3] * self.indent_width if j == 0 else 0)
                row_lines.append(
                    m.wrap(cells[j], max(avail, 0.3),
                           **self._tk(self._style_for(i, j, self.body_style),
                                      "body")))
            body_lines.append(row_lines)

        # --- 小数点揃えの基準 ---
        decimals = {}
        for j, align in enumerate(self.col_align):
            if align != "decimal":
                continue
            heads, tails = [0.0], [0.0]
            for i, cells in enumerate(body_cells):
                if cells is None:
                    continue
                tk = self._tk(self._style_for(i, j, self.body_style), "body")
                head, sep, tail = cells[j].partition(".")
                heads.append(m.width(head, **tk))
                tails.append(m.width(sep + tail, **tk))
            decimals[j] = (max(heads), max(tails))

        return dict(rows=rows, header_cells=header_cells,
                    header_lines=header_lines, body_cells=body_cells,
                    body_lines=body_lines, widths=widths, col_w=col_w,
                    col_x=col_x, table_w=table_w, decimals=decimals)

    # ------------------------------------------------------------------ #
    # 描画
    # ------------------------------------------------------------------ #
    def _render(self):
        s = self.style
        with mpl.rc_context(s.rc):
            L = self._layout()
            lh_body = s.line_height("body")
            lh_head = s.line_height("header")
            lh_note = s.line_height("note")
            lh_title = s.line_height("title")

            table_w = L["table_w"]
            total_w = table_w + 2 * s.margin

            _ = self.number
            header_caption = self.caption.header_lines(table_w)
            note_caption = self.caption.note_lines(
                table_w, self._detect_p_levels(L["body_cells"]))

            # --- 高さの積算 ---
            head_block = [("spanner", level, lh_head + 2 * self.row_pad)
                          for level in self.spanner_levels]
            n_head_lines = max(len(x) for x in L["header_lines"])
            head_block.append(("header", None,
                               n_head_lines * lh_head + 2 * self.row_pad))

            body_heights = []
            for i, lines in enumerate(L["body_lines"]):
                n = (len(lines) if L["body_cells"][i] is None
                     else max(len(c) for c in lines))
                body_heights.append(n * lh_body + 2 * self.row_pad)

            caption_h = self.caption.height(header_caption)
            gap_caption = lh_title * s.caption_gap if header_caption else 0.0
            table_h = sum(h for _, _, h in head_block) + sum(body_heights)
            gap_note = lh_note * s.note_gap if note_caption else 0.0
            notes_h = self.caption.height(note_caption)

            total_h = (2 * s.margin + caption_h + gap_caption + table_h
                       + gap_note + notes_h)

            fig = new_figure(self.style.rc, (total_w, total_h),
                             japanese_font=self.style.japanese_family)
            fig.patch.set_facecolor("white")

            x0 = s.margin
            y = self.caption.draw(fig, header_caption, x0, s.margin,
                                  total_w, total_h)
            y += gap_caption

            positions = {"top": y}
            for kind, payload, height in head_block:
                if kind == "spanner":
                    positions.setdefault("spanner", y)
                    for sp in payload:
                        left = x0 + L["col_x"][sp.col_start]
                        right = x0 + L["col_x"][sp.col_end + 1]
                        cx = {"center": (left + right) / 2,
                              "left": left + self.cell_pad,
                              "right": right - self.cell_pad}[sp.align]
                        tk = self._tk(merge_styles(self.header_style,
                                                   sp.style), "header")
                        base = y + self.row_pad + self.measurer.ascent(**tk)
                        self.measurer.draw_text(
                            fig, cx / total_w, 1 - base / total_h, sp.text,
                            ha=sp.align, va="baseline", **tk)
                    y += height
                    for sp in payload:
                        if sp.rule:
                            weight = sp.weight if sp.weight is not None \
                                else self.spanner_rule
                            self._hline(
                                fig, total_w, total_h,
                                x0 + L["col_x"][sp.col_start] + self.cell_pad * 0.5,
                                x0 + L["col_x"][sp.col_end + 1] - self.cell_pad * 0.5,
                                y - self.row_pad * 0.4, s.width(weight))
                else:
                    positions["header"] = y
                    self._draw_row(fig, total_w, total_h, L, y, -1,
                                   L["header_lines"], lh_head, "header",
                                   self.header_style, x0)
                    y += height
            positions["header_bottom"] = y

            self._row_bounds = []
            for i, height in enumerate(body_heights):
                self._row_bounds.append((y, y + height))
                if L["body_cells"][i] is None:
                    st = merge_styles(self.body_style, L["rows"][i][2])
                    indent = L["rows"][i][3] * self.indent_width
                    tk = self._tk(st, "body")
                    asc = self.measurer.ascent(**tk)
                    yy = y + self.row_pad
                    for line in L["body_lines"][i]:
                        self.measurer.draw_text(
                            fig, (x0 + self.cell_pad + indent) / total_w,
                            1 - (yy + asc) / total_h, line, ha="left",
                            va="baseline", **tk)
                        yy += lh_body
                else:
                    self._draw_row(fig, total_w, total_h, L, y, i,
                                   L["body_lines"][i], lh_body, "body",
                                   self.body_style, x0,
                                   indent=L["rows"][i][3] * self.indent_width)
                y += height
            positions["bottom"] = y

            # --- 定型の罫線 ---
            full = (x0, x0 + table_w)
            for key, weight in (("top", self.top_rule),
                                ("header_bottom", self.header_rule),
                                ("bottom", self.bottom_rule)):
                self._hline(fig, total_w, total_h, *full, positions[key],
                            s.width(weight))

            # --- 追加の罫線 ---
            for rule in self.rules:
                self._draw_custom_rule(fig, total_w, total_h, L, rule,
                                       positions, x0, table_w)

            # --- 注 ---
            y += gap_note
            self.caption.draw(fig, note_caption, x0, y, total_w, total_h)

        return fig

    def _draw_row(self, fig, total_w, total_h, L, y, row_index, lines_per_col,
                  line_h, role, base_style, x0, indent=0.0):
        decimals = L["decimals"]
        for j in range(self.ncols):
            style = self._style_for(row_index, j, base_style)
            align = style.get("align", self.col_align[j])
            left = x0 + L["col_x"][j] + self.cell_pad + (indent if j == 0 else 0)
            right = x0 + L["col_x"][j + 1] - self.cell_pad
            tk = self._tk(style, role)
            asc = self.measurer.ascent(**tk)      # ベースラインで揃える

            yy = y + self.row_pad
            for line in lines_per_col[j]:
                if align == "decimal" and row_index >= 0:
                    max_head, max_tail = decimals.get(j, (0.0, 0.0))
                    origin = (left + right) / 2 - (max_head + max_tail) / 2
                    w_head = self.measurer.width(line.partition(".")[0], **tk)
                    cx, ha = origin + max_head - w_head, "left"
                elif align == "left":
                    cx, ha = left, "left"
                elif align == "right":
                    cx, ha = right, "right"
                else:
                    cx, ha = (left + right) / 2, "center"
                self.measurer.draw_text(fig, cx / total_w,
                                        1 - (yy + asc) / total_h, line,
                                        ha=ha, va="baseline", **tk)
                yy += line_h

    def _hline(self, fig, total_w, total_h, x_start, x_end, y_inch, lw,
               linestyle="-", color=None):
        if lw <= 0:
            return
        yy = 1 - y_inch / total_h
        fig.add_artist(Line2D(
            [x_start / total_w, x_end / total_w], [yy, yy],
            transform=fig.transFigure, linewidth=lw, linestyle=linestyle,
            color=color or self.style.rule_color, solid_capstyle="butt"))

    def _draw_custom_rule(self, fig, total_w, total_h, L, rule, positions,
                          x0, table_w):
        if isinstance(rule.row, str):
            if rule.row not in positions:
                warnings.warn(f"Rule row {rule.row!r} could not be resolved; "
                              "skipped.")
                return
            y = positions[rule.row]
            if rule.where == "below" and rule.row == "header":
                y = positions["header_bottom"]
        else:
            if not 0 <= rule.row < len(self._row_bounds):
                warnings.warn(f"Rule row index {rule.row} is out of range; "
                              "skipped.")
                return
            top, bottom = self._row_bounds[rule.row]
            y = top if rule.where == "above" else bottom
        y += rule.pad

        if rule.cols is None:
            x_start, x_end = x0, x0 + table_w
        else:
            a, b = (rule.cols, rule.cols) if isinstance(rule.cols, int) \
                else rule.cols
            x_start = x0 + L["col_x"][a] + self.cell_pad * 0.5
            x_end = x0 + L["col_x"][b + 1] - self.cell_pad * 0.5

        self._hline(fig, total_w, total_h, x_start, x_end, y,
                    self.style.width(rule.weight), rule.linestyle, rule.color)
