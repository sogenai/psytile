"""和文フォントの探索・登録・取得。

matplotlib に同梱されるフォントは欧文のみで、日本語を描画すると豆腐（□）
になる。このモジュールは次の3段階でフォントを解決する。

1. **同梱** — パッケージ内の ``psytile/_fonts/`` に置かれたフォント
2. **ローカル指定** — 環境変数 ``PSYTILE_FONT_DIR``（``os.pathsep`` 区切り）
3. **キャッシュ** — 過去にダウンロードしたフォント（OSごとのキャッシュ領域）

いずれにも無ければ、明示的な指示があったときに限りダウンロードする。
ライブラリの読み込みだけで勝手に通信することはない。

    import psytile
    psytile.install_japanese_font()      # 一度だけ実行すればよい

    # または、書式側で許可する
    doc = ApaDocument(style=jpa_style(download_fonts=True))

フォントの形式
--------------
フォントの文字の形の収め方には、TrueType 方式（glyf）と CFF 方式がある。
matplotlib は CFF 方式の OpenType フォントを PDF に埋め込むとき、
TrueType として扱ってしまい、一部の PDF ビューア（MuPDF など）で文字が
表示されなくなる（https://github.com/sogenai/psytile/issues/1）。
そのため psytile は TrueType 方式の和文フォントを優先して使い、取得する
フォントも TrueType 方式のもの（Google Fonts が配布する Noto Serif JP /
Noto Sans JP）にしている。

ライセンス
----------
取得する Noto Serif JP / Noto Sans JP は SIL Open Font License 1.1 で
提供されている。再配布は可能だが、その場合はライセンス全文を同梱する
必要がある。``psytile/_fonts/`` にフォントを置いて配布する場合は、同じ
場所に ``LICENSE`` (OFL) も置くこと。
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import warnings
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

__all__ = [
    "FontSource", "SOURCES", "install_japanese_font", "install_font_from_url",
    "register_local_fonts", "available_japanese_families", "font_dirs",
    "cache_dir", "font_status", "font_format",
]

FONT_SUFFIXES = (".otf", ".ttf", ".ttc", ".otc")

# 探索対象とする和文フォント名（システムに入っているものも拾う）
JAPANESE_FAMILIES = [
    "Noto Sans JP", "Noto Serif JP",
    "Noto Sans CJK JP", "Noto Serif CJK JP",
    "IPAexGothic", "IPAexMincho", "IPAGothic", "IPAPGothic", "IPAMincho",
    "Hiragino Sans", "Hiragino Kaku Gothic ProN", "Hiragino Mincho ProN",
    "BIZ UDMincho", "BIZ UDPMincho", "BIZ UDMincho Medium",
    "BIZ UDPMincho Medium", "BIZ UDGothic", "BIZ UDPGothic",
    "Yu Gothic", "Yu Mincho", "MS Gothic", "MS Mincho", "Meiryo",
    "TakaoGothic", "VL Gothic", "Source Han Sans JP",
]


@dataclass(frozen=True)
class FontSource:
    """ダウンロード可能なフォントの定義。

    Google Fonts が配布する可変フォント（太さを自由に変えられる TrueType
    フォント）を1つ取得し、そこから太さを固定したフォント（Regular・Bold
    など）を作って保存する。matplotlib は可変フォントの太さを選べないため。

    URL はコミットで固定してあるため、上流の更新で内容が変わることはない。
    sha256 はダウンロードの完全性を検証するために使う。
    """
    key: str
    family: str                  # matplotlib 上のファミリー名
    generic: str                 # 'sans-serif' | 'serif'
    url: str                     # 可変フォント（TrueType）
    sha256: str
    size: int                    # ダウンロードするバイト数
    stem: str                    # 保存するファイル名の頭（NotoSerifJP など）
    weights: dict = field(default_factory=lambda: {"Regular": 400,
                                                   "Bold": 700})
    # 太さを固定したフォント（psytile が作るファイル）の正しい SHA-256
    static_sha256: dict = field(default_factory=dict)
    license: str = "SIL Open Font License 1.1"

    def filename(self, weight):
        """太さを固定したフォントの保存名（NotoSerifJP-Regular.ttf など）。"""
        return f"{self.stem}-{weight}.ttf"

    def total_bytes(self, weights=None):
        """ダウンロードするバイト数（太さの数によらず1ファイル）。"""
        return self.size


# google/fonts リポジトリの 2026-12-18 のコミットで固定する
_GOOGLE_FONTS = ("https://github.com/google/fonts/raw/"
                 "ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl")

SOURCES = {
    "noto-sans-jp": FontSource(
        key="noto-sans-jp",
        family="Noto Sans JP",
        generic="sans-serif",
        url=f"{_GOOGLE_FONTS}/notosansjp/NotoSansJP%5Bwght%5D.ttf",
        sha256="c2f3b4d463500a2ddcd3849cded1fceeb9fd6d1c32e6cbecd568453ba50fc68f",
        size=9589900,
        stem="NotoSansJP",
        static_sha256={
            "Regular": "3af81746e146fe2c47478930529ed32b"
                       "2734c8e4ef8b5c0d33f141a7aaf7c6be",
            "Bold": "affb9718a33bd82b25ae02eac1d04b58"
                    "215c1ac1459f5daaa5530763902326d1",
        },
    ),
    "noto-serif-jp": FontSource(
        key="noto-serif-jp",
        family="Noto Serif JP",
        generic="serif",
        url=f"{_GOOGLE_FONTS}/notoserifjp/NotoSerifJP%5Bwght%5D.ttf",
        sha256="2fd527ba12b6a44ec30d796d633360da0aeba6c5d4af1304ce12bb4dc15a7dfc",
        size=13574352,
        stem="NotoSerifJP",
        static_sha256={
            "Regular": "653180aba98a738ff2cc162fa4506aae"
                       "332a8a0d875fac5a066656591790c272",
            "Bold": "6ba4c7169151aef0eb013699410f9c7a"
                    "ea682e86418ee980bdfade065ce992de",
        },
    ),
}

DEFAULT_SOURCE = "noto-sans-jp"

# install_font_from_url() で受け取る大きさの上限
MAX_FONT_BYTES = 200_000_000


# ============================================================================
# 場所の解決
# ============================================================================
def bundled_dir():
    """パッケージに同梱されたフォントの置き場。"""
    return Path(__file__).parent / "_fonts"


def cache_dir():
    """ダウンロードしたフォントの保存先。"""
    env = os.environ.get("PSYTILE_FONT_DIR")
    if env:
        return Path(env.split(os.pathsep)[0]).expanduser()
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA")
                    or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "psytile" / "fonts"


def font_dirs():
    """フォントを探索するディレクトリを優先順に返す。"""
    dirs = [bundled_dir()]
    env = os.environ.get("PSYTILE_FONT_DIR")
    if env:
        dirs += [Path(p).expanduser() for p in env.split(os.pathsep) if p]
    dirs.append(cache_dir())
    seen, out = set(), []
    for d in dirs:
        key = str(d.resolve()) if d.exists() else str(d)
        if key not in seen:
            seen.add(key)
            out.append(d)
    return out


# ============================================================================
# 登録
# ============================================================================
_registered = set()


def register_local_fonts(force=False):
    """探索対象のディレクトリにあるフォントを matplotlib に登録する。

    matplotlib のフォント一覧はプロセスごとに構築されるため、
    セッションのたびに呼ぶ必要がある（重複登録は自動的に避ける）。

    Returns
    -------
    set of str
        登録されたファミリー名。
    """
    from matplotlib import font_manager

    families = set()
    known = _known_files()
    for directory in font_dirs():
        if not directory.is_dir():
            continue
        for path in sorted(directory.iterdir()):
            if path.suffix.lower() not in FONT_SUFFIXES:
                continue
            key = str(path.resolve())
            if key in _registered and key in known and not force:
                families.add(_family_of(path))
                continue
            try:
                font_manager.fontManager.addfont(str(path))
                _registered.add(key)
                families.add(_family_of(path))
            except Exception as exc:                       # 壊れたファイル等
                warnings.warn(f"Could not register font {path.name}: {exc}")
    families.discard(None)
    _prefer_truetype_entries()
    return families


def _known_files():
    """matplotlib のフォント一覧に今入っているファイル。

    matplotlib はフォントのファイルが見つからなくなると一覧を作り直し、
    psytile が登録したフォントも消える。登録済みかどうかは、この一覧で
    確かめる（作り直されていたら登録し直す）。
    """
    from matplotlib import font_manager
    return {str(Path(e.fname).resolve()) for e in font_manager.fontManager.ttflist}


def _register_files(paths):
    """指定したフォントファイルだけを matplotlib に登録する。

    ``dest`` に探索対象外のフォルダを指定して取得した場合でも、
    取得したフォントをそのまま使えるようにするため。
    """
    from matplotlib import font_manager

    known = _known_files()
    for path in paths:
        path = Path(path)
        if not path.is_file():
            continue
        key = str(path.resolve())
        if key in _registered and key in known:
            continue
        try:
            font_manager.fontManager.addfont(str(path))
            _registered.add(key)
        except Exception as exc:                           # 壊れたファイル等
            warnings.warn(f"Could not register font {path.name}: {exc}")
    _prefer_truetype_entries()


# ============================================================================
# フォントの形式（TrueType / CFF）
# ============================================================================
@lru_cache(maxsize=None)
def _outline_format(path):
    """フォントファイルの文字の形の収め方を返す: 'truetype' / 'cff' / None。"""
    try:
        from fontTools.ttLib import TTFont
    except ImportError:                                    # pragma: no cover
        return None
    options = ({"fontNumber": 0}
               if str(path).lower().endswith((".ttc", ".otc")) else {})
    try:
        font = TTFont(str(path), lazy=True, **options)
    except Exception:
        return None
    try:
        if "glyf" in font:
            return "truetype"
        if "CFF " in font or "CFF2" in font:
            return "cff"
        return None
    finally:
        font.close()


def _is_complete_truetype(path):
    """最後まで書き込まれた TrueType フォントか。

    Google ドライブへの同期が途中で終わったときなど、ファイルが途中で
    切れていると、先頭にある表の一覧は読めても中身が足りない。すべての
    表がファイルの大きさに収まっているかを確かめる。
    """
    from fontTools.ttLib import TTFont
    try:
        size = os.path.getsize(path)
        font = TTFont(str(path), lazy=True)
    except Exception:
        return False
    try:
        return "glyf" in font and all(
            entry.offset + entry.length <= size
            for entry in font.reader.tables.values())
    finally:
        font.close()


def font_format(family):
    """matplotlib が使うフォントファイルの形式を返す: 'truetype' / 'cff' / None。

    PDF に埋め込んだときに正しく表示されるのは 'truetype' のフォント。
    """
    from matplotlib import font_manager
    try:
        path = font_manager.findfont(
            font_manager.FontProperties(family=family),
            fallback_to_default=False)
    except Exception:
        return None
    return _outline_format(path)


def _prefer_truetype_entries():
    """同じ名前・太さ・字形の TrueType 版があるとき、CFF 版を使わないようにする。

    0.4.0 以前に取得した CFF 版の Noto Serif JP などが残っていても、
    TrueType 版が使われるようにするため。対象は和文フォントと psytile が
    登録したフォントだけで、利用者のほかのフォントには触れない。
    """
    from matplotlib import font_manager

    manager = font_manager.fontManager
    targets = set(JAPANESE_FAMILIES) | {
        e.name for e in manager.ttflist
        if str(Path(e.fname).resolve()) in _registered}
    groups = {}
    for entry in manager.ttflist:
        if entry.name not in targets:
            continue
        groups.setdefault((entry.name, entry.style, str(entry.weight)),
                          []).append(entry)
    drop = set()
    for entries in groups.values():
        if len(entries) < 2:
            continue
        formats = [_outline_format(e.fname) for e in entries]
        if "truetype" in formats and "cff" in formats:
            drop.update(id(e) for e, f in zip(entries, formats) if f == "cff")
    if drop:
        manager.ttflist = [e for e in manager.ttflist if id(e) not in drop]
        manager._findfont_cached.cache_clear()


def _family_of(path):
    from matplotlib import font_manager
    try:
        return font_manager.FontProperties(fname=str(path)).get_name()
    except Exception:
        return None


def installed_families():
    """matplotlib が現在認識しているファミリー名の集合。"""
    from matplotlib import font_manager
    return {f.name for f in font_manager.fontManager.ttflist}


def available_japanese_families(register=True):
    """使用可能な和文フォントを優先順に返す。"""
    if register:
        register_local_fonts()
    available = installed_families()
    return [name for name in JAPANESE_FAMILIES if name in available]


# ============================================================================
# 取得
# ============================================================================
# 保存するファイル名に使ってよい文字（英数字・和文などの文字、空白、. _ -）
_SAFE_NAME = re.compile(r"^[\w][\w .\-]*$")


def _font_filename(url):
    """URL から保存するファイル名を取り出し、安全かどうか確かめる。

    - http / https 以外（file:// など）は受け付けない
    - パスの区切りや、先頭が「.」の名前は受け付けない
    - 拡張子がフォント（.otf / .ttf / .ttc / .otc）でなければ受け付けない
    """
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("https", "http"):
        raise ValueError(
            f"unsupported URL scheme {parsed.scheme!r} in {url!r}; "
            "use an https:// URL.")
    name = urllib.parse.unquote(parsed.path).rsplit("/", 1)[-1]
    if not _SAFE_NAME.match(name) or "\\" in name:
        raise ValueError(
            f"could not derive a safe file name from {url!r}; the URL path "
            "must end with a font file name such as NotoSansJP-Regular.otf.")
    if Path(name).suffix.lower() not in FONT_SUFFIXES:
        raise ValueError(
            f"{url!r} does not point to a font file "
            f"(expected one of {', '.join(FONT_SUFFIXES)}).")
    return name


def _check_integrity_options(url, sha256):
    """取得元の安全性に関わる指定を確かめ、弱い場合は警告する。"""
    if sha256 is not None:
        if not re.fullmatch(r"[0-9a-fA-F]{64}", str(sha256)):
            raise ValueError("sha256 must be a 64-character hexadecimal string.")
        return sha256.lower()
    warnings.warn(
        f"No sha256 was given for {url}, so the downloaded file will not be "
        "verified. Pass sha256=... (published by the font's distributor) to "
        "make sure the file has not been tampered with.", stacklevel=3)
    if urllib.parse.urlparse(url).scheme == "http":
        warnings.warn(
            f"{url} uses plain http; the file can be altered in transit. "
            "Prefer an https:// URL.", stacklevel=3)
    return None


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """暗号化されない通信や、http(s) 以外への転送を拒否する。

    標準の動作では、https の URL から http や ftp へ転送されても従うため。
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urllib.parse.urlparse(req.full_url).scheme.lower()
        new = urllib.parse.urlparse(newurl).scheme.lower()
        allowed = ("https",) if old == "https" else ("https", "http")
        if new not in allowed:
            raise urllib.error.URLError(
                f"refusing a redirect from {old} to {newurl!r}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open_url(request, timeout):
    """URL を開く。スキームは呼び出し側（_download）で http(s) に限定済み。"""
    opener = urllib.request.build_opener(_SafeRedirect)
    return opener.open(request, timeout=timeout)


def _sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _settle(tmp, dest):
    """書き終えた一時ファイルを、保存先の名前に変える。"""
    with contextlib.suppress(OSError):       # 権限を変えられない保存先もある
        os.chmod(tmp, 0o644)
    os.replace(tmp, dest)


def _place_file(source, dest):
    """作り終えたファイルを保存先に置く。

    保存先に書きかけのフォントを残さないよう、別の名前で書き終えてから名前を
    変える。別の名前は予測できないものにする（他人も書き込めるフォルダで、
    同じ名前のリンクを先に置かれて別のファイルを上書きしないように）。
    """
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False,
                                     suffix=".part") as handle:
        tmp = Path(handle.name)
        try:
            with open(source, "rb") as made:
                shutil.copyfileobj(made, handle)
        except BaseException:
            handle.close()
            tmp.unlink()
            raise
    try:
        _settle(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)


def _forget_files(paths):
    """中身を入れ替えたフォントについて、matplotlib が覚えている情報を消す。"""
    from matplotlib import font_manager

    keys = {str(Path(p).resolve()) for p in paths}
    manager = font_manager.fontManager
    manager.ttflist = [e for e in manager.ttflist
                       if str(Path(e.fname).resolve()) not in keys]
    _registered.difference_update(keys)
    _outline_format.cache_clear()
    for cached in (manager._findfont_cached,
                   getattr(font_manager, "_get_font", None)):
        if hasattr(cached, "cache_clear"):
            cached.cache_clear()


def _download(url, dest, sha256=None, timeout=60, progress=True, label="",
              max_bytes=MAX_FONT_BYTES):
    """1ファイルをダウンロードする（不完全な書き込みを残さない）。

    ``max_bytes`` を超えたら中止する（終わらない応答でディスクを使い切らない
    ように）。
    """
    from . import __version__

    # file:// などで手元のファイルを読み出さないよう、ここでも確かめる
    if urllib.parse.urlparse(url).scheme not in ("https", "http"):
        raise ValueError(f"refusing to download from non-http(s) URL {url!r}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(
        url, headers={"User-Agent": f"psytile/{__version__} (+matplotlib)"})
    too_big = (f"{url} is larger than the limit of {max_bytes / 1e6:.0f} MB; "
               "the download was stopped.")
    tmp = None
    try:
        with _open_url(request, timeout) as response:
            total = int(response.headers.get("Content-Length") or 0)
            if total > max_bytes:
                raise OSError(too_big)
            digest = hashlib.sha256()
            with tempfile.NamedTemporaryFile(
                    dir=dest.parent, delete=False, suffix=".part") as handle:
                tmp = Path(handle.name)
                read = 0
                last = -1.0
                while True:
                    chunk = response.read(1 << 16)
                    if not chunk:
                        break
                    read += len(chunk)
                    if read > max_bytes:
                        raise OSError(too_big)
                    handle.write(chunk)
                    digest.update(chunk)
                    if progress and total:
                        pct = read / total
                        if pct - last >= 0.05 or read == total:
                            last = pct
                            print(f"\r  {label} {read / 1e6:5.1f} / "
                                  f"{total / 1e6:.1f} MB ({pct:3.0%})",
                                  end="", file=sys.stderr)
        if progress and total:
            print(file=sys.stderr)

        if sha256 and digest.hexdigest() != sha256:
            raise OSError(
                f"checksum mismatch for {url}\n"
                f"  expected {sha256}\n  got      {digest.hexdigest()}\n"
                "The download may be corrupted, or the upstream file changed.")
        _settle(tmp, dest)
        tmp = None
        return dest
    except urllib.error.URLError as exc:
        raise OSError(
            f"could not download {url}: {exc}\n"
            "If this machine has no internet access or sits behind a proxy, "
            "download the font manually, put it in a directory, and set "
            "PSYTILE_FONT_DIR to that directory.") from exc
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()


def _is_genuine(path, spec, weight):
    """psytile が作ったフォントそのものか（途中で切れたり、別物でないか）。

    作られるファイルは毎回同じ中身になるので、正しい SHA-256 と照合する。
    正しい値が登録されていない定義では、最後まで書かれているかだけを見る。
    """
    if not path.is_file():
        return False
    expected = spec.static_sha256.get(weight)
    if expected is None:
        return _is_complete_truetype(path)
    return _sha256_of(path) == expected


def install_japanese_font(source=DEFAULT_SOURCE, weights=("Regular", "Bold"),
                          dest=None, force=False, timeout=60, progress=True):
    """和文フォント（TrueType 方式）を取得して matplotlib に登録する。

    Google Fonts の可変フォントを1つ取得し、太さを固定したフォント
    （NotoSerifJP-Regular.ttf など）を作って保存する。作るのは初回だけで、
    1つの太さに10〜30秒ほどかかる。すでに作ってあれば、psytile が作った
    ものと同じ中身かを SHA-256 で確かめたうえで、それを使う（``force=True``
    で作り直す）。途中で切れていたり別物だったりしたら、取得し直して
    置き換える。

    Parameters
    ----------
    source : str
        SOURCES のキー。'noto-sans-jp'（既定, 取得は約10MB）または
        'noto-serif-jp'（約14MB）。
    weights : tuple of str
        作る太さ。APAの図表番号は太字なので、既定で Bold も作る。
    dest : path-like, optional
        保存先。既定はOSのキャッシュ領域（``cache_dir()``）。
        環境変数 ``PSYTILE_FONT_DIR`` があれば、その最初のフォルダ。
    force : bool
        すでにあるフォントを無視して取得し直す。
    progress : bool
        進捗を標準エラー出力に表示する。

    Returns
    -------
    str
        使用可能になったファミリー名。
    """
    if source not in SOURCES:
        raise ValueError(f"unknown font source {source!r}; "
                         f"choose from {sorted(SOURCES)}")
    spec = SOURCES[source]
    unknown = [w for w in weights if w not in spec.weights]
    for w in unknown:
        warnings.warn(f"{spec.family} has no {w} weight; skipped.")
    weights = [w for w in weights if w in spec.weights]
    target = Path(dest).expanduser() if dest else cache_dir()

    # すでに作ってあるか（探索対象のフォルダか保存先にあれば使う）
    unconfirmed = []            # 使えそうだが、psytile が作ったものではないもの
    if not force:
        found = []
        for w in weights:
            paths = [directory / spec.filename(w)
                     for directory in [target, *font_dirs()]]
            genuine = [p for p in paths if _is_genuine(p, spec, w)]
            if genuine:
                found.append(genuine[0])
            unconfirmed += (genuine or [
                p for p in paths
                if p.is_file() and _is_complete_truetype(p)])[:1]
        if len(found) == len(weights):
            register_local_fonts()
            _register_files(found)
            if font_format(spec.family) == "truetype":
                return spec.family
        if progress and unconfirmed:
            print(f"The saved {spec.family} files are not the ones psytile "
                  "makes, so they are made again.", file=sys.stderr)

    if progress:
        print(f"Downloading {spec.family} (about {spec.size / 1e6:.0f} MB) "
              f"to {target}", file=sys.stderr)
        print(f"  License: {spec.license}", file=sys.stderr)

    target.mkdir(parents=True, exist_ok=True)
    saved = []
    # 可変フォントは一時フォルダに置き、作り終えたら消す
    # （保存先が Google ドライブなどでも、大きなファイルを同期させない）
    with tempfile.TemporaryDirectory() as work:
        variable = Path(work) / f"{spec.stem}-variable.ttf"
        try:
            _download(spec.url, variable, spec.sha256, timeout=timeout,
                      progress=progress, label="download",
                      max_bytes=spec.size)
        except OSError as exc:
            if not weights or len(unconfirmed) < len(weights):
                raise
            # 取得できないときは、確かめられなかったことを伝えて手元のものを使う
            warnings.warn(
                f"{', '.join(str(p) for p in unconfirmed)} could not be "
                "confirmed to be the original font files, and they could not "
                f"be downloaded again ({exc}). They are used as they are.",
                stacklevel=2)
            register_local_fonts()
            _register_files(unconfirmed)
            return spec.family
        for w in weights:
            if progress:
                print(f"  Making {spec.family} {w} (10-30 s)",
                      file=sys.stderr)
            out = target / spec.filename(w)
            _make_static_font(variable, out, spec.family, w,
                              spec.weights[w], work)
            saved.append(out)
            if progress and spec.static_sha256 and \
                    not _is_genuine(out, spec, w):
                print("  Note: this version of fontTools makes slightly "
                      "different files, so they will be made again next time.",
                      file=sys.stderr)

    _forget_files(saved)
    register_local_fonts(force=True)
    _register_files(saved)          # dest が探索対象外のフォルダでも使えるように
    if font_format(spec.family) != "truetype":
        raise OSError(
            f"{spec.family} was saved to {target} but matplotlib does not "
            "use it. Try deleting matplotlib's font cache "
            "(matplotlib.get_cachedir()) and restarting Python.")
    return spec.family


def _make_static_font(variable, out, family, weight_name, weight_value, work):
    """可変フォントから、太さを固定した TrueType フォントを作って保存する。

    同じ可変フォントからは、いつ・どの版の fontTools で作っても同じ中身に
    なるようにする（あとで SHA-256 で照合できるように）。そのため、更新日時は
    元のまま変えず、版によって書き方の違う BASE 表（組版ソフトが使う縦組みの
    基準線の情報。matplotlib は使わない）は除く。
    """
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer

    font = TTFont(str(variable), recalcTimestamp=False)
    # すべての軸を固定する（太さ以外の軸は既定値）
    location = {axis.axisTag: axis.defaultValue for axis in font["fvar"].axes}
    location["wght"] = weight_value
    static = instancer.instantiateVariableFont(font, location)

    # 名前と太さの情報を、固定した太さに合わせる
    ps_family = family.replace(" ", "")
    names = static["name"]
    for name_id in (1, 2, 4, 6, 16, 17, 21, 22, 25):
        names.removeNames(nameID=name_id)
    for name_id, value in {1: family, 2: weight_name,
                           4: f"{family} {weight_name}",
                           6: f"{ps_family}-{weight_name}"}.items():
        names.setName(value, name_id, 3, 1, 0x409)
        names.setName(value, name_id, 1, 0, 0)
    os2 = static["OS/2"]
    os2.usWeightClass = weight_value
    bold = weight_value >= 700
    os2.fsSelection = (os2.fsSelection & ~0b1100001) | (
        0b100000 if bold else 0b1000000)        # bit5: bold / bit6: regular
    static["head"].macStyle = (static["head"].macStyle & ~1) | int(bold)

    if "BASE" in static:
        del static["BASE"]

    made = Path(work) / f"static-{out.name}"
    static.save(str(made))
    _place_file(made, out)
    made.unlink()
    _outline_format.cache_clear()
    return out


def install_font_from_url(url, dest=None, sha256=None, timeout=60,
                          progress=True, max_bytes=MAX_FONT_BYTES):
    """任意のフォントURLから取得して登録する。

    社内ミラーや、上記以外のフォント（IPAex など）を使う場合に。

    Parameters
    ----------
    url : str
        フォントファイルの URL。https を推奨（file:// などは不可）。
        パスの末尾はフォントのファイル名（.otf / .ttf / .ttc / .otc）であること。
    sha256 : str, optional
        配布元が公開している SHA-256。指定すると、取得した内容と照合し、
        一致しなければ保存しない。保存先に同じ名前のファイルがあるときも
        照合し、一致しなければ取得し直して置き換える。省略すると照合
        できないため警告を出す。
    max_bytes : int
        受け取る大きさの上限（既定は 200 MB）。超えたら中止する。

    Returns
    -------
    str
        登録されたファミリー名。

    Notes
    -----
    取得したフォントは matplotlib（FreeType）が読み込むため、信頼できる
    配布元のファイルだけを指定すること。
    """
    name = _font_filename(url)
    sha256 = _check_integrity_options(url, sha256)
    target = Path(dest).expanduser() if dest else cache_dir()
    path = target / name
    fetch = not path.exists()
    if not fetch and sha256 and _sha256_of(path) != sha256:
        warnings.warn(
            f"{path} already exists but does not match the given sha256, so "
            "it is downloaded again and replaced.", stacklevel=2)
        fetch = True
    if fetch:
        _download(url, path, sha256, timeout=timeout, progress=progress,
                  label=path.name, max_bytes=max_bytes)
        _forget_files([path])
    family = _family_of(path)
    if family is None:
        if fetch:
            path.unlink()           # 読めないファイルを残して、次に使わないように
        raise OSError(f"{path} could not be read as a font.")
    register_local_fonts(force=True)
    _register_files([path])         # dest が探索対象外のフォルダでも使えるように
    return family


# ============================================================================
# 診断
# ============================================================================
def font_status():
    """フォントの解決状況をまとめて返す（トラブル時の確認用）。"""
    register_local_fonts()
    return {
        "search_dirs": [str(d) for d in font_dirs()],
        "cache_dir": str(cache_dir()),
        "bundled": bundled_dir().is_dir(),
        "japanese_available": available_japanese_families(register=False),
        # PDF に埋め込んで正しく表示されるのは "truetype" のフォント
        "japanese_formats": {
            name: font_format(name)
            for name in available_japanese_families(register=False)},
        "downloadable": {k: f"{v.family} ({v.size / 1e6:.0f} MB)"
                         for k, v in SOURCES.items()},
    }
