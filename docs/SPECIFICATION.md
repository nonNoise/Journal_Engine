# 📐 開発仕様書

[← README](../README.md) ・ [ドキュメント一覧](README.md)

**ArtifactNoise Engineering Journal — ローカル技術日誌システム開発仕様書**（Version 1.0）

> [!NOTE]
> 開発当初の要求仕様です。現在の操作方法は [使い方ガイド](USAGE.md)、実装の範囲は [検証記録](ACCEPTANCE.md) を参照してください。

## 1. 開発目的

技術開発、実験、計測、電子回路設計、機械設計、ソフトウェア開発、研究活動などの記録を効率的に作成・管理・公開するためのローカルWebアプリケーションを開発する。

Zennの操作性、Markdown記法、記事デザインを参考とし、日常的な技術日誌を気軽に作成できることを重視する。

作成した記事はMarkdownを原本として保存し、Web公開用HTMLおよび正式な技術文書形式のPDFに変換可能とする。

生成AIによる回答、生成コード、技術者自身の考察、実測結果、検証済み情報を明確に区別する機能を搭載する。

## 2. 基本設計方針

- Pythonをメインバックエンドとする。
- WebブラウザをGUIとして使用する。
- Windows 11を主要動作環境とする。
- Linuxにも対応可能な構成とする。
- ChromeおよびMicrosoft Edgeに対応する。
- Zenn風の操作性とデザインを採用する。
- インターネット接続なしで動作する。
- ユーザー登録を必要としない。
- データベースを原則使用しない。
- Markdown、JSON、画像、添付ファイルでデータを管理する。
- 特定のクラウドサービスへ依存しない。
- 外部ライブラリを積極的に活用する。
- 保守性、可搬性、長期運用を優先する。
- 各機能を独立したモジュールとして実装する。
- 過剰な機能や装飾を避ける。

## 3. 推奨技術構成

| 用途 | 推奨技術 |
| --- | --- |
| Python | Python 3.12以上 |
| Web API | FastAPI |
| Webサーバー | Uvicorn |
| エディタ | CodeMirror 6 |
| GUI | HTML / CSS / JavaScript |
| UIライブラリ | Bootstrap 5 |
| アイコン | Bootstrap IconsまたはLucide |
| 画面分割 | Split.js |
| Markdown変換 | zenn-markdown-html |
| 本文CSS | zenn-content-css |
| 数式 | KaTeX |
| 技術図表 | Mermaid |
| HTMLテンプレート | Jinja2 |
| PDF生成 | Playwright / Chromium |
| ページ組版補助 | Paged.js（必要に応じて） |
| 画像処理 | Pillow |
| ファイル管理 | pathlib |
| 設定 | TOML / JSON |
| テスト | pytest / Playwright |

Zenn公式リポジトリ：

https://github.com/zenn-dev/zenn-editor

Zenn Markdown記法：

https://zenn.dev/zenn/articles/markdown-guide

Zenn公式ライブラリを可能な限り活用する。

必要に応じてNode.jsの併用を許容する。ただし、通常使用時にユーザーがPythonやNode.jsを個別に起動する必要がない構成とする。

可能であればJavaScriptライブラリは事前にバンドルし、通常利用時の依存環境を減らす。

ライブラリのバージョンを固定し、ライセンス情報を管理すること。

## 4. システム構成

``` text
Web Browser
    |
    | HTTP / REST API
    |
Python / FastAPI
    |
    +-- Article Manager
    +-- Image Manager
    +-- Attachment Manager
    +-- Markdown Renderer
    |      +-- Zenn Renderer
    |      +-- Custom Markdown Extension
    |
    +-- HTML Exporter
    +-- PDF Exporter
    +-- Backup Manager
    +-- Publisher
    |
Local File System
    |
    +-- Markdown
    +-- JSON
    +-- Images
    +-- Attachments
    +-- HTML
    +-- PDF
```

各機能を疎結合にする。

Markdownの変換処理は、プレビュー、HTML出力、PDF出力で共通化する。

## 5. UIデザイン

Zenn風のシンプルなライトモードを標準とする。

- 淡い青灰色の背景
- 白色の記事編集領域
- 青色を基本アクセントカラーとする
- 適度な余白
- 読みやすい日本語フォント
- シンプルなアイコン
- 過度なアニメーションを使用しない

ダークモードにも対応する。

Zennのロゴやサービス名を自作システムのブランドとして使用しない。

法人名、ロゴ、アクセントカラーは設定ファイルで変更可能とする。

## 6. 画面構成

### 6.1 記事一覧画面

- 新規記事作成
- 記事タイトル
- アイキャッチ絵文字
- 作成日
- 更新日
- カテゴリ
- タグ
- 下書き・公開状態
- HTML・PDF生成状態
- 記事検索
- 日付フィルター
- タグフィルター
- カテゴリフィルター
- 記事の複製
- 記事フォルダを開く

削除時には確認を行い、可能であればゴミ箱へ移動する。

### 6.2 記事編集画面

画面上部に以下を配置する。

- 記事一覧へ戻る
- 記事タイトル
- アイキャッチ絵文字
- タグ
- 保存状態
- 保存ボタン
- HTML出力
- PDF出力
- 一括出力
- 設定

エディタは以下の3モードを切り替え可能とする。

1. Markdown編集
2. プレビュー
3. 左右分割表示

左右分割時には表示領域の幅を変更可能とする。

必要に応じて記事一覧や目次をサイドバーとして表示できること。

## 7. Markdownエディタ

CodeMirror 6を基本として使用する。

以下の機能を実装する。

- 日本語IME対応
- Markdownシンタックスハイライト
- 行番号表示
- Undo / Redo
- 検索・置換
- 自動インデント
- コードブロック入力補助
- Markdown記法の入力補助
- 画像貼り付け
- ファイルのドラッグアンドドロップ
- AI回答貼り付け
- 選択範囲のAIコンテンツ化
- 全画面編集
- 自動保存

ショートカットキーを用意する。

| 操作 | キー |
| --- | --- |
| 保存 | Ctrl+S |
| 貼り付け | Ctrl+V |
| AI回答貼り付け | Ctrl+Shift+V |
| Undo | Ctrl+Z |
| 検索 | Ctrl+F |
| プレビュー切り替え | 設定可能 |

AI回答貼り付けのショートカットは、ブラウザや既存エディタ機能との競合を考慮して変更可能とする。

## 8. Zenn Markdown互換性

標準Markdownに加えて、以下のZenn独自記法に対応する。

- メッセージ
- 警告メッセージ
- 折りたたみ
- ファイル名付きコードブロック
- 画像サイズ指定
- 画像キャプション
- 脚注
- 数式
- Mermaid
- テーブル
- チェックリスト

例：

``` markdown
:::message
補足情報を記述する。
:::

:::message alert
注意事項を記述する。
:::

![計測結果](img/result.png =500x)
*図1. 計測結果*
```

外部サービスの埋め込み機能は初期実装では必須としない。

Zenn公式Markdownとの互換範囲および非対応記法をREADMEに明記する。

## 9. 生成AIコンテンツ識別機能

### 9.1 目的

生成AIによる回答や推論と、技術者自身による記述や実測結果を明確に区別する。

生成AIを使用した情報の出所および検証状態を記事内で明示する。

### 9.2 AI回答用Markdown記法

``` markdown
:::ai ChatGPT
生成AIによる回答を記述する。
画像、表、コード、数式も記述可能とする。
:::
```

表示仕様：

- 淡い紫色の背景
- 紫色の枠
- Sparklesアイコン
- 「生成AIによる回答」の文字ラベル
- AIサービス名
- 検証状態

色だけでなく、文字ラベルとアイコンでも識別できるようにする。

### 9.3 AI生成コード

以下の簡易記法に対応する。

```` markdown
```ai
生成AIによる回答
```
````

また、プログラミング言語を指定する場合は以下のような記法をサポートする。

```` markdown
```python:ai
def torque(mass, radius):
    return mass * 9.80665 * radius
```
````

ただし、Zennのファイル名指定記法との衝突を考慮する。

正式な推奨記法はAIコンテナ内に通常のコードブロックを配置する形式とする。

```` markdown
:::ai ChatGPT
```python:torque.py
def torque(mass, radius):
    return mass * 9.80665 * radius
```
:::
````

AI生成コードでも通常のシンタックスハイライトを維持する。

### 9.4 AI回答貼り付け機能

ツールバーに「AI回答貼付」ボタンを配置する。

クリップボードから取得したMarkdownテキストを、自動的にAIコンテナで囲んで挿入する。

選択済み文章をAIコンテナで囲む機能も実装する。

通常のCtrl+VはAIコンテナ化しない。

生成AIによる文章かどうかを自動推定せず、ユーザーの指定により分類する。

### 9.5 AIコンテンツの属性

以下を任意で保存可能とする。

- AIサービス名
- モデル名
- 回答取得日時
- 質問・プロンプト
- 参照URL
- 検証状態
- 検証日
- 検証内容

検証状態：

- 未検証
- 一部検証済み
- 検証済み
- 誤り確認済み

AIコンテンツの初期状態は未検証とする。

検証済みに変更しても、AI由来であることを示すラベルは維持する。

プロンプトや参照URL等は公開時に含めるかどうかを設定可能とする。

属性は記事の原本に紐づけて保存し、外部サービスへ依存しないこと。

## 10. 技術情報分類機能

以下の独自Markdownコンテナを実装する。

| 記法 | 分類 | 色 | アイコン |
| --- | --- | --- | --- |
| :::ai | 生成AI回答 | 紫 | Sparkles |
| :::verified | 実測・検証済み | 緑 | ShieldCheck |
| :::hypothesis | 仮説・考察 | 青 | Lightbulb |
| :::todo | 検証予定 | 黄 | Flask |
| :::failure | 不具合・失敗 | 赤 | CircleX |
| :::reference | 一次情報・参考資料 | 灰 | BookOpen |

使用例：

``` markdown
:::verified
実機にてDC同期動作を確認した。
:::

:::hypothesis
温度変化がジッタに影響している可能性がある。
:::

:::todo
負荷を変更して再計測する。
:::

:::failure
通信周期100usでは通信エラーが発生した。
:::

:::reference
メーカーのデータシートを参照。
:::
```

各コンテナの内部には通常のMarkdownを記述できること。

コンテナを入れ子にする場合は、コロンの個数などを利用して開始・終了を明確に判別できる仕様とする。

コードブロック内の文字列を誤ってコンテナとして変換しないこと。

独自記法はZenn公式ライブラリとは分離した拡張モジュールとして実装する。

Zenn公式ライブラリの直接改変は可能な限り避ける。

## 11. クリップボード画像貼り付け

本アプリケーションの最重要機能の一つとする。

以下の操作に対応する。

- Win+Shift+Sによるスクリーンショット
- PrintScreen
- Alt+PrintScreen
- ブラウザからの画像コピー
- ペイント等からの画像コピー
- Excel等からの画像コピー
- 画像ファイルのドラッグアンドドロップ

クリップボードにブラウザで取得可能な画像データが含まれている場合に対応する。

処理手順：

1. ブラウザのpasteイベントを検出する。
2. ClipboardEventから画像データを取得する。
3. FastAPIへmultipart/form-data形式で送信する。
4. 現在の記事のimgフォルダに保存する。
5. 保存先の相対パスを取得する。
6. CodeMirrorの貼り付け位置へ画像リンクを挿入する。
7. プレビューを更新する。

挿入例：

``` markdown
![](img/20261205_142530_a81f.png)
```

必須条件：

- 画像保存ダイアログを表示しない。
- ファイル名入力を要求しない。
- ファイル名は日時と一意識別子から生成する。
- スクリーンショットはPNGを標準とする。
- 原則として画像を縮小・非可逆圧縮しない。
- 画像をBase64としてMarkdownに埋め込まない。
- PC固有の絶対パスを使用しない。
- 画像保存失敗時にリンクを挿入しない。
- 記事切り替え時の誤挿入を防止する。
- PNG、JPEG、WebPに対応する。
- 通常のテキスト貼り付けを妨げない。
- 画像の実データとファイルサイズを検証する。
- 追加のブラウザ拡張機能を必要としない。

## 12. 画像管理

記事単位の画像管理機能を実装する。

- サムネイル表示
- ファイル名表示
- 画像サイズ表示
- ファイル容量表示
- 原寸表示
- 表示サイズ変更
- キャプション編集
- 画像リンクのコピー
- 画像の差し替え
- SHA-256による重複検出
- 未使用画像の検出
- 画像削除

表示サイズを変更しても原本画像は維持する。

使用中の画像を削除する際には警告する。

未使用画像を自動削除しない。

## 13. 添付ファイル管理

記事単位で以下のファイルを保存可能とする。

- CSV
- JSON
- TXT
- LOG
- PDF
- ZIP
- C / C++ / Python等のソースコード
- STEP
- CADデータ
- その他の計測データ

attachmentsフォルダへ保存する。

Markdownに相対リンクを挿入できること。

``` markdown
[計測データ](attachments/result.csv)
[ソースコード](attachments/motor_test.c)
[3Dモデル](attachments/motor.step)
```

添付ファイルをアプリケーション側で自動実行しない。

## 14. 記事データ構成

データベースを使用せず、記事単位のフォルダで管理する。

``` text
workspace/
  articles/
    20261205-motor-test/
      article.md
      metadata.json
      img/
        001.png
        002.png
      attachments/
        result.csv
        motor_test.c

    20261206-ethercat-test/
      article.md
      metadata.json
      img/
      attachments/

  backups/
```

article.mdを記事本文の原本とする。

画像や添付ファイルは記事フォルダ内の相対パスで参照する。

文字コードはUTF-8とする。

記事フォルダを別PCにコピーするだけで移行できること。

## 15. 記事メタデータ

metadata.jsonの例：

``` json
{
  "schema_version": 1,
  "id": "20261205-motor-test",
  "title": "モーター特性試験",
  "emoji": "⚙️",
  "author": "ArtifactNoise",
  "created_at": "2026-12-05T10:00:00+09:00",
  "updated_at": "2026-12-05T15:00:00+09:00",
  "category": "Motor",
  "tags": [
    "EtherCAT",
    "Measurement"
  ],
  "status": "draft",
  "document_number": "AN-20261205-001",
  "revision": "1.0",
  "html_template": "zenn",
  "pdf_template": "technical-report"
}
```

記事IDは一意とする。

記事タイトルを変更しても記事IDおよび公開URLは原則変更しない。

## 16. リアルタイムプレビュー

Markdown編集内容を自動的にプレビューへ反映する。

- 入力停止後300～500ms程度で更新
- 日本語IME入力を妨げない
- エディタとプレビューのスクロール同期
- 画像表示
- 表表示
- コードハイライト
- 数式表示
- Mermaid表示
- Zenn独自記法
- AI識別コンテナ
- 技術情報分類コンテナ

公開HTMLとプレビューでは共通のMarkdown変換処理および本文CSSを使用する。

## 17. HTML出力

記事ごとに静的HTMLを生成する。

公開HTMLはZenn風のデザインとする。

- 法人名
- ロゴ
- アイキャッチ絵文字
- 記事タイトル
- 作成日
- 更新日
- 著者名
- タグ
- カテゴリ
- Markdown本文
- 自動生成目次
- PDFダウンロードリンク
- 既存記事一覧サイトへの戻りリンク

PCでは記事の右側に目次を表示する。

スマートフォンではレスポンシブ表示とする。

生成AIコンテンツおよび技術情報分類のデザインを維持する。

公開HTMLの閲覧にPythonやNode.jsを必要としない。

JavaScript、CSS、フォント等は必要に応じてローカルファイルとして出力する。

外部CDNへの依存を避ける。

画像および添付ファイルは相対パスで参照する。

SNS機能、コメント機能、いいね機能、フォロー機能は実装しない。

## 18. PDF出力

PDFはブラウザ画面をそのまま印刷するのではなく、正式な技術ドキュメントとして生成する。

PlaywrightとChromiumを基本として使用する。

必要に応じてPaged.js等を使用する。

以下のテンプレートを用意する。

### 技術日誌

- シンプルな文書
- 日付
- タイトル
- 本文
- ページ番号

### 技術報告書

- 法人名
- ロゴ
- 文書番号
- Revision
- 作成日
- 更新日
- 著者名
- 目次
- 見出し番号
- 図番号
- 表番号
- ページ番号
- ヘッダー
- フッター
- 任意の表紙

### 論文・研究資料風

- タイトル
- 著者
- 所属
- 概要
- 本文
- 図表
- 参考資料
- ページ番号

### 共通仕様

- A4縦を標準とする。
- A4横にも対応可能とする。
- 表紙の有無を選択可能とする。
- 日本語の文字化けを防止する。
- 日本語フォントを適切に埋め込む。
- PDF内の文字を検索・コピー可能とする。
- 画像やグラフの鮮明さを維持する。
- 表のヘッダーを複数ページで繰り返す。
- 長いコードがページ幅からはみ出さないようにする。
- 画像、表、見出しの不自然な改ページを防ぐ。
- 折りたたみコンテンツは展開する。
- 数式とMermaidを表示する。
- AI回答および技術情報分類の識別表示を維持する。
- 白黒印刷でも文字ラベルと枠によって分類を識別できること。
- 長いAIコンテナが複数ページに分かれても本文を欠落させないこと。
- PDF生成前に画像、フォント、数式、図表の描画完了を確認する。
- PDF単体で別PCに移動して閲覧可能とする。
- Microsoft Officeを必要としない。

印刷専用CSSとPDF専用HTMLテンプレートを用意する。

## 19. 公開ファイル構成

原本と公開ファイルを分離する。

``` text
export/
  articles.json

  20261205-motor-test/
    index.html
    article.pdf
    img/
      001.png
      002.png
    attachments/
      result.csv
      motor_test.c
    assets/
      article.css
      article.js
```

記事フォルダをそのままWebサーバーにアップロードすれば閲覧可能とする。

CSSやJavaScriptをHTMLへ埋め込む構成も許容する。

公開フォルダに以下を含めないこと。

- バックアップ
- 編集履歴
- 内部設定
- 認証情報
- 非公開添付ファイル
- 非公開のAIプロンプト

出力前に公開対象ファイルを確認可能とする。

原則として記事内から参照される画像や公開指定された添付ファイルのみ出力する。

HTMLとPDFを一括出力する場合は、同一の記事リビジョンから生成する。

出力失敗時には以前の正常な公開データを破壊しない。

## 20. 既存統合リンクサイトとの連携

記事を集約する統合リンクサイトは別システムとして存在する。

本アプリケーションは統合リンクサイトの生成・編集を行わない。

連携用のarticles.jsonを生成する。

``` json
[
  {
    "id": "20261205-motor-test",
    "title": "モーター特性試験",
    "date": "2026-12-05",
    "emoji": "⚙️",
    "category": "Motor",
    "tags": [
      "EtherCAT",
      "Measurement"
    ],
    "html": "20261205-motor-test/index.html",
    "pdf": "20261205-motor-test/article.pdf"
  }
]
```

HTMLリンクをクリップボードへコピーする機能も実装する。

公開先のベースURLと記事一覧への戻りURLは設定可能とする。

## 21. サーバーアップロード

初期バージョンでは公開フォルダを生成し、既存FTPまたはSFTPクライアントで手動アップロードする方式とする。

将来的に以下を追加可能な構成とする。

- SFTPアップロード
- FTPSアップロード
- 差分アップロード
- 複数サーバー対応
- 公開ログ
- 公開URL生成

Publisherモジュールを独立させる。

自動公開を実装する際には、公開前にユーザー確認を行う。

## 22. 自動保存・バックアップ

- 自動保存間隔は初期値5秒とする。
- Ctrl+Sによる即時保存
- 保存済み・未保存の表示
- 保存失敗の通知
- 記事切り替え時の保存確認
- 異常終了後の復元
- 更新履歴の保存
- 記事単位のバックアップ
- バックアップからの復元
- 複数ブラウザタブによる編集競合の検出

ファイル保存には一時ファイルとアトミックな置換を使用する。

Gitによるバージョン管理を妨げない構成とする。

## 23. 記事テンプレート

以下のテンプレートを用意する。

### 技術日誌

``` markdown
## 概要

## 実施内容

## 結果

## 考察

## 次回予定

## 参考資料
```

### 実験・計測記録

``` markdown
## 実験目的

## 使用機材

## 試験条件

## 試験方法

## 計測結果

## 実測・検証内容

## 考察

## 課題

## 参考資料
```

### ハードウェア開発

``` markdown
## 開発目的

## 要求仕様

## 部品構成

## 回路設計

## 基板設計

## 試作結果

## 動作確認

## 不具合

## 改善内容
```

### ソフトウェア開発

``` markdown
## 開発目的

## 開発環境

## システム構成

## 実装内容

## ソースコード

## 動作確認

## 不具合

## 今後の課題
```

テンプレートはMarkdownファイルとして管理し、ユーザーによる追加・変更を可能にする。

## 24. API構成

| Method | Endpoint | 機能 |
| --- | --- | --- |
| GET | /api/articles | 記事一覧 |
| POST | /api/articles | 記事作成 |
| GET | /api/articles/{id} | 記事取得 |
| PUT | /api/articles/{id} | 記事保存 |
| DELETE | /api/articles/{id} | 記事削除 |
| POST | /api/articles/{id}/images | 画像保存 |
| GET | /api/articles/{id}/images | 画像一覧 |
| POST | /api/articles/{id}/attachments | 添付保存 |
| POST | /api/articles/{id}/preview | プレビュー生成 |
| POST | /api/articles/{id}/export/html | HTML出力 |
| POST | /api/articles/{id}/export/pdf | PDF出力 |
| POST | /api/articles/{id}/export/all | 一括出力 |
| GET | /api/articles/{id}/assets/{path} | ファイル取得 |
| GET | /api/templates | テンプレート一覧 |
| GET | /api/settings | 設定取得 |
| PUT | /api/settings | 設定変更 |

API構成は実装に合わせて変更してよい。

将来的に計測プログラム等から記事の自動作成、画像追加、Markdown追加、HTML・PDF出力を実行可能な構成とする。

## 25. ディレクトリ構成

``` text
artifactnoise-journal/
  app/
    main.py
    config.py

    api/
      articles.py
      images.py
      attachments.py
      exports.py
      settings.py

    services/
      article_manager.py
      image_manager.py
      attachment_manager.py
      markdown_renderer.py
      custom_markdown.py
      html_exporter.py
      pdf_exporter.py
      backup_manager.py
      publisher.py

    templates/
      editor/
      html/
        zenn.html
        minimal.html
      pdf/
        journal.html
        technical_report.html
        research.html

    static/
      css/
        editor.css
        article.css
        ai_content.css
        print.css
      js/
        editor.js
        preview.js
        clipboard.js
        api.js
      vendor/

  article_templates/
    journal.md
    experiment.md
    hardware.md
    software.md

  workspace/
    articles/
    backups/

  export/
  tests/

  config.toml
  requirements.txt
  journal.py
  README.md
  THIRD_PARTY_LICENSES.md
```

フロントエンドビルドが必要な場合は、そのソースコードおよびパッケージ管理ファイルも含める。

## 26. Windows環境

以下を用意する。

### python journal.py setup

- Python環境確認
- Python仮想環境作成
- 依存ライブラリのインストール
- Playwright用Chromiumのインストール
- 必要に応じたNode.js環境の確認
- JavaScript依存ライブラリの準備
- 初期設定生成

### python journal.py start

- Python仮想環境の使用
- ローカルWebサーバー起動
- 起動完了確認
- デフォルトブラウザ起動

### python journal.py stop

- 本アプリケーションが起動したプロセスのみを安全に終了する。

アクセス先：

``` text
http://127.0.0.1:8765
```

ポート番号は設定変更可能とする。

日本語や空白を含むWindowsのフォルダパスに対応する。

初回インストール時のインターネット接続は許容するが、通常利用時にはインターネット接続を必要としない。

## 27. セキュリティ

- 初期状態では127.0.0.1のみで待ち受ける。
- 外部ネットワークへ公開しない。
- 不正なOriginやHostを拒否する。
- 外部Webサイトからの不正API操作を防止する。
- パストラバーサルを防止する。
- シンボリックリンク等を利用した管理領域外へのアクセスを防止する。
- Windows予約ファイル名を拒否する。
- Markdown内の危険なHTMLやJavaScriptを無効化する。
- XSS対策を行う。
- 外部画像の自動取得は初期状態で無効化する。
- 添付ファイルを自動実行しない。
- ファイルサイズ制限を設定可能とする。
- ユーザーデータを外部サービスへ送信しない。
- 認証情報をソースコードへ記述しない。
- AI回答貼り付け機能で外部AIサービスへ通信しない。

## 28. 受入試験

以下を確認すること。

1. Windowsでpython journal.py setupが正常に動作する。
2. python journal.py startからブラウザが起動する。
3. Zenn風の編集画面が表示される。
4. 新規記事を作成できる。
5. 日本語Markdownを編集できる。
6. リアルタイムプレビューが動作する。
7. Zenn独自記法を表示できる。
8. Win+Shift+Sによる画像をCtrl+Vで貼り付けできる。
9. 記事のimgフォルダへ画像が保存される。
10. Markdownへ相対画像リンクが挿入される。
11. 画像を含む記事を再編集できる。
12. AI回答貼付ボタンが動作する。
13. AIコンテナが紫色の枠とアイコンで表示される。
14. AI生成コードを通常コードと区別できる。
15. AIコンテンツを検証済みに変更してもAI識別表示が維持される。
16. その他の技術情報分類が正しく表示される。
17. CSVやSTEPファイルを添付できる。
18. 静的HTMLを生成できる。
19. HTMLに目次が表示される。
20. Pythonなしで公開HTMLを閲覧できる。
21. 記事フォルダをサーバーに配置して画像を表示できる。
22. A4技術報告書PDFを生成できる。
23. PDFで日本語、画像、表、数式、コードが表示される。
24. 長文のAIコンテナが改ページで欠落しない。
25. 白黒印刷でもAI回答を識別できる。
26. articles.jsonを生成できる。
27. オフラインで編集および出力が可能である。
28. バックアップから復元できる。
29. 不正ファイルパスを拒否できる。
30. 保存や出力の異常終了時に原本を破損しない。
31. 別PCへ記事フォルダをコピーして利用できる。

## 29. 開発フェーズ

### Phase 1：基本機能

- FastAPI
- 記事管理
- Zenn風UI
- CodeMirror
- Markdown編集
- リアルタイムプレビュー

### Phase 2：画像・添付ファイル

- Ctrl+V画像貼り付け
- 画像管理
- ドラッグアンドドロップ
- 添付ファイル管理

### Phase 3：独自Markdown

- AIコンテナ
- AI生成コード
- AI回答貼付
- 技術情報分類
- 検証状態管理

### Phase 4：成果物出力

- Zenn風HTML
- 自動目次
- 技術報告書PDF
- 公開フォルダ生成
- articles.json

### Phase 5：保守・品質

- 自動保存
- バックアップ
- 記事検索
- 設定
- Windows起動スクリプト
- 自動テスト
- エラー処理
- README

## 30. 将来的な拡張

初期実装では必須としない。

- CSVの自動グラフ化
- Plotlyによるグラフ表示
- 計測プログラムからの自動記事作成
- EtherCAT計測結果の取り込み
- GNSS計測結果の取り込み
- Git連携
- 全文検索
- 記事間リンク
- 一括PDF出力
- SFTPアップロード
- ローカルLLM連携
- 技術資料のRAG連携
- 多言語対応

## 31. Codexへの実装指示

この仕様書に基づき、実際に動作するアプリケーションを実装すること。

仕様の説明だけで終了せず、必要なソースコード、設定ファイル、テンプレート、CSS、JavaScript、起動スクリプト、テストコードを作成すること。

既存の保守性が高いライブラリを積極的に使用し、不要な独自実装を避けること。

まず以下の一連の処理が成立する最小構成を完成させること。

新規記事作成 → Markdown編集 → スクリーンショット貼り付け → AI回答貼り付け → プレビュー → 保存 → HTML出力 → PDF出力

その後、各フェーズの機能を追加すること。

過剰なフレームワーク、データベース、Docker、クラウドサービスを導入しないこと。

仕様にない細部は、シンプルさ、保守性、可搬性、Zennとの操作性の近さを優先して判断すること。

依存ライブラリの互換性、ライセンス、Windowsでの動作を検証すること。

設計上の判断、実装済み機能、未実装機能、テスト結果、既知の制約をREADME.mdに記載すること。

アプリケーション自体が将来利用できなくなった場合でも、保存したMarkdown、画像、添付ファイル、HTML、PDFを引き続き利用できることを最重要設計方針とする。

### SEO・GEO・AI親和性の追加仕様（2026-12-06）

追加要求の原文は [docs/SEO_SPECIFICATION.md](SEO_SPECIFICATION.md)、現行実装・運用方法・拡張予定は [docs/SEO_IMPLEMENTATION.md](SEO_IMPLEMENTATION.md) に統合しています。公開用Markdown・構造化JSON・JSONL・llms.txt・引用情報は、この追加仕様のAI親和性対応として扱います。HTMLと同じ公開フィルターを共通利用し、AI生成と人間による実測・検証の区別を維持します。
