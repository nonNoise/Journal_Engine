# ArtifactNoise Engineering Journal

ローカルで動作する技術日誌アプリケーションです。Markdown・画像・添付ファイルを管理し、静的HTMLと日本語PDFを生成できます。記事本文の編集・保存・出力に外部AIサービスは必要ありません。

**MIT License** / Windowsで動作確認済み。

## インストール（Windows）

1. このリポジトリを取得するか、ソースZIPを展開します。
2. Python **3.12以上**とNode.js **22.12以上**をインストールします。
3. `python journal.py setup` を実行します。Python依存、JavaScript依存、PDF用Chromiumを導入し、フロントエンドをビルドします。
4. `python journal.py` で起動します。ブラウザーで <http://127.0.0.1:8765> が開きます。
5. 終了するときは `python journal.py stop` を実行します。

初回導入にはインターネット接続が必要です。通常の編集・画像貼付・HTML/PDF出力はオフラインで動きます。SSH/GitHub送信・公開URL確認は利用者が実行したときだけ通信します。

配布物には記事・画像・個人設定・認証情報・ビルド済みライブラリを含めません。初回起動時の記事一覧は空です。記事テンプレートは本文の見出しだけを持つひな形で、サンプル記事の自動作成はしません。

## Pythonからの実行

```powershell
python journal.py setup          # 初回導入・依存の更新
python journal.py                # 起動（仮想環境を自動使用）
python journal.py start --no-browser  # ブラウザーを開かず起動
python journal.py status         # 起動状態を確認
python journal.py stop           # 停止
python journal.py build          # フロントエンド再ビルド
python journal.py test           # テスト
python journal.py package        # 公開用ソースZIPを作成
```

プロジェクトフォルダーで実行してください。Windowsでは `python` の代わりに `py -3` も使用できます。仮想環境を手動で有効化する必要はありません。セットアップ・起動・停止用のバッチファイルはありません。

操作の入口はPythonに統一しています。Markdown変換とフロントエンドのビルドには内部でNode.jsを使用するため、Node.jsのインストールは引き続き必要です。Node.jsを別途起動しておく必要はありません。

## 主な機能

- Markdown編集、分割プレビュー、検索、自動保存、保存履歴、ゴミ箱・復元。
- クリップボードやドラッグ&ドロップからの画像取込、画像・添付の管理。
- AI回答・実測・仮説・検証予定・失敗・参考資料の分類と、出所・検証状態の記録。
- 数式・Mermaid、静的HTML、日本語PDF、記事一覧ページの出力。
- ロゴ、ヘッダー、説明文、プロフィール、色などの設定。
- SSH/SFTPとGitHubへの記事アップロード。原本用とHTML用は別々の非公開リポジトリへ保存し、個別または両方を送信可能。
- SEO設定、Canonical・Slug、英語概要、JSON-LD、Dataset、画像説明、OGP。
- 公開用Markdown・JSON、サイトマップ、RSS/Atom、引用情報、SEO診断と公開URL確認。

## 最初の記事を書く

1. 「新規記事」でタイトルとテンプレートを選びます。
2. Markdownを入力します。画像はCtrl+Vで貼り付けられます。
3. AI回答を区別したい場合は「AI回答貼付」を使います。自動でAIかどうかを判定する機能ではありません。
4. Ctrl+Sで保存します。通常は変更から5秒後にも自動保存されます。
5. 「画像・添付」で公開する添付だけを「公開対象」にします。
6. 「文書情報・出力設定」「SEO・公開設定」で必要な情報を指定します。
7. HTML/PDFを出力します。公開する記事は状態を「公開」にして再出力し、「アップロード」で対象を確認します。

非公開添付とAIプロンプトは既定で公開成果物から除外します。ただし本文へ直接書いた情報は本文として扱います。GitHubの原本モードには非公開添付やAIプロンプトも含まれます。原本用・HTML用ともPrivateであることを送信前に検査します。

## データと設定

| 場所 | 内容 | Git管理 |
|---|---|---|
| `app/`, `frontend/`, `scripts/` | プログラムのソース | 対象 |
| `app/article_templates/` | 空の本文ひな形 | 対象 |
| `workspace/` | 記事、添付、履歴、ゴミ箱、個人設定、接続先設定 | 除外 |
| `app/static/branding/` | 取り込んだロゴ・プロフィール画像 | 除外 |
| `export/` | HTML/PDF・検索用成果物 | 除外 |
| `reports/`, `test-results/` | 診断・試験の生成物 | 除外 |
| `.venv/`, `node_modules/`, `.runtime/` | インストール済み依存、ブラウザー、ログ | 除外 |
| `app/static/vendor/` | ビルド生成物 | 除外 |
| `config.example.toml` | 配布用の設定例 | 対象 |
| `config.toml` | 任意のローカル設定 | 除外 |

通常は画面の「設定」を使用します。設定ファイルを使う場合は `config.example.toml` を `config.toml` にコピーして編集します。未作成時はプログラムの初期値を使用します。画面から保存した設定は `workspace/settings.json` に入ります。

別PCへの移行では新しいPCで `python journal.py setup` を実行し、必要な `workspace/` と取り込んだブランド画像を移してください。`.venv/` を別PCへコピーして使うことはできません。

このアプリは単一PC・単一プロセスのローカル利用向けです。サーバー本体をインターネットへ公開する運用には対応しません。Web公開するのは生成した静的記事です。ポート使用中などの起動エラーは `.runtime/server.log` を確認してください。

## 開発

```powershell
python journal.py build
python journal.py test
```

Python依存は `requirements.lock.txt`、JavaScript依存は `package-lock.json` に固定しています。新しい環境では先に `python journal.py setup` を実行してください。試験は隔離した作業領域を使用しますが、スクリーンショット等を `test-results/` に生成します。

主な編集箇所:

- 一覧・編集画面: `app/templates/editor.html`, `app/static/css/editor.css`, `frontend/editor.js`
- 公開記事: `app/templates/article.html`, `app/static/css/article.css`
- 記事一覧の出力: `app/templates/catalog.html`, `app/static/css/catalog.css`
- SEO: `app/services/seo/`, `frontend/seo.js`
- アップロード: `app/services/publisher.py`, `app/services/upload_transports.py`, `frontend/publisher.js`

JavaScriptを編集した後は `python journal.py build` が必要です。バックエンドの変更後はアプリを再起動します。

## GitHubでプログラムを公開する

**プログラム本体はPublic、記事原本はPrivate、公開HTMLはさらに別のPrivateリポジトリ**に分けます。[3リポジトリの設定手順](GITHUB_REPOSITORIES.md)を参照してください。

アプリ内の「GitHubアップロード」は記事用です。プログラム自体を公開する場合は、このフォルダーをGitリポジトリとして登録します。`.gitignore` により記事・設定・画像・依存・生成物を除外します。初回コミット前に `git status` と差分を確認してください。

データを含まないソースZIPは、次のコマンドで作れます。

```powershell
python journal.py package
```

`dist/ArtifactNoise_Engineering_Journal-1.0.0-source.zip` に、明示したソースファイルだけを格納します。ZIPの中身をGitHubへ登録する場合も、記事や個人設定を追加する必要はありません。

## ドキュメント・制限

- [開発仕様](SPECIFICATION.md)
- [SEO追加仕様](SEO_SPECIFICATION.md)
- [SEOの操作方法・実装範囲](SEO_IMPLEMENTATION.md)
- [開発時の検証記録](ACCEPTANCE.md) — 記録中の試験画像・記事・PDFは配布物に含めません。

IndexNow通知、検索管理API、対訳ページ管理などは拡張予定です。検索登録・順位・AI検索への採用は保証しません。Linuxでの実機検証は未実施です。詳細は実装範囲の文書を参照してください。

## ライセンス

本プログラムの独自コードは [MIT License](../LICENSE) で公開します。第三者ライブラリはそれぞれのライセンスに従います。

- [JavaScript依存のライセンス一覧](licenses/THIRD_PARTY_LICENSES.md)
- [Python依存のライセンス一覧](licenses/PYTHON_THIRD_PARTY_LICENSES.md)

依存ライセンス原文はインストール・ビルド時に `app/static/vendor/licenses/` へ収集し、公開記事にも同梱します。利用者が作成する記事・画像・添付のライセンスは、このプログラムのMITライセンスとは別です。

## X・Facebookで記事を共有する

記事一覧の各カードの「SNS共有」から、画像プレビューを確認してX・Facebookの投稿画面を開けます。公開記事HTMLと出力した記事一覧にも共有リンクが付きます。

1. 設定で公開先ベースURLを指定します。
2. 必要なら記事の「SEO設定」→「独自OGP画像」で記事内の画像を選択します。未指定ならタイトル入りの1200×630画像を生成します。
3. 記事を公開状態にしてHTMLを出力し、HTMLと画像をサーバーへ送信します。
4. 「SNS共有」から投稿画面を開き、内容を確認して投稿します。

画像カードの表示はSNS側の取得・キャッシュ状況に依存します。画像ファイルを直接添付したい場合は「投稿用画像を保存」から保存し、投稿画面で選択してください。共有ボタンによる画像ファイルの自動添付や自動投稿は行いません。既存の公開ページにも反映するにはHTMLの再出力・再送信が必要です。

## TOPページの配置

送信画面の「記事一覧をTOPページ（index.html）として送信する」を選ぶと、送信先直下の `index.html` に記事一覧の実体を配置します。`catalog/` への転送は行いません。CSS・画像・一覧PDFの参照と、記事のSlugを使ったリンクを送信用に調整します。既存の `catalog/index.html` も引き続き開けます。

リンク先を一緒に送信できるよう、一覧に掲載した記事はすべて送信対象に選んでください。記事URLは変更しません。送信先が `/var/www/public/` なら、TOPはその直下の `index.html` です。

## SSHの差分送信

SSH送信は、サーバー側と内容が同じファイルを省略します。同じサイズのファイルはSHA-256で内容を照合するため、更新日時だけでは判定しません。別ツールで変更したファイルや、サーバーから削除されたファイルも再送対象になります。同じフォルダーの確認を送信中に繰り返さないようにし、通信回数を削減しています。

完了時に「送信した数」と「変更がなく省略した数」を表示します。照合のため既存ファイルを読み取る通信は発生します。既存ファイルを読み取れない場合は、省略せず従来どおり上書きを試みます。

## ZIPによるSSH高速送信

SSH先でPython 3.8以上が使える場合は、自動でZIP一括転送を使います。公開ファイル全体を圧縮して1ファイルで送り、サーバー内でチェックサム・展開パスを検査してから反映します。サーバー内で同じ内容のファイルを省略し、TOPのindex.htmlを最後に更新します。ZIPと展開用の一時フォルダーは正常終了時に削除します。既存の別記事は削除しません。

ZIP送信中は送信済みMB数、続いて展開中の状態を表示します。PythonやSSHコマンド実行が利用できない接続先は従来のSFTP差分送信に戻ります。ZIP方式でも記事ごとの反映は順次行うため、失敗時に途中まで反映される場合は再送してください。サーバーにはZIPと展開ファイル分の空き容量が必要です。

## 公開先ベースURLを変更した場合

公開先ベースURLが設定されている場合、ロゴ・戻るリンク・記事URL・SNS共有・OGP・構造化データ・一覧・サイトマップ・フィードはこのURLを優先します。個別のCanonical URLと戻りURLは、ベースURLが未設定の場合のみ使用します。記事の原本設定は書き換えません。

設定変更後は送信画面で「送信ファイルを確認」をやり直してください。送信対象の出力が旧ベースURLならHTML・既存PDFを再生成し、一覧を含める場合は一覧も再生成します。送信確認後にベースURLを変更した場合は実行を拒否し、再確認を求めます。サイト全体を更新する際は全公開記事と一覧を選択してください。公開サーバーへの反映には送信が必要です。ローカルの出力を先に見る場合は再出力してください。

## Google Analytics（GA4）

「設定」→「Google Analytics（GA4）測定ID・設置コード」にG-で始まる測定ID、またはGoogleからコピーした設置コードを貼り付けます。コードから測定IDだけを保存し、公開HTMLにGoogleタグを生成します。空欄で無効にできます。TOP・一覧・公開記事が対象で、PDF・下書き・localhostでの確認は計測しません。

保存後に全公開記事と一覧を選び、送信ファイルを再確認して送信してください。設定変更を検知して対象の出力を再生成します。実際の計測結果はGoogle AnalyticsやTag Assistantで確認してください。

参考：[Googleタグの設定](https://support.google.com/analytics/answer/17231523)、[測定IDの確認](https://support.google.com/analytics/answer/9539598)。

### Googleタグマネージャー（GTM）

v1.1.1以降は同じ設定欄にGTM-で始まるコンテナIDや設置コードを丸ごと貼り付けられます。IDを抽出してgtm.jsと初期化イベントを生成します。任意のJavaScriptをそのまま実行する方式ではありません。GTM内のタグ設定と公開はGoogleタグマネージャー側で行ってください。Analytics以外の送信先を使うタグは、出力HTMLのCSPによって制限される場合があります。

## 使用ライブラリとライセンスの表示

使用ライブラリ・バージョン・ライセンスを専用の licenses.html に表示します。JavaScriptとPythonのビルド生成済みライセンス資料を読み取り、同梱されているライセンス原文へリンクします。一覧PDFに長いライセンス表は含めません。変更後は一覧を再出力・送信してください。

## 公開ページのフッター

設定画面の「公開ページのフッター」でバナー画像を参照して取り込み、リンク先と画像の説明を設定します。ライセンスリンクの表示・非表示と表示名も設定できます。ライセンスページのリンク先は自動設定されます。公開TOP・記事ページに反映され、PDFにはフッターを表示しません。

設定を保存した後、全公開記事と一覧の送信内容を確認して送信してください。設定が変わった出力は再生成します。初めてこの機能を反映するときは記事と一覧を再出力してください。SSH先がリリース方式の場合はdeploy.shで公開反映します。

生成したTOP・記事ページのヘッダー右上にソフトのバージョンと「最終更新」を表示します。HTML生成日時を日本時間（JST）で記録し、再出力すると更新します。記事本文の編集日時とは別です。

記事ページのヘッダー右上には記事本文の最終保存日時も表示します。バナーは公開出力時に最大234×60pxへ縮小し、WebPに圧縮します。縦横比を保ち、原本は変更しません。
