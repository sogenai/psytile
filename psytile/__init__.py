"""
psytile
=======

心理学の論文向けの三線表と図を、学会の書式に合わせて作るためのパッケージ。

書式はプリセットとして選べる::

    apa_style()               APA Publication Manual 第7版（英文）
    jpa_style()               日本心理学会『執筆・投稿の手びき（2022年版）』心理学研究（和文）
    jpa_style(language="en")  同上（英文の図表）
    jpr_style()               Japanese Psychological Research

学会や研究室の書式は ``register_style()`` で追加できる。

図も表も APAでは同じ構造を持つ（番号 → タイトル → 本体 → 注）ため、
このパッケージでは共通の基底クラス ApaElement にその部分をまとめている。
どの要素も同じ引数名・同じメソッドを持つ::

    number, title, note, specific_notes, probability_note
    .render()  .figure  .ax  .save(path)  .close()

基本的な使い方
--------------

    from psytile import ApaDocument, Rule, Spanner, apa_style, sup

    doc = ApaDocument(style=apa_style(), font_size=10)

    fig1 = doc.bar(
        x=["Control", "Treatment"], y=[3.2, 4.8], yerr=[0.4, 0.5],
        xlabel="Condition", ylabel="Mean Score",
        title="Mean Scores by Condition",
        note="Error bars represent 95% confidence intervals.",
        significance_bars=[((0, 1), 0.003)],
    )

    tbl1 = doc.table(
        data=[["Online program", 50, "3.42", "0.81"],
              ["Face-to-face program", 50, "3.87", "0.76"]],
        headers=["Condition", "n", "M", "SD"],
        title="Descriptive Statistics by Condition",
        note="N = 100. Values are fictitious.",
    )

    doc.save_all("output/", fmt="pdf")

単体で使う場合は要素クラスを直接呼ぶ::

    from psytile import BarFigure, ApaTable
    BarFigure(x=..., y=..., title="...", font_size=9).save("fig1.pdf")

日本語を使う
------------

matplotlib には和文フォントが同梱されていないため、初回だけ用意が必要::

    import psytile
    psytile.install_japanese_font()          # 取得は約10MB、キャッシュに保存

    doc = ApaDocument(style=jpa_style())     # 心理学研究の和文の図表

自動で取得させる場合は ``ApaDocument(style=jpa_style(download_fonts=True))``。
オフライン環境では ``psytile/_fonts/`` にフォントを置くか、環境変数
``PSYTILE_FONT_DIR`` で場所を指定する。現在の状況は
``psytile.font_status()`` で確認できる。

出力形式
--------

投稿にはベクター形式（.pdf / .eps / .svg）を推奨する。PDF/EPS には
``pdf.fonttype=42`` を設定しており、フォントは CID フォントとして
埋め込まれる。matplotlib の既定である Type 3 フォントは、文字を検索・
コピーできないうえ多くの学術誌が受理しないため、明示的に避けている。
"""

from .caption import Caption
from .document import ApaDocument
from .element import ApaElement, Numbering
from .figure import (ApaFigure, BarFigure, HistogramFigure, LineFigure,
                     ScatterFigure, SigBar)
from .fonts import (available_japanese_families, cache_dir, font_dirs,
                    font_status, install_font_from_url, install_japanese_font,
                    register_local_fonts)
from .presets import (apa_style, get_style, jpa_style, jpr_style, list_styles,
                      register_style, style_info)
from .style import ApaStyle
from .table import ApaTable, Rule, SectionRow, Spanner
from .text import Measurer, apa_num, format_p, sup

__version__ = "0.4.1"

__all__ = [
    # ファサード
    "ApaDocument",
    # 図
    "ApaFigure", "BarFigure", "ScatterFigure", "LineFigure", "HistogramFigure",
    "SigBar",
    # 表
    "ApaTable", "Rule", "Spanner", "SectionRow",
    # 書式
    "ApaStyle", "apa_style", "jpa_style", "jpr_style",
    "register_style", "get_style", "list_styles", "style_info",
    # 共通
    "ApaElement", "Numbering", "Caption", "Measurer",
    # フォント
    "install_japanese_font", "install_font_from_url", "register_local_fonts",
    "available_japanese_families", "font_status", "font_dirs", "cache_dir",
    # 整形
    "apa_num", "format_p", "sup",
    "__version__",
]
