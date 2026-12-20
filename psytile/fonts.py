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
    doc = ApaDocument(japanese=True, download_fonts=True)

ライセンス
----------
取得する Noto CJK は SIL Open Font License 1.1 で提供されている。
再配布は可能だが、その場合はライセンス全文を同梱する必要がある。
``psytile/_fonts/`` にフォントを置いて配布する場合は、同じ場所に
``LICENSE`` (OFL) も置くこと。
"""

from __future__ import annotations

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
from dataclasses import dataclass
from pathlib import Path

__all__ = [
    "FontSource", "SOURCES", "install_japanese_font", "install_font_from_url",
    "register_local_fonts", "available_japanese_families", "font_dirs",
    "cache_dir", "font_status",
]

FONT_SUFFIXES = (".otf", ".ttf", ".ttc", ".otc")

# 探索対象とする和文フォント名（システムに入っているものも拾う）
JAPANESE_FAMILIES = [
    "Noto Sans JP", "Noto Serif JP",
    "Noto Sans CJK JP", "Noto Serif CJK JP",
    "IPAexGothic", "IPAexMincho", "IPAGothic", "IPAPGothic", "IPAMincho",
    "Hiragino Sans", "Hiragino Kaku Gothic ProN", "Hiragino Mincho ProN",
    "Yu Gothic", "Yu Mincho", "MS Gothic", "MS Mincho", "Meiryo",
    "TakaoGothic", "VL Gothic", "Source Han Sans JP",
]


@dataclass(frozen=True)
class FontSource:
    """ダウンロード可能なフォントの定義。

    URL はタグで固定してあるため、上流の更新で内容が変わることはない。
    sha256 はダウンロードの完全性を検証するために使う。
    """
    key: str
    family: str                  # matplotlib 上のファミリー名
    generic: str                 # 'sans-serif' | 'serif'
    files: dict                  # {'Regular': (url, sha256, size), ...}
    license: str = "SIL Open Font License 1.1"

    def total_bytes(self, weights):
        return sum(self.files[w][2] for w in weights if w in self.files)


_NOTO = "https://github.com/googlefonts/noto-cjk/raw"

SOURCES = {
    "noto-sans-jp": FontSource(
        key="noto-sans-jp",
        family="Noto Sans JP",
        generic="sans-serif",
        files={
            "Regular": (
                f"{_NOTO}/Sans2.004/Sans/SubsetOTF/JP/NotoSansJP-Regular.otf",
                "dff723ba59d57d136764a04b9b2d03205544f7cd785a711442d6d2d085ac5073",
                4533028),
            "Bold": (
                f"{_NOTO}/Sans2.004/Sans/SubsetOTF/JP/NotoSansJP-Bold.otf",
                "1b0edfb500b73a4fa8a4fcaae1bbbd403994e08e73e3e0da37e70d3853f42c5f",
                4656448),
        },
    ),
    "noto-serif-jp": FontSource(
        key="noto-serif-jp",
        family="Noto Serif JP",
        generic="serif",
        files={
            "Regular": (
                f"{_NOTO}/Serif2.003/Serif/SubsetOTF/JP/NotoSerifJP-Regular.otf",
                "2c9a12dbd4f2408c4610c7ee84a108b62d7236c3775baed618c64d9cb44b2f04",
                6210492),
            "Bold": (
                f"{_NOTO}/Serif2.003/Serif/SubsetOTF/JP/NotoSerifJP-Bold.otf",
                "1e03488a0d5e819f07fcd74f54703a7961ba466d3ae900f8a2a730541e6d4543",
                6479172),
        },
    ),
}

DEFAULT_SOURCE = "noto-sans-jp"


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
    for directory in font_dirs():
        if not directory.is_dir():
            continue
        for path in sorted(directory.iterdir()):
            if path.suffix.lower() not in FONT_SUFFIXES:
                continue
            key = str(path.resolve())
            if key in _registered and not force:
                families.add(_family_of(path))
                continue
            try:
                font_manager.fontManager.addfont(str(path))
                _registered.add(key)
                families.add(_family_of(path))
            except Exception as exc:                       # 壊れたファイル等
                warnings.warn(f"Could not register font {path.name}: {exc}")
    families.discard(None)
    return families


def _register_files(paths):
    """指定したフォントファイルだけを matplotlib に登録する。

    ``dest`` に探索対象外のフォルダを指定して取得した場合でも、
    取得したフォントをそのまま使えるようにするため。
    """
    from matplotlib import font_manager

    for path in paths:
        path = Path(path)
        if not path.is_file():
            continue
        key = str(path.resolve())
        if key in _registered:
            continue
        try:
            font_manager.fontManager.addfont(str(path))
            _registered.add(key)
        except Exception as exc:                           # 壊れたファイル等
            warnings.warn(f"Could not register font {path.name}: {exc}")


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


def _download(url, dest, sha256=None, timeout=60, progress=True, label=""):
    """1ファイルをダウンロードする（不完全な書き込みを残さない）。"""
    from . import __version__

    # file:// などで手元のファイルを読み出さないよう、ここでも確かめる
    if urllib.parse.urlparse(url).scheme not in ("https", "http"):
        raise ValueError(f"refusing to download from non-http(s) URL {url!r}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(
        url, headers={"User-Agent": f"psytile/{__version__} (+matplotlib)"})
    tmp = None
    try:
        # スキームは直前で http/https に限定済み
        with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec B310
            total = int(response.headers.get("Content-Length") or 0)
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
                    handle.write(chunk)
                    digest.update(chunk)
                    read += len(chunk)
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
        shutil.move(str(tmp), str(dest))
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


def install_japanese_font(source=DEFAULT_SOURCE, weights=("Regular", "Bold"),
                          dest=None, force=False, timeout=60, progress=True):
    """和文フォントを取得して matplotlib に登録する。

    すでに使用可能な和文フォントがあれば何もしない（``force=True`` で強制）。

    Parameters
    ----------
    source : str
        SOURCES のキー。'noto-sans-jp'（既定, 約9MB）または
        'noto-serif-jp'（約12MB）。
    weights : tuple of str
        取得するウェイト。APAの図表番号は太字なので、既定で Bold も取る。
        Regular だけにすると番号が細字で描画される。
    dest : path-like, optional
        保存先。既定はOSのキャッシュ領域（``cache_dir()``）。
    force : bool
        既存のフォントを無視して取得し直す。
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

    if not force:
        register_local_fonts()
        if spec.family in installed_families():
            return spec.family

    target = Path(dest).expanduser() if dest else cache_dir()
    if progress:
        size = spec.total_bytes(weights) / 1e6
        print(f"Downloading {spec.family} ({', '.join(weights)}, "
              f"about {size:.0f} MB) to {target}", file=sys.stderr)
        print(f"  License: {spec.license}", file=sys.stderr)

    saved = []
    for weight in weights:
        if weight not in spec.files:
            warnings.warn(f"{spec.family} has no {weight} weight; skipped.")
            continue
        url, sha256, _ = spec.files[weight]
        path = target / Path(url).name
        saved.append(path)
        if path.exists() and not force:
            continue
        _download(url, path, sha256, timeout=timeout, progress=progress,
                  label=weight)

    register_local_fonts(force=True)
    _register_files(saved)          # dest が探索対象外のフォルダでも使えるように
    if spec.family not in installed_families():
        raise OSError(
            f"{spec.family} was downloaded to {target} but matplotlib still "
            "does not see it. Try deleting matplotlib's font cache "
            "(matplotlib.get_cachedir()) and restarting Python.")
    return spec.family


def install_font_from_url(url, dest=None, sha256=None, timeout=60,
                          progress=True):
    """任意のフォントURLから取得して登録する。

    社内ミラーや、上記以外のフォント（IPAex など）を使う場合に。

    Parameters
    ----------
    url : str
        フォントファイルの URL。https を推奨（file:// などは不可）。
        パスの末尾はフォントのファイル名（.otf / .ttf / .ttc / .otc）であること。
    sha256 : str, optional
        配布元が公開している SHA-256。指定すると、取得した内容と照合し、
        一致しなければ保存しない。省略すると照合できないため警告を出す。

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
    if not path.exists():
        _download(url, path, sha256, timeout=timeout, progress=progress,
                  label=path.name)
    register_local_fonts(force=True)
    _register_files([path])         # dest が探索対象外のフォルダでも使えるように
    family = _family_of(path)
    if family is None:
        raise OSError(f"{path} could not be read as a font.")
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
        "downloadable": {k: f"{v.family} "
                            f"({v.total_bytes(('Regular', 'Bold')) / 1e6:.0f} MB)"
                         for k, v in SOURCES.items()},
    }
