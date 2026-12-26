import matplotlib

matplotlib.use("Agg")          # 画面のない環境でも描画できるように

import matplotlib.pyplot as plt  # noqa: E402
import pytest  # noqa: E402
from matplotlib import font_manager  # noqa: E402

from psytile import fonts  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    """テストごとにフォントの保存先を一時フォルダにし、図を片づける。"""
    monkeypatch.setenv("PSYTILE_FONT_DIR", str(tmp_path / "fonts"))
    yield
    plt.close("all")


@pytest.fixture
def clean_font_manager():
    """テスト中に足したフォントを、終わったら matplotlib の一覧から外す。"""
    manager = font_manager.fontManager
    before = list(manager.ttflist)
    yield
    manager.ttflist = before
    manager._findfont_cached.cache_clear()
    fonts._outline_format.cache_clear()
