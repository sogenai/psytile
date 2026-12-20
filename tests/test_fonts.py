"""フォント取得まわりの安全確認のテスト。通信は行わない。"""

import io
import shutil
from pathlib import Path

import matplotlib
import pytest

from psytile import fonts

DEJAVU = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"


def fake_download(url, dest, sha256=None, **kwargs):
    """通信の代わりに、matplotlib 同梱のフォントを保存先にコピーする。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(DEJAVU, dest)
    return dest


def test_cache_dir_follows_environment_variable(tmp_path, monkeypatch):
    monkeypatch.setenv("PSYTILE_FONT_DIR", str(tmp_path / "x"))
    assert fonts.cache_dir() == tmp_path / "x"


@pytest.mark.parametrize("url", [
    "file:///etc/passwd",
    "ftp://example.com/font.otf",
])
def test_rejects_non_http_urls(url):
    with pytest.raises(ValueError, match="scheme"):
        fonts.install_font_from_url(url, sha256="0" * 64)


@pytest.mark.parametrize("url", [
    "https://example.com/archive.zip",
    "https://example.com/fonts/",
    "https://example.com/..%5Cevil.otf",       # バックスラッシュを使った抜け道
    "https://example.com/.hidden.otf",
])
def test_rejects_unsafe_or_non_font_names(url):
    with pytest.raises(ValueError):
        fonts.install_font_from_url(url, sha256="0" * 64)


def test_path_parts_in_url_are_dropped():
    url = "https://example.com/a/..%2F..%2Fevil.otf"
    assert fonts._font_filename(url) == "evil.otf"


def test_rejects_malformed_sha256():
    with pytest.raises(ValueError, match="sha256"):
        fonts.install_font_from_url("https://example.com/f.ttf", sha256="abc")


def test_warns_without_hash_and_over_http(tmp_path, monkeypatch):
    monkeypatch.setattr(fonts, "_download", fake_download)
    with pytest.warns(UserWarning) as record:
        family = fonts.install_font_from_url(
            "http://example.com/DejaVuSans.ttf", dest=tmp_path / "dest")
    messages = " ".join(str(w.message) for w in record)
    assert "No sha256" in messages
    assert "plain http" in messages
    assert family == "DejaVu Sans"


def test_font_saved_outside_search_dirs_is_registered(tmp_path, monkeypatch):
    monkeypatch.setattr(fonts, "_download", fake_download)
    dest = tmp_path / "elsewhere"
    fonts.install_font_from_url("https://example.com/MyFont.ttf",
                                dest=dest, sha256="a" * 64)
    assert str((dest / "MyFont.ttf").resolve()) in fonts._registered


class FakeResponse(io.BytesIO):
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def test_download_itself_refuses_file_urls(tmp_path):
    with pytest.raises(ValueError, match="non-http"):
        fonts._download("file:///etc/hosts", tmp_path / "x.otf", progress=False)


def test_checksum_mismatch_leaves_no_file(tmp_path, monkeypatch):
    monkeypatch.setattr(fonts.urllib.request, "urlopen",
                        lambda *a, **k: FakeResponse(b"not the real font"))
    dest = tmp_path / "f.otf"
    with pytest.raises(OSError, match="checksum mismatch"):
        fonts._download("https://example.com/f.otf", dest, sha256="0" * 64,
                        progress=False)
    assert not dest.exists()
    assert list(tmp_path.iterdir()) == []     # 書きかけの .part も残らない


def test_checksum_match_saves_file(tmp_path, monkeypatch):
    import hashlib
    body = b"font bytes"
    monkeypatch.setattr(fonts.urllib.request, "urlopen",
                        lambda *a, **k: FakeResponse(body))
    dest = tmp_path / "f.otf"
    fonts._download("https://example.com/f.otf", dest,
                    sha256=hashlib.sha256(body).hexdigest(), progress=False)
    assert dest.read_bytes() == body
