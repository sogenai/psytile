"""
psytile
=======

APA第7版に準拠した図と表を、同じ操作感で作るためのパッケージ。

図も表も APAでは同じ構造を持つ（番号 → タイトル → 本体 → 注）ため、
このパッケージでは共通の基底クラス ApaElement にその部分をまとめている。
どの要素も同じ引数名・同じメソッドを持つ::

    number, title, note, specific_notes, probability_note
    .render()  .figure  .ax  .save(path)  .close()

基本的な使い方
--------------

    from psytile import ApaDocument, Rule, Spanner, sup

    doc = ApaDocument(auto_number=True, font_size=10)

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
    psytile.install_japanese_font()          # 約9MB、キャッシュに保存

    doc = ApaDocument(japanese=True, figure_label="図", table_label="表",
                      note_label="注.")

自動で取得させる場合は ``ApaDocument(japanese=True, download_fonts=True)``。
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
from .style import ApaStyle
from .table import ApaTable, Rule, SectionRow, Spanner
from .text import Measurer, apa_num, format_p, sup

__version__ = "0.3.0"

__all__ = [
    # ファサード
    "ApaDocument",
    # 図
    "ApaFigure", "BarFigure", "ScatterFigure", "LineFigure", "HistogramFigure",
    "SigBar",
    # 表
    "ApaTable", "Rule", "Spanner", "SectionRow",
    # 共通
    "ApaStyle", "ApaElement", "Numbering", "Caption", "Measurer",
    # フォント
    "install_japanese_font", "install_font_from_url", "register_local_fonts",
    "available_japanese_families", "font_status", "font_dirs", "cache_dir",
    # 整形
    "apa_num", "format_p", "sup",
    "__version__",
]
