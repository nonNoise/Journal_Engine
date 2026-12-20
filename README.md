<div align="center">

# 📓 Journal Engine

### 技術の過程を、ローカルに記録する。

**Markdown で書いた実験メモが、そのまま「読ませる技術記事」と「配れる PDF」になる。**<br>
外部サービス不要・API キー不要。あなたの PC の中だけで動く、エンジニアのための技術日誌アプリ。

[![License: MIT](https://img.shields.io/badge/License-MIT-2585dc.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12%20%7C%203.13-3776AB?logo=python&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-22.12%2B-339933?logo=node.js&logoColor=white)
![Platform](https://img.shields.io/badge/Windows%20%7C%20macOS%20%7C%20Linux-local%20app-475569)
![Offline](https://img.shields.io/badge/offline-ready-16a34a)

[**はじめる**](#-3-ステップではじめる) ・ [できること](#-できること) ・ [製作者より](#-製作者より) ・ [ドキュメント](#-ドキュメント) ・ [使い方ガイド](docs/USAGE.md)

<br>

<img src="docs/images/editor.png" alt="Markdown エディタとリアルタイムプレビューの分割表示" width="900">

<sub>左で Markdown を書き、右でグラフ・表・数式を確認。画像は Ctrl+V で貼るだけ。</sub>

</div>

<br>

## 🧭 コンセプト

<p align="center">
  <img src="docs/images/concept.png" alt="ローカル技術日誌 生成・公開システムの全体像：ローカルで執筆・整理し、ローカルで生成し、HTML・PDF・JSON/MD・SEO/GEO・サイト情報を自動生成して、検索エンジン・生成 AI・世界の技術者へ静的 Web で届ける" width="900">
</p>

<p align="center"><b>書く → 生成する → 世界に公開する。</b><br>
執筆から生成までをすべて手元の PC で行い、公開するのは必要な静的ファイルだけ。<br>
人にも、検索エンジンにも、生成 AI にも読みやすい形で技術知見を届けます。</p>

<p align="center"><i>ローカルでつくり、世界に届く — AI-Ready Engineering Journal</i></p>

<br>

## 💡 こんな人のために

| こんな悩み | Journal Engine なら |
|---|---|
| 実験・試作・デバッグの途中経過が、あとで読み返せない | テンプレートから書き始めて、5 秒ごとに自動保存。履歴から復元も |
| 未公開の技術情報をクラウドサービスに預けたくない | 執筆・保存・出力はすべて手元の PC の中だけで完結 |
| 同じ記録を社内向けの PDF にも、公開用の Web ページにもしたい | ボタン 1 つで静的 HTML と日本語 PDF を同時に生成 |
| AI の回答と、自分で実測・検証した事実が混ざってしまう | 「AI 回答」「実測・検証済み」「仮説」などのラベルで明確に区別 |

<br>

## ✨ できること

### ✍️ 書く — 分割プレビューの Markdown エディタ

数式（KaTeX）、Mermaid 図、コードのハイライト、表、画像貼り付けに対応。書いたそばから右側に仕上がりが表示されます。

<p align="center">
  <img src="docs/images/editor-mermaid.png" alt="Mermaid のフローチャートとコードを含む記事の編集画面" width="860">
</p>

### 🗂️ 整理する — 記事一覧・カテゴリ・タグ・検索

実験メモ／ハードウェア／ソフトウェア／日誌のテンプレートを用意。カテゴリ・タグ・日付で絞り込み、記事ごとに HTML と PDF をすぐ開けます。

<p align="center">
  <img src="docs/images/home.png" alt="記事一覧画面" width="860">
</p>

### 🌐 公開する — そのまま置ける静的 HTML

「一括出力」で、公開状態の全記事と記事一覧を静的 HTML に変換。目次付きの記事ページ、スマホ対応、SEO 用のメタデータ（JSON-LD・OGP・サイトマップ・RSS/Atom）まで自動で生成します。サーバーに置けば、そのまま技術ブログになります。

<table>
  <tr>
    <td width="68%"><img src="docs/images/published.png" alt="出力した記事の HTML ページ（PC）"></td>
    <td width="32%"><img src="docs/images/mobile.png" alt="出力した記事の HTML ページ（スマートフォン）"></td>
  </tr>
  <tr>
    <td align="center"><sub>PC 表示（目次サイドバー付き）</sub></td>
    <td align="center"><sub>スマートフォン表示</sub></td>
  </tr>
</table>

### 📄 配る — 日本語 PDF をワンクリック

表紙・目次・章番号・表番号付きの日本語 PDF を生成。報告書として共有したり、印刷して実験ノートに綴じたりできます。

<p align="center">
  <img src="docs/images/pdf-export.png" alt="出力された PDF の 3 ページ" width="900">
</p>

### 🧰 そのほかの機能

| | 機能 | 内容 |
|:-:|---|---|
| 🤖 | **AI 回答の区別** | AI 回答・実測・仮説・検証予定・失敗・参考資料を分類し、出所と検証状態を記録 |
| 🖼️ | **画像・添付の管理** | 原本を保持したまま記事幅に自動フィット。添付ごとに公開／非公開を指定 |
| 🗺️ | **埋め込み** | Google マップ・X のポストは、コードを貼り付けるだけで表示 |
| 🔍 | **SEO 診断** | Slug・英語概要・Dataset・OGP 画像の設定と、公開 URL の確認 |
| ☁️ | **送信とバックアップ** | SSH/SFTP で公開サーバーへ転送、非公開 GitHub へ記事を保存、別 PC へ移行 |
| 🌙 | **ダークモード** | 編集画面とプレビューを暗い配色に切り替え |
| 🔒 | **ローカル完結** | 執筆・保存・出力はオフラインで動作。外部 AI の契約も API キーも不要 |

<br>

## 💬 製作者より

> こんにちは！ ArtifactNoise 合同会社 代表の北神です。
>
> ChatGPT と Codex を駆使して、**技術記事をローカル環境で書き、HTML だけをサーバーに転送する仕組み**を作りました。まだまだ改良の余地はありますが、ひとまず形になりました。

### なぜ作ったのか

**🔐 ログインもデータベースもない、安全な公開の形を提案したかった**<br>
近年、AI によってセキュリティの問題が数多く見つかるようになりました。サーバー上にデータベースを置いてログインして記事を編集するより、**ローカルで編集して SSH でアップロードする**仕組みのほうが安心できる場面もあるはずです。そんな選択肢を提案できたらと思って作りました。

**📣 宣伝も自由に書ける、自分の発信の場がほしかった**<br>
Zenn が好きで記事を書いていましたが、利用規約で宣伝が禁止されています。技術記事には自社の紹介もしっかり織り込みたい（そうでないと、ただ無料で記事を公開するだけになってしまう）。だから、利用規約に縛られずに記事を生成・公開できる仕組みが必要でした。

**🤖 AI の情報と自分の検証を、はっきり分けて書きたかった**<br>
AI 時代の技術記事は、AI の補助情報をもとに書くことが増えています。どこが AI から得た情報なのかが一目で分かるように、「AI 回答」「実測・検証済み」「仮説」などを区別して書ける機能を入れました。

**🌐 AI にも読んでもらえる記事にしたかった**<br>
技術情報は、AI にとっての一次情報になることもあります。そこで、AI 向けの SEO（GEO）として、記事の生成時に構造化データや `llms.txt` などの関連ファイルも出力しています。まだ知見が足りず使い勝手は発展途上ですが、「AI にもこのサイトの記事を参照してほしい」という気持ちを込めています。AI にも宣伝する時代かなぁ、と思っています。

### Zenn で気に入っていた機能も

Zenn のころから気に入っていた**「スクリーンショットをそのまま貼り付けられる機能」**を載せました。ローカルアプリなので、貼り付けた画像はそのまま記事のフォルダーに保存されます。

<p align="center">
  <img src="docs/images/author-editor.png" alt="製作者が実際に Journal Engine で初投稿記事を書いている編集画面" width="860">
  <br><sub>製作者が実際にこのアプリで初投稿の記事を書いているところ</sub>
</p>

> 「ローカルで安全に記録し、人にも AI にも伝わる技術情報を世界へ。」
>
> これからも、記事とこのプロジェクトを少しずつ育てていきます。今後とも何卒よろしくお願いいたします。

📝 原文：[始めましての記事 — ArtifactNoise Engineering Journal](https://kitagami.org/20261206-3f7b36bd89/index.html)（このアプリで書いて公開しています）

<br>

## 🚀 3 ステップではじめる

> **必要なもの：** Python **3.12 または 3.13**<br>
> Node.js は、入っていなければプロジェクト内に自動で用意します。

**1. 取得する**

```powershell
git clone https://github.com/nonNoise/Journal_Engine.git
cd Journal_Engine
```

**2. セットアップする（初回のみ・数分）**

```powershell
python journal.py setup
```

**3. 起動する**

```powershell
python journal.py
```

ブラウザーで <http://127.0.0.1:8765> が開きます。「**＋ 新規記事**」から最初の記録を書いてみてください。終了するときは `python journal.py stop` です。

> [!TIP]
> - **Windows** — `python` の代わりに `py -3` も使えます。
> - **Mac** — `python3.13` を使います。
> - **Ubuntu** — `python3` を使い、`setup --with-system-deps` で PDF 用の OS ライブラリも導入できます。
>
> 詳しくは **[OS 別セットアップ手順](docs/SETUP.md)** を参照してください。

<details>
<summary><b>よく使うコマンド</b></summary>

| コマンド | 内容 |
|---|---|
| `python journal.py` | 起動（仮想環境は自動で選択） |
| `python journal.py start --no-browser` | ブラウザーを開かずに起動 |
| `python journal.py status` | 起動状態・フォルダー・URL を確認 |
| `python journal.py stop` | 停止 |
| `python journal.py setup` | 初回導入・依存ライブラリの更新 |

同じポートを別フォルダーの Journal が使っている場合は、次の空きポートで起動します。実際の URL は `status` で確認できます。

</details>

<details>
<summary><b>GitHub から最新版に更新する</b></summary>

記事を保存してから、次の順に実行します。

```powershell
python journal.py stop
git pull --ff-only
python journal.py
```

起動時に画面のソースを照合し、変更があれば自動で再ビルドします。依存ライブラリが変わった場合は、起動前に `python journal.py setup` を実行してください。記事や個人設定は Git の管理対象外なので、更新で消えることはありません。

</details>

<br>

## 📚 ドキュメント

| ドキュメント | こんなときに |
|---|---|
| 📘 **[使い方ガイド](docs/USAGE.md)** | 記事の書き方から、出力・公開・サイト設定まで |
| 🛠️ [OS 別セットアップ](docs/SETUP.md) | Windows / Mac / Linux への導入、うまくいかないとき |
| 💾 [バックアップと別 PC への移行](docs/PERSONAL_BACKUP.md) | PC を買い替えた、記事を安全に保管したい |
| 🐙 [GitHub の 3 リポジトリ運用](docs/GITHUB_REPOSITORIES.md) | プログラム・記事原本・公開 HTML を分けて管理したい |
| 🔍 [SEO・公開設定](docs/SEO_IMPLEMENTATION.md) | 検索エンジンに見つけてもらいやすくしたい |

開発者向けの仕様書や検証記録は **[ドキュメント一覧](docs/README.md)** にまとめています。

<br>

## 🔐 データはあなたの PC に

アプリ本体はローカル専用です。Web に出るのは、あなたが自分で配置した静的ファイルだけです。

| 保存先 | 内容 | Git 管理 |
|---|---|:-:|
| `workspace/` | 記事・画像・履歴・個人設定 | 対象外 |
| `app/static/branding/` | 取り込んだロゴ・プロフィール画像 | 対象外 |
| `export/` | 生成した HTML・PDF | 対象外 |
| `reports/` | SEO 診断などの結果 | 対象外 |

GitHub を使う場合は、**プログラム（公開）**・**記事原本（非公開）**・**公開用 HTML（別の非公開）** の 3 つに分けて管理します。アプリから GitHub へ送るときは、送信先が非公開リポジトリであることを毎回確認します。→ [設定手順](docs/GITHUB_REPOSITORIES.md)

> [!NOTE]
> 検索順位や AI 検索での採用を保証するものではありません。

<br>

## 🛠️ 開発

```powershell
python journal.py build    # フロントエンドをビルド
python journal.py test     # テストを実行
python journal.py package  # データを含まないソース ZIP を作成
```

```text
app/        バックエンド、画面、スタイル、記事ひな形
frontend/   エディタなどの JavaScript ソース
scripts/    ビルド、起動、配布、任意の評価ツール
tests/      自動テスト
docs/       操作ガイド、仕様、ライセンス一覧
```

`node_modules/`・`.venv/`・`.runtime/`・`app/static/vendor/` はセットアップ時に生成され、GitHub には含めません。編集箇所の目安は [使い方ガイドの「開発」](docs/USAGE.md#-開発) を参照してください。

> [!NOTE]
> 動作検証は現時点で Windows のみです。IndexNow 通知、検索管理 API、対訳ページ管理などは未実装です。

<br>

## 🏢 製作者について

**[ArtifactNoise 合同会社](https://kitagami.org/)** 代表 北神 雄太

ArtifactNoise 合同会社では、さまざまな難しい技術課題に対する技術コンサルティングを行っています。大手のソフトウェア・システム・製造業・インフラ企業などの開発領域で、技術支援を担当してきました。技術的な支援をご検討中の企業さまがいらっしゃいましたら、ぜひご紹介いただけますと幸いです。

📮 kitagami(at)artifactnoise.com

<br>

## 📜 ライセンス

独自コードは [MIT License](LICENSE) です。記事・画像・添付の権利や利用条件は、プログラムのライセンスとは別に管理してください。

第三者ライブラリはそれぞれのライセンスに従います（[JavaScript 依存](docs/licenses/THIRD_PARTY_LICENSES.md) / [Python 依存](docs/licenses/PYTHON_THIRD_PARTY_LICENSES.md)）。ライセンス原文はビルド時に収集し、公開記事にも同梱します。
