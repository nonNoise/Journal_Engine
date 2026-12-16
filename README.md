# Journal Engine

**技術の過程を、ローカルに記録する。**

Journal Engine（ArtifactNoise Engineering Journal）は、Markdownで技術日誌を書き、画像・実験データと一緒に管理できるローカルアプリケーションです。記録した記事を、単独で閲覧できる静的HTMLや日本語PDFとして出力できます。

MIT License · Python 3.12 / 3.13 · Windows / Linux / Mac向けセットアップ

## できること

- **書く・残す** — Markdown編集、分割プレビュー、画像貼付、自動保存、履歴からの復元。
- **技術情報を整理する** — 数式、Mermaid、添付データ、AI回答と実測・仮説・検証状態の区別。
- **配布する** — 記事と記事一覧のHTML/PDF出力、ロゴ・プロフィールの設定。
- **発見されやすくする** — SEO設定、JSON-LD、OGP、サイトマップ、RSS/Atom、公開Markdown・JSON。
- **保管・公開先へ送る** — 非公開GitHubへの記事保存、SSH/SFTPでの静的ファイル転送。

通常の執筆・保存・出力はオフラインで動きます。外部AIサービスの契約やAPIキーは必要ありません。

## はじめる

Python **3.12または3.13**をインストールし、取得したプロジェクトフォルダーで実行してください。Node.jsは未導入なら自動でプロジェクト内に用意します。

```powershell
python journal.py setup
python journal.py
```

Macでは `python3.13`、Ubuntuでは `python3` を使用してください。Linuxでは `setup --with-system-deps` でPDFに必要なOSライブラリも導入できます。詳しくは **[OS別セットアップ手順](docs/SETUP.md)** を参照してください。

初回セットアップでは依存ライブラリとPDF生成用Chromiumをダウンロードします。完了後、起動するとブラウザーで [http://127.0.0.1:8765](http://127.0.0.1:8765) が開きます。

別フォルダーの Journal が同じポートを使っている場合は、次の空きポートで起動します。設定値は変わりません。起動時の表示または `python journal.py status` でフォルダーと実際のURLを確認できます。

### GitHub からの更新

記事を保存し、更新したいフォルダーで次の順に実行してください。

```powershell
python journal.py stop
git pull --ff-only
python journal.py
```

起動時に画面のソースと生成済みの JavaScript を照合し、変更があれば再ビルドします。依存ライブラリが変わった場合は起動前に `python journal.py setup` を実行してください。新規クローンには個人の記事や設定は含まれません。

終了するには:

```powershell
python journal.py stop
```

Windowsでは `python` の代わりに `py -3` も使用できます。仮想環境は自動で選択されます。操作の入口はPythonですが、Markdown変換・ビルドには内部でNode.jsを使用します。

記事一覧は空の状態から始まります。「新規記事」で記事を作成し、画像を貼り付けながら記録してください。詳しい操作は [使い方](docs/USAGE.md) にまとめています。

## 本文画像のサイズ

貼り付けた画像は原本を保持し、プレビューと公開HTMLでは記事幅と画面の高さの80％に収まるよう中央に表示します。幅120〜479pxの画像は最大1.25倍、拡大後の幅480pxまでに抑えます。PDFは高さ210mmまでです。幅を指定したい場合は `![説明](img/photo.png =320x)` のように書くと、記事幅を上限に指定幅を優先します。

## Google マップを埋め込む

Google マップの「共有」→「地図を埋め込む」→「HTML をコピー」で取得した `<iframe ...></iframe>` を Markdown 本文の新しい行に貼り付けます。コードブロックで囲むとコード例として表示します。

プレビューと公開 HTML では Google に接続し、記事幅に合わせて地図を表示します。地図の高さは 200〜1000 px です。PDF では地図を読み込まず、取得できた検索語や中心座標に基づくリンク、または HTML 版への案内を表示します。公開済みのページには「一括出力」後に反映してください。

## X のポストを埋め込む

X の「ポストを埋め込む」で取得した `<blockquote class="twitter-tweet" ...>` から始まるコードを、Markdown 本文の新しい行にそのまま貼り付けます。末尾の `<script>` も一緒に貼れます。コードブロックで囲むと文字として表示します。

プレビューと公開 HTML は表示時に X に接続します。貼り付けたスクリプトは実行せず、投稿リンクを確認して公式ウィジェットを読み込みます。外部通信できない場合と PDF では貼り付け時の引用文とリンクを表示します。既存の公開記事は一括出力で更新してください。

## 記事テンプレート

個人用のひな形は `workspace/templates/` 直下に UTF-8 の Markdown ファイル（例 `実験メモ.md`）として保存します。初回起動時にフォルダーを作成します。起動時と「＋ 新規記事」を開くたびに読み込み、ファイル名が「実験メモ（個人用）」として選択肢に加わります。既存記事には影響しません。

標準のひな形は `app/article_templates/`、画面や公開ページの HTML は `app/templates/` にあります。個人用のひな形は公開Gitの管理対象外です。復元用ZIPにも含まれないため、別PCへはフォルダーをコピーしてください。

## データの扱い

記事・画像・履歴・個人設定は `workspace/`、取り込んだロゴ等は `app/static/branding/`、生成した記事は `export/`、診断結果は `reports/` に保存します。これらはGitの管理対象外です。

GitHubを使う場合は、プログラムと記事を分けて管理します。

| 内容 | 保存先 |
|---|---|
| プログラムのソース | 公開リポジトリ |
| 記事原本・画像・添付 | 非公開リポジトリ |
| HTML/PDFなどの公開用成果物 | 原本とは別の非公開リポジトリ |

アプリ内のGitHub送信は記事用です。送信前に非公開リポジトリであることを確認します。原本には非公開添付やAIプロンプトも含まれるため、送信対象を確認してください。[GitHubの設定手順](docs/GITHUB_REPOSITORIES.md)

アプリ本体はローカル専用です。Webへ公開する場合は生成した静的ファイルを配置してください。検索順位やAI検索での採用を保証するものではありません。

## 別のPCにサイトを移行する

1. 移行元で「一括アップロード」→「GitHub」→「復元用バックアップ」を選び、記事用の非公開リポジトリへ送信します。設定だけを移行する場合もZIPには下書き、添付、履歴、接続先情報が含まれます。
2. 移行先でセットアップ後、GitHubに接続できるSSH鍵を用意し、「インポート」に同じSSH URLとブランチを入力します。
3. 「記事＋サイト設定」または「サイト設定のみ」を選択し、内容と上書き対象を確認して反映します。以前の `journal-backup/snapshot.zip` も使用できます。記事だけを送信した `source/articles` にはサイト設定がありません。
4. 公開先URLやアクセス解析ID、送信先は移行先の値が残ります。確認後に「一括出力」でHTMLとPDFを再生成します。

サイト設定にはロゴ、著者、見出し、配色、プロフィールと画像・リンク、フッターのバナー・リンクとライセンス表示を含みます。ブラウザーからの移行では編集履歴、接続設定、ポート、ショートカットは変更しません。

## 一括出力と一括アップロード

「一括出力」で、公開状態の全記事と記事一覧をHTML・PDFで毎回生成します。検索や絞り込みには影響されません。下書きは公開用出力から除外します。出力完了後は「一括アップロードへ」から送信できます。記事データ・復元用バックアップの送信には下書きも含まれます。

## ブラウザーから送信先を設定

「一括アップロード」で、送信する内容（生成物／全記事データ／復元用バックアップ）と送信方法（SSH／GitHub）を選べます。生成物用と記事データ用の接続先を分けて保存できます。GitHubへの送信は既存SSH鍵（トークン不要）またはHTTPS APIを選べます。一般サーバーへ送る場合、原稿のSSH保存先にはWeb公開領域の外を指定してください。[設定とバックアップの手順](docs/PERSONAL_BACKUP.md)

## 別のPCへの移行

自分のフォークにあるプログラムと、別の非公開GitHubに保存した原稿・設定を組み合わせて復元できます。

```sh
# 元のPC（Journal停止後）
python journal.py backup --repo YOUR_NAME/journal-private

# 新しいPC（フォーク取得後）
python journal.py setup
python journal.py restore --repo YOUR_NAME/journal-private
python journal.py
```

原稿・画像・履歴・設定・使用中のロゴが対象です。認証用パスワード・トークン・秘密鍵は移行先で再設定します。[バックアップと復元の手順](docs/PERSONAL_BACKUP.md)

## 開発

```powershell
python journal.py build    # フロントエンドをビルド
python journal.py test     # テスト
python journal.py status   # 起動状態を確認
python journal.py package  # データを含まないソースZIPを作成
```

```text
app/        バックエンド、画面、スタイル、記事ひな形
frontend/   エディタなどのJavaScriptソース
scripts/    ビルド、起動、配布、任意の評価ツール
tests/      自動テスト
docs/       操作ガイド、仕様、ライセンス一覧
```

`node_modules/`、`.venv/`、`.runtime/`、`app/static/vendor/` はセットアップ時に生成され、GitHubには含めません。通常の開発ではインストール済みの依存を残して利用します。

- [SEO・公開設定](docs/SEO_IMPLEMENTATION.md)
- [開発仕様](docs/SPECIFICATION.md)
- [SEO追加仕様](docs/SEO_SPECIFICATION.md)
- [検証記録](docs/ACCEPTANCE.md)

現時点ではWindowsで検証しています。IndexNow通知、検索管理API、対訳ページ管理などは未実装です。

## ライセンス

独自コードは [MIT License](LICENSE) です。記事・画像・添付の権利や利用条件は、プログラムのライセンスとは別に管理してください。

第三者ライブラリはそれぞれのライセンスに従います。[JavaScript依存](docs/licenses/THIRD_PARTY_LICENSES.md) / [Python依存](docs/licenses/PYTHON_THIRD_PARTY_LICENSES.md)。ライセンス原文はビルド時に収集し、公開記事にも同梱します。
