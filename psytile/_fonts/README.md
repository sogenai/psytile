# フォントの同梱について

このディレクトリに `.otf` / `.ttf` / `.ttc` を置くと、`psytile` が起動時に
自動で matplotlib へ登録します。ダウンロードもキャッシュも不要になるため、
オフライン環境や、解析環境を丸ごと配布・再現したい場合に有効です。

```
psytile/_fonts/
    NotoSansJP-Regular.otf
    NotoSansJP-Bold.otf
    LICENSE            <- フォントのライセンス全文（必須）
```

置いたあとは通常どおりに使えます。

```python
doc = ApaDocument(japanese=True)   # download_fonts は不要
```

## 注意点

**ライセンス全文を必ず同梱してください。** フォントごとにライセンスが異なります。

| フォント | ライセンス | 主な条件 |
|---|---|---|
| Noto Sans JP / Noto Serif JP | SIL Open Font License 1.1 | 再配布可。ライセンス全文を添付すること。フォント単体での有償販売は不可（ソフトウェアに同梱しての配布は可） |
| IPAex ゴシック / IPAex 明朝 | IPAフォントライセンス v1.0 | 再配布可。ライセンス全文（IPA_Font_License_Agreement_v1.0.txt）を添付すること。改変したフォントを配布する場合は名称の制限などの条件がある |

いずれのライセンスでも、フォントを使って作成した図表や文書（フォントを埋め込んだ PDF を含む）は、
複製や配布に伴う義務を負わずに利用できます。ただし、PDF などに埋め込まれたフォントを取り出して
別のフォントとして使う場合は、元のフォントのライセンスに従う必要があります。

**リポジトリの肥大化に注意してください。** Noto Sans JP は Regular と Bold で
約9MB あります。Git で管理する場合は Git LFS を検討するか、同梱せずに
`install_japanese_font()` でキャッシュへ取得する運用を推奨します。
このリポジトリの `.gitignore` は、ここに置いたフォントを Git の管理対象から外す設定に
なっています。同梱して配布する場合は、`.gitignore` の該当行を削除してください。

**太字が必要です。** APAでは図表番号（`Figure 1` / `表 1`）が太字なので、
Regular だけを置くと番号が細字で描画されます。Bold も併せて置いてください。

## 取得元

このディレクトリへ直接保存する場合:

```python
import psytile
from psytile.fonts import bundled_dir

psytile.install_japanese_font(dest=bundled_dir())   # psytile/_fonts/ に保存する
```

手動で取得する場合は次の場所から入手できます。

- Noto Sans JP / Noto Serif JP（OFL 1.1）: https://github.com/notofonts/noto-cjk
- IPAex フォント（IPAフォントライセンス v1.0）: https://moji.or.jp/ipafont/
