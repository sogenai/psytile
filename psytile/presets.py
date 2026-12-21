"""学会・規定ごとの書式プリセット。

各プリセットは「ApaStyle のどの項目を、どの規定にもとづいて、どう変えるか」の
差分として登録する。新しい学会の規定を追加するときは、近いプリセットを
``base`` に指定して、違う項目だけを書けばよい::

    from psytile import register_style, ApaDocument

    register_style(
        "mylab", base="jpa",
        description="研究室の卒業論文の書式",
        table_label="表", figure_label="図",
    )
    doc = ApaDocument(style="mylab")

組み込みのプリセット
--------------------
apa     APA Publication Manual 第7版（英文）
jpa     日本心理学会『執筆・投稿の手びき（2022年版）』「心理学研究」（和文の図表）
jpa-en  同上（英文の図表）
jpr     同上「Japanese Psychological Research」
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field, fields

from .style import ApaStyle

__all__ = ["register_style", "get_style", "list_styles", "style_info",
           "apa_style", "jpa_style", "jpr_style", "StylePreset"]


@dataclass
class StylePreset:
    name: str
    base: str | None
    description: str
    source: str
    overrides: dict = field(default_factory=dict)

    def resolved(self):
        """base をたどって、ApaStyle に渡す項目をすべて集める。"""
        values = {}
        if self.base is not None:
            values.update(_PRESETS[self.base].resolved())
        values.update(copy.deepcopy(self.overrides))
        values["preset"] = self.name
        return values


_PRESETS: dict[str, StylePreset] = {}


def register_style(name, base=None, description="", source="",
                   replace=False, **overrides):
    """書式プリセットを登録する。

    Parameters
    ----------
    name : str
        プリセット名。``ApaDocument(style=name)`` などで使う。
    base : str, optional
        差分の元にするプリセット名。省略時は ApaStyle の既定値（APA）。
    description, source : str
        説明と、根拠にした規定（表示用）。
    replace : bool
        同じ名前のプリセットを置き換えるか。
    **overrides
        ApaStyle の項目と値。
    """
    if name in _PRESETS and not replace:
        raise ValueError(f"style {name!r} is already registered "
                         "(pass replace=True to overwrite it)")
    if base is not None and base not in _PRESETS:
        raise ValueError(f"unknown base style {base!r}; "
                         f"available: {', '.join(_PRESETS)}")
    known = {f.name for f in fields(ApaStyle)}
    unknown = set(overrides) - known
    if unknown:
        raise TypeError(f"unknown style option(s): {', '.join(sorted(unknown))}")
    _PRESETS[name] = StylePreset(name, base, description, source,
                                 dict(overrides))
    return _PRESETS[name]


def get_style(name, **overrides):
    """登録済みのプリセットから ApaStyle を作る。項目の上書きもできる。"""
    if isinstance(name, ApaStyle):
        return name.derive(**overrides) if overrides else name
    if name not in _PRESETS:
        raise ValueError(f"unknown style {name!r}; "
                         f"available: {', '.join(_PRESETS)}")
    values = _PRESETS[name].resolved()
    values.update(overrides)
    return ApaStyle(**values)


def list_styles():
    """登録済みのプリセットの名前と説明を返す。"""
    return {name: p.description for name, p in _PRESETS.items()}


def style_info(name):
    """プリセットの説明・根拠・設定値を返す。"""
    if name not in _PRESETS:
        raise ValueError(f"unknown style {name!r}; "
                         f"available: {', '.join(_PRESETS)}")
    p = _PRESETS[name]
    return {"name": p.name, "base": p.base, "description": p.description,
            "source": p.source, "settings": p.resolved()}


# ============================================================================
# 組み込みのプリセット
# ============================================================================
register_style(
    "apa",
    description="APA Publication Manual 第7版（英文）",
    source="American Psychological Association (2020), Publication Manual "
           "(7th ed.), Chapter 7",
    # ApaStyle の既定値が APA 第7版の書式：番号は太字、題は斜体、
    # 一般注は Note.、確率注は「*p < .05. **p < .01.」、図の文字は 8〜14 pt。
)

register_style(
    "jpa",
    base="apa",
    description="日本心理学会『執筆・投稿の手びき（2022年版）』心理学研究（和文の図表）",
    source="日本心理学会 (2022) 執筆・投稿の手びき 3.4.7, 3.8, 3.9",
    english_only=False,
    japanese=True,
    # 3.8.3(1) / 3.9.3(1)：和文の論文でも Table 1 / Figure 1
    table_label="Table",
    figure_label="Figure",
    # 見本 3.2〜3.7：番号は太字にも斜体にもしない。
    # 3.4.7(2)：ボールド体は見出しと因子構造の数値に限られる。
    number_style={"weight": "normal"},
    # 3.4.7(1)ii：斜体にできるのは英語の題。和文の題は立体。
    title_style={"style": "normal"},
    # 見本 3.2, 3.4, 3.6：和文は明朝体（欧文は Times 系）
    font_family="serif",
    # 3.8.4(1) / 3.9.4(1)：全体の注は「注）」
    note_label="注）",
    # 3.8.4(2)(3) / 3.9.4(2)(3)：特定注・有意水準の注は改行せずに続ける。
    # 見本 3.5：「*p < .05, **p < .01.」
    specific_notes_inline=True,
    p_levels={"*": ".05", "**": ".01", "***": ".001"},
    p_note_separator=", ",
    p_note_terminator=".",
    # 3.8.2(3)(4)：数値は中央そろえ、小数点の位置と桁数をそろえる
    table_col_align="decimal",
    # 3.9.2(4)ii：縦軸は、日本語なら縦書き
    ylabel_vertical="auto",
    # 3.9.2(3)ii：座標軸の太さは図中の一番太い線と同程度
    plot_line_width="axis",
    # 3.9.1(3)：最小の文字を 7 pt にしたときの横幅が 14 cm 以内
    size_check=True,
    font_size_min=7.0,
    font_size_max=None,
)

register_style(
    "jpa-en",
    base="jpa",
    description="日本心理学会『執筆・投稿の手びき（2022年版）』心理学研究（英文の図表）",
    source="日本心理学会 (2022) 執筆・投稿の手びき 3.4.7, 3.8, 3.9",
    japanese=False,
    # 3.4.7(1)ii・見本 3.3, 3.5, 3.7：英語の題は斜体
    title_style={"style": "italic"},
    note_label="Note.",
    # 3.9.2(4)ii：英語の縦軸は下から上へ横書き
    ylabel_vertical=False,
)

register_style(
    "jpr",
    base="jpa-en",
    description="Japanese Psychological Research（英文誌）",
    source="JPA Publication Manual for Japanese Psychological Research, "
           "4.8, 4.9",
    english_only=True,
    # 見本 4.2, 4.3：図は sans-serif（規定上の指定はない）
    font_family="sans-serif",
    # 4.8.4(3)：*、**、† は 5 %、1 %、10 %（見本 4.1 では *** も使用）
    p_levels={"†": ".10", "*": ".05", "**": ".01", "***": ".001"},
    # JPR には図の大きさを 7 pt で決める規定がない
    size_check=False,
    font_size_min=None,
    font_size_max=None,
)


# ============================================================================
# よく使う形の近道
# ============================================================================
def apa_style(**overrides):
    """APA 第7版（英文）の書式。"""
    return get_style("apa", **overrides)


def jpa_style(language="ja", **overrides):
    """日本心理学会『執筆・投稿の手びき』（心理学研究）の書式。

    Parameters
    ----------
    language : {'ja', 'en'}
        図表の言語。手びきでは、論文内の図表を英語か日本語のどちらかに統一し、
        原則として英語が望ましいとされている（3.8.2(2), 3.9.2(2)）。
    """
    if language not in ("ja", "en"):
        raise ValueError("language must be 'ja' or 'en'")
    return get_style("jpa" if language == "ja" else "jpa-en", **overrides)


def jpr_style(**overrides):
    """Japanese Psychological Research の書式。"""
    return get_style("jpr", **overrides)
