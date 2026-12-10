# 初回セットアップ（Windows / Linux / Mac）

Python 3.12 または 3.13 を用意し、GitHubから取得したプロジェクトのフォルダーで実行します。Gitがなくても「Code → Download ZIP」で取得・展開できます。Python自体のインストールと、初回ダウンロード用のインターネット接続は必要です。

## Windows

64ビット版Windows 11を対象とします。[Python公式](https://www.python.org/downloads/windows/)からPython 3.13をインストールしてください。

```powershell
py -3.13 journal.py setup
py -3.13 journal.py
```

## Mac

Intel Mac / Apple Siliconに対応するセットアップです。macOS 14以降を推奨します。[Python公式](https://www.python.org/downloads/macos/)のPython 3.13をインストールし、ターミナルで実行してください。

```sh
python3.13 journal.py setup
python3.13 journal.py
```

証明書エラーが出る場合、公式Pythonに付属する「Install Certificates.command」で証明書を設定し、再実行します。プロジェクトのセットアップにシェルスクリプトは不要です。

## Linux

Ubuntu 24.04（x86-64 / ARM64）を推奨します。Ubuntuの例:

```sh
sudo apt update
sudo apt install python3 python3-venv
python3 journal.py setup --with-system-deps
python3 journal.py
```

`--with-system-deps` はPlaywright経由でPDF用ブラウザーのOSライブラリをインストールします。この工程でsudoのパスワードを求められることがあります。セットアップ全体をsudoで実行しないでください。Debianなどでは別途Python 3.12/3.13を用意してください。Alpine Linux（musl）は対象外です。GUIなしの環境では `python3 journal.py --no-browser` が使えますが、アプリはlocalhost専用です。

## 自動で準備するもの

1. Node.jsが見つからない／必要なバージョンに満たない場合、Node.js 22系の公式配布をSHA-256検証して `.runtime/node/` に配置。
2. `.venv/` にPython依存ライブラリをインストール。
3. `.runtime/browsers/` にPDF用Chromiumを配置。
4. `npm ci` で依存を揃え、画面・ライセンス情報を生成。
5. Chromiumが起動することを確認。

OS全体のNode.jsやPATHは変更しません。ローカルNode.jsは `journal.py` から起動したアプリに引き継がれます。初回は数分かかります。失敗時は表示された原因を解消して同じsetupコマンドを再実行できます。記事、画像、個人設定は消しません。Pythonを入れ替えたり別OSにフォルダーをコピーした場合、`.venv`、`node_modules`、`.runtime` は引き継がず再セットアップしてください（実行中のアプリは先に停止）。

## 更新

```sh
python3.13 journal.py stop
git pull
python3.13 journal.py setup
python3.13 journal.py
```

Windowsでは `python3.13` を `py -3.13`、Ubuntuでは `python3` に読み替えてください。

Windows上でセットアップ処理の自動テストを実施しています。Mac・Linuxの実機での一式導入は未検証です。iPhone/iPad（iOS）はこのローカルアプリの対象外です。
