import matplotlib

matplotlib.use("Agg")          # 画面のない環境でも描画できるように

import matplotlib.pyplot as plt  # noqa: E402
import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    """テストごとにフォントの保存先を一時フォルダにし、図を片づける。"""
    monkeypatch.setenv("PSYTILE_FONT_DIR", str(tmp_path / "fonts"))
    yield
    plt.close("all")
