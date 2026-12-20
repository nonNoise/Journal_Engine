# 🛠️ 初回セットアップ（Windows / Mac / Linux）

[← README](../README.md) ・ [ドキュメント一覧](README.md)

Python を用意して、プロジェクトのフォルダーでコマンドを 2 つ実行するだけで使い始められます。

| 必要なもの | 備考 |
|---|---|
| Python **3.12 または 3.13** | 事前にインストールが必要 |
| インターネット接続 | 初回のダウンロード時のみ |
| Git | なくても可。GitHub の「Code → Download ZIP」で取得・展開できます |

> [!TIP]
> Node.js と PDF 用のブラウザーは、セットアップが自動で用意します（[詳しくは後述](#-自動で準備するもの)）。

---

## 🪟 Windows

**対象：** 64 ビット版 Windows 11

1. [Python 公式サイト](https://www.python.org/downloads/windows/) から Python 3.13 をインストールします。
2. プロジェクトのフォルダーで次を実行します。

```powershell
py -3.13 journal.py setup
py -3.13 journal.py
```

---

## 🍎 Mac

**対象：** Intel Mac / Apple Silicon（macOS 14 以降を推奨）

1. [Python 公式サイト](https://www.python.org/downloads/macos/) から Python 3.13 をインストールします。
2. ターミナルでプロジェクトのフォルダーに移動し、次を実行します。

```sh
python3.13 journal.py setup
python3.13 journal.py
```

> [!NOTE]
> 証明書のエラーが出たときは、公式 Python に付属する **「Install Certificates.command」** を実行してから、もう一度 setup を実行してください。シェルスクリプトなどの追加作業は不要です。

---

## 🐧 Linux

**推奨：** Ubuntu 24.04（x86-64 / ARM64）

```sh
sudo apt update
sudo apt install python3 python3-venv
python3 journal.py setup --with-system-deps
python3 journal.py
```

`--with-system-deps` を付けると、PDF 用ブラウザーに必要な OS のライブラリを Playwright 経由でインストールします。この途中で sudo のパスワードを求められることがあります。

> [!WARNING]
> **セットアップ全体を sudo で実行しないでください。** 必要な部分だけが自動で sudo を使います。

- Debian などでは、Python 3.12 / 3.13 を別に用意してください。
- Alpine Linux（musl）は対象外です。
- 画面のない環境では `python3 journal.py start --no-browser` で起動できます。ただし、アプリは localhost 専用です。

---

## 📦 自動で準備するもの

セットアップは次の 5 つを順に行います。初回は数分かかります。

| # | 内容 | 置き場所 |
|:-:|---|---|
| 1 | Node.js が無い・古い場合、Node.js 22 系の公式配布を SHA-256 で検証して配置 | `.runtime/node/` |
| 2 | Python の依存ライブラリをインストール | `.venv/` |
| 3 | PDF 用の Chromium を配置 | `.runtime/browsers/` |
| 4 | `npm ci` で JavaScript の依存を揃え、画面とライセンス情報を生成 | `node_modules/` ほか |
| 5 | Chromium が起動することを確認 | ― |

- OS 全体の Node.js や PATH は変更しません。
- 失敗したときは、表示された原因を解消して**同じ setup コマンドをもう一度実行**すれば続きから整います。記事・画像・個人設定は消えません。

> [!IMPORTANT]
> Python を入れ替えたときや、フォルダーを別の OS にコピーしたときは、`.venv`・`node_modules`・`.runtime` は引き継がずにセットアップし直してください（実行中のアプリは先に停止します）。

---

## 🔄 更新

```sh
python3.13 journal.py stop
git pull
python3.13 journal.py setup
python3.13 journal.py
```

コマンド名は OS に合わせて読み替えてください。

| OS | コマンド |
|---|---|
| Windows | `py -3.13` |
| Mac | `python3.13` |
| Ubuntu | `python3` |

---

## ✅ 動作確認の状況

| 環境 | 状況 |
|---|---|
| Windows | セットアップ処理の自動テストを実施済み |
| Mac・Linux | 実機での一式導入は未検証 |
| iPhone / iPad（iOS） | 対象外 |
