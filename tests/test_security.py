"""フォントの取得・保存と、外部データの扱いの安全性のテスト。

外部との通信は行わない（このコンピュータの中だけで動くサーバーを使う）。
"""

import hashlib
import http.server
import os
import shutil
import threading
import warnings

import matplotlib as mpl
import pytest
from matplotlib import font_manager
from test_font_format import make_font

from psytile import ApaTable, fonts, style_info


@pytest.fixture
def server(monkeypatch):
    """応答を差し替えられる、手元だけのサーバー。"""
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    routes = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            kind, value = routes[self.path]
            if kind == "redirect":
                self.send_response(302)
                self.send_header("Location", value)
                self.end_headers()
                return
            self.send_response(200)
            if kind == "body":
                self.send_header("Content-Length", str(len(value)))
            self.end_headers()
            try:
                self.wfile.write(value)
            except OSError:
                pass                       # 途中で切られるのは想定どおり

        def log_message(self, *args):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    routes["base"] = f"http://127.0.0.1:{httpd.server_port}"
    yield routes
    httpd.shutdown()
    httpd.server_close()


def install(url, dest, **kwargs):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return fonts.install_font_from_url(url, dest=dest, progress=False,
                                           **kwargs)


# ----------------------------------------------------------------- 照合
def test_existing_file_is_checked_against_sha256(tmp_path, server,
                                                 clean_font_manager):
    """同じ名前の別のファイルが先にあっても、sha256 と照合して置き換える。"""
    good = make_font(tmp_path / "good.ttf", "Psy Real").read_bytes()
    dest = tmp_path / "dest"
    dest.mkdir()
    make_font(dest / "font.ttf", "Psy Fake")
    fonts._register_files([dest / "font.ttf"])
    server["/font.ttf"] = ("body", good)
    with pytest.warns(UserWarning, match="does not match the given sha256"):
        family = fonts.install_font_from_url(
            server["base"] + "/font.ttf", dest=dest, progress=False,
            sha256=hashlib.sha256(good).hexdigest())
    assert family == "Psy Real"
    assert (dest / "font.ttf").read_bytes() == good
    names = {e.name for e in font_manager.fontManager.ttflist}
    assert "Psy Real" in names and "Psy Fake" not in names


def test_matching_existing_file_is_not_downloaded(tmp_path, monkeypatch,
                                                  clean_font_manager):
    path = make_font(tmp_path / "font.ttf", "Psy Here")
    monkeypatch.setattr(fonts, "_download", lambda *a, **k: pytest.fail("通信した"))
    assert install("https://example.com/font.ttf", tmp_path,
                   sha256=hashlib.sha256(path.read_bytes()).hexdigest()
                   ) == "Psy Here"


def test_built_in_sources_are_pinned():
    for spec in fonts.SOURCES.values():
        assert spec.url.startswith("https://")
        assert set(spec.static_sha256) == set(spec.weights)
        for value in (spec.sha256, *spec.static_sha256.values()):
            assert len(value) == 64 and int(value, 16)


def _pinned_source(tmp_path, monkeypatch):
    """正しい SHA-256 が決まっている、テスト用の取得元を用意する。"""
    variable = make_font(tmp_path / "var.ttf", "Psy Pin Test", style="Thin",
                         weight=200, variable=True)
    pins, work = {}, tmp_path / "work"
    work.mkdir()
    for name, value in (("Regular", 400), ("Bold", 700)):
        made = fonts._make_static_font(variable, tmp_path / f"{name}.ttf",
                                       "Psy Pin Test", name, value, work)
        pins[name] = fonts._sha256_of(made)
    monkeypatch.setitem(fonts.SOURCES, "psy-pin", fonts.FontSource(
        key="psy-pin", family="Psy Pin Test", generic="serif",
        url="https://example.com/v.ttf", sha256="0" * 64, size=10 ** 6,
        stem="PsyPinTest", static_sha256=pins))
    return variable, pins


def test_static_fonts_are_reproducible_and_replaced_if_forged(
        tmp_path, monkeypatch, clean_font_manager):
    """保存先に同じ名前の偽物が置かれていたら、取り直して置き換える。"""
    variable, pins = _pinned_source(tmp_path, monkeypatch)
    calls = []

    def fake_download(url, dest, sha256=None, **kwargs):
        calls.append(url)
        shutil.copy(variable, dest)

    monkeypatch.setattr(fonts, "_download", fake_download)
    dest = tmp_path / "dest"
    dest.mkdir()
    for name, value in (("Regular", 400), ("Bold", 700)):
        make_font(dest / f"PsyPinTest-{name}.ttf", "Psy Pin Test", name, value)
    for _ in range(2):                      # 2回目は照合だけで済む
        fonts.install_japanese_font(source="psy-pin", dest=dest,
                                    progress=False)
    assert len(calls) == 1
    for name, pin in pins.items():
        assert fonts._sha256_of(dest / f"PsyPinTest-{name}.ttf") == pin


def test_unconfirmed_fonts_are_used_with_a_warning_when_offline(
        tmp_path, monkeypatch, clean_font_manager):
    _pinned_source(tmp_path, monkeypatch)

    def offline(*args, **kwargs):
        raise OSError("no network")

    monkeypatch.setattr(fonts, "_download", offline)
    dest = tmp_path / "dest"
    dest.mkdir()
    with pytest.raises(OSError, match="no network"):
        fonts.install_japanese_font(source="psy-pin", dest=dest,
                                    progress=False)
    for name, value in (("Regular", 400), ("Bold", 700)):
        make_font(dest / f"PsyPinTest-{name}.ttf", "Psy Pin Test", name, value)
    with pytest.warns(UserWarning, match="could not be confirmed"):
        fonts.install_japanese_font(source="psy-pin", dest=dest,
                                    progress=False)


# ----------------------------------------------------------------- 転送と大きさ
@pytest.mark.parametrize("target", [
    "file:///etc/passwd", "ftp://127.0.0.1/font.ttf"])
def test_redirect_away_from_http_is_refused(tmp_path, server, target):
    server["/font.ttf"] = ("redirect", target)
    with pytest.raises(OSError, match="redirect|Redirect"):
        install(server["base"] + "/font.ttf", tmp_path / "dest")
    assert list((tmp_path / "dest").iterdir()) == []


@pytest.mark.parametrize("old, new, allowed", [
    ("https://a.example/f.ttf", "https://b.example/f.ttf", True),
    ("https://a.example/f.ttf", "http://b.example/f.ttf", False),
    ("http://a.example/f.ttf", "https://b.example/f.ttf", True),
])
def test_https_is_never_downgraded(old, new, allowed):
    handler = fonts._SafeRedirect()
    request = fonts.urllib.request.Request(old)
    if allowed:
        assert handler.redirect_request(request, None, 302, "", {},
                                        new).full_url == new
    else:
        with pytest.raises(fonts.urllib.error.URLError, match="refusing"):
            handler.redirect_request(request, None, 302, "", {}, new)


@pytest.mark.parametrize("kind", ["body", "no-length"])
def test_oversized_download_is_stopped(tmp_path, server, kind):
    server["/font.ttf"] = (kind, b"\0" * 300_000)
    dest = tmp_path / "dest"
    with pytest.raises(OSError, match="larger than the limit"):
        install(server["base"] + "/font.ttf", dest, max_bytes=100_000)
    assert list(dest.iterdir()) == []


def test_unreadable_download_is_not_kept(tmp_path, server):
    server["/font.ttf"] = ("body", b"this is not a font")
    dest = tmp_path / "dest"
    with pytest.raises(OSError, match="could not be read as a font"):
        install(server["base"] + "/font.ttf", dest)
    assert list(dest.iterdir()) == []


# ----------------------------------------------------------------- 保存
@pytest.mark.skipif(os.name == "nt", reason="リンクの作成に権限が必要")
def test_planted_links_are_not_followed(tmp_path):
    """保存先に仕掛けられたリンクをたどって、別のファイルを上書きしない。"""
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me")
    dest = tmp_path / "dest"
    dest.mkdir()
    (dest / ".font.ttf.part").symlink_to(victim)
    (dest / "font.ttf").symlink_to(victim)
    source = make_font(tmp_path / "s.ttf", "Psy Link")
    fonts._place_file(source, dest / "font.ttf")
    assert victim.read_text() == "keep me"
    assert (dest / "font.ttf").read_bytes() == source.read_bytes()
    assert not (dest / "font.ttf").is_symlink()


# ----------------------------------------------------------------- 外部データ
@pytest.mark.parametrize("preset", ["apa", "jpr"])
def test_table_text_is_never_passed_to_latex(preset):
    """利用者が usetex を有効にしていても、文字列を LaTeX に渡さない。"""
    assert style_info(preset)
    with mpl.rc_context({"text.usetex": True}):
        t = ApaTable(data=[[r"\input{/etc/passwd}", 1]], headers=["x", "y"],
                     style=preset)
        t.to_png()                          # LaTeX がなくても描ける
        assert not any(x.get_usetex() for x in t.figure.texts)
