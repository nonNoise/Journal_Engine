# 📐 追加開発仕様：SEO・GEO・検索発見性の強化

[← README](../README.md) ・ [ドキュメント一覧](README.md)

> [!NOTE]
> SEO 機能を追加したときの要求仕様です。実際に実装した範囲と操作方法は [SEO・公開設定ガイド](SEO_IMPLEMENTATION.md) を参照してください。

## 1. 目的

生成する技術記事について、国内外の検索エンジン、生成AI検索、画像検索、技術情報検索、データセット検索から発見されやすい構成とする。

対象サービスの例：

- Google Search
- Google AI Overviews / AI Mode
- Google Dataset Search
- Google Images
- Bing
- Microsoft Copilot
- ChatGPT Search
- Gemini
- Perplexity
- その他の検索エンジンおよびAIエージェント

特定サービスに依存せず、標準的なWeb技術を活用する。

SEOおよびGEOに必要な処理は、可能な限り記事ジェネレータ側で自動化する。

公開サーバーには動的なアプリケーションを必要としない。

## 2. SEO設定画面

記事編集画面に「SEO・公開設定」タブを追加する。

以下を設定可能とする。

- 記事タイトル
- SEO用タイトル
- 英語タイトル
- Meta Description
- 英語概要
- URL Slug
- 技術キーワード
- カテゴリ
- タグ
- 著者
- 法人名
- 公開日
- 更新日
- Canonical URL
- アイキャッチ画像
- インデックス登録の許可
- AI検索への公開方針
- AI学習への利用方針
- ライセンス

SEO用タイトルと説明文が未設定の場合は、記事タイトルと概要から生成する。

生成された値はユーザーが修正できること。

Google等の検索結果を想定したプレビューを表示する。

検索結果の実際の表示を保証するものではないことを明記する。

## 3. HTMLメタデータの自動生成

記事ごとに以下を生成する。

- title
- meta description
- canonical
- robots
- viewport
- charset
- html lang
- author
- Open Graph
- Twitter Card
- favicon
- JSON-LD
- RSS / Atomへの参照
- Markdown版への参照
- PDF版への参照
- JSON版への参照

生成例：

```html
<html lang="ja">
<head>
  <meta charset="UTF-8">

  <meta name="viewport"
        content="width=device-width, initial-scale=1">

  <title>
    Raspberry Pi CM4とEtherCATのジッタ実測 | ArtifactNoise
  </title>

  <meta name="description"
        content="Raspberry Pi CM4とIntel I210を用いたEtherCAT通信周期およびジッタの評価。試験条件と計測データを公開。">

  <link rel="canonical"
        href="https://example.com/journal/cm4-ethercat-jitter/">

  <meta name="robots"
        content="index,follow,max-image-preview:large">

  <meta property="og:type"
        content="article">

  <meta property="og:title"
        content="Raspberry Pi CM4とEtherCATのジッタ実測">

  <meta property="og:description"
        content="EtherCATの実測データと評価結果">

  <meta property="og:site_name"
        content="ArtifactNoise">

  <meta property="og:image"
        content="https://example.com/journal/cm4-ethercat-jitter/ogp.png">

  <link rel="alternate"
        type="text/markdown"
        href="index.md">
</head>
```

記事ごとに固有のタイトルと説明を生成する。

meta keywordsの大量挿入等、現在の検索エンジンで効果が期待できない実装は行わない。

## 4. URL設計

記事URLは、短く、永続的で、記事内容を理解しやすい形式とする。

推奨例：

```text
/journal/ethercat/cm4-i210-jitter/
/journal/gnss/zed-x20p-clas-test/
/journal/motor/tlc57e-characterization/
/journal/electronics/24v-dc-dc-emc/
```

URLには可能な限り英数字とハイフンを使用する。

以下を原則とする。

- 記事IDと公開URLを分離する。
- 記事タイトルを変更しても公開URLを変更しない。
- 公開済み記事のURL変更時には警告する。
- URL変更時には301リダイレクト設定の生成を支援する。
- 同一記事に複数の正規URLを設定しない。
- 不要なクエリパラメータを使用しない。
- HTTPSを使用する。

サーバー固有のリダイレクト設定は、設定候補として出力する。

既存Webサーバーの設定を自動変更しない。

## 5. HTMLの意味構造

検索エンジンおよびAIが本文を判別しやすいセマンティックHTMLを生成する。

以下のHTML要素を適切に使用する。

- header
- main
- article
- section
- nav
- aside
- figure
- figcaption
- table
- time
- footer

記事タイトルにはh1を使用する。

本文の見出しにはh2、h3、h4を階層的に使用する。

記事本文はJavaScriptを実行しなくても取得可能とする。

重要な技術情報を画像、Canvas、JavaScriptのみに格納しない。

表は可能な限りHTMLのtable要素として生成する。

## 6. 技術キーワード管理

記事ごとに以下の情報を設定可能とする。

- 技術分野
- メーカー名
- 製品名
- 部品型番
- 通信規格
- ソフトウェア名称
- ソフトウェアバージョン
- OS
- 測定対象
- 測定項目
- 日本語キーワード
- 英語キーワード
- 略称
- 正式名称

例えばEtherCATの記事では以下を設定できること。

```yaml
keywords:
  - EtherCAT
  - IgH EtherCAT Master
  - Raspberry Pi CM4
  - Intel I210-AT
  - Distributed Clocks
  - DC synchronization
  - Real-time Linux
  - Jitter measurement
  - PREEMPT_RT
```

設定されたキーワードは、実際の記事内容と一致する場合に限り利用する。

キーワードを不自然に繰り返さない。

本文中に存在しない製品や技術を検索対策目的で追加しない。

## 7. グローバル検索対応

日本語記事でも海外の利用者から発見されやすい構成とする。

以下を任意で表示する。

- English Title
- English Abstract
- Key Findings
- English Keywords
- 英語の図表キャプション
- 国際的な単位表記
- 正式な製品型番

英語概要はメタデータだけでなく、公開記事本文内にも表示可能とする。

記事全体の英語版を生成する場合は、独立したURLを使用する。

例：

```text
/journal/cm4-ethercat-jitter/
/en/journal/cm4-ethercat-jitter/
```

日本語版と英語版が両方存在する場合はhreflangを相互に設定する。

実際の翻訳ページが存在しない場合にはhreflangを生成しない。

機械翻訳を行った場合はユーザーが確認・修正できること。

## 8. Schema.org構造化データ

記事の内容に応じたJSON-LDを生成する。

対応するSchema.org型：

- Article
- BlogPosting
- TechArticle
- Dataset
- DataDownload
- SoftwareSourceCode
- BreadcrumbList
- ImageObject
- Organization
- Person

技術記事としてTechArticleを利用可能とし、Google等がサポートするArticle系の構造化データ要件も考慮する。

主な属性：

- headline
- description
- author
- publisher
- image
- datePublished
- dateModified
- inLanguage
- keywords
- mainEntityOfPage
- license
- citation
- about
- isPartOf

実測データが公開されている場合はDatasetを追加する。

Datasetには必要に応じて以下を設定する。

- name
- description
- creator
- license
- variableMeasured
- measurementTechnique
- temporalCoverage
- distribution
- encodingFormat
- contentUrl

構造化データの内容と公開記事の内容を一致させる。

存在しない評価、受賞歴、実測値、著者情報等を生成しない。

構造化データによる検索順位の上昇やリッチリザルト表示を保証しない。

## 9. Google Dataset Search対応

実験、計測、評価記事において、公開可能なデータセットを機械可読形式で提供する。

対応形式：

- CSV
- JSON
- JSONL
- TSV
- その他の計測データ

Datasetの名称、説明、著者、公開日、ライセンス、計測条件、測定変数、単位、ダウンロードURLを設定可能とする。

記事内にデータセットの説明とリンクを表示する。

例：

```text
attachments/
  motor-speed-response.csv
  experiment-conditions.json
  motor-parameters.json
```

グラフ画像だけでなく、可能な場合には元データを公開する。

## 10. 画像検索最適化

記事内画像について以下の項目を管理する。

- 画像ファイル名
- alt属性
- キャプション
- 画像幅
- 画像高さ
- 対象製品
- 対象技術
- 著作権情報
- ライセンス情報

画像ファイル名は任意で意味の分かる名称へ変更可能とする。

例：

```text
cm4-i210-ethercat-jitter.png
zed-x20p-clas-positioning.png
tlc57e-step-response.png
```

alt属性には画像の具体的な内容を記述する。

装飾用画像は適切に空のalt属性を使用する。

画像の周辺に説明文を配置する。

画像の遅延読み込みに対応する。

ただし、ページ上部の主要画像は必要に応じて優先読み込みする。

画像の原本を維持し、公開用にWebP等の最適化画像を生成可能とする。

技術図面や波形については画質の維持を優先する。

## 11. OGP画像自動生成

記事ごとにSNSや外部サービスで使用するOGP画像を生成する。

推奨サイズは1200×630pxとする。

以下を配置可能とする。

- 法人ロゴ
- 記事タイトル
- 技術カテゴリ
- アイキャッチ画像
- 公開日
- ArtifactNoise Engineering Journal

日本語および英語タイトルに対応する。

テンプレートからPillowまたはPlaywrightを利用して自動生成する。

ユーザーが独自のOGP画像を指定することも可能とする。

## 12. 内部リンク・関連記事

記事間の関連性を検索エンジンが理解しやすくする。

以下を生成可能とする。

- 関連記事
- 同一カテゴリの記事
- 同一製品型番の記事
- 同一技術分野の記事
- シリーズ記事
- 前回の記事
- 次回の記事
- パンくずリスト
- 統合リンクサイトへの戻りリンク

関連性の判定には、カテゴリ、タグ、製品型番、技術名称、シリーズIDを利用する。

関連性の低い記事を無理に掲載しない。

内部リンクは通常のHTMLリンクとして生成する。

既存の統合リンクサイトを直接編集せず、連携用JSONおよび関連記事情報を出力する。

孤立した記事を検出し、公開前に警告する。

## 13. XMLサイトマップ

公開記事からsitemap.xmlを自動生成する。

以下を含める。

- 正規URL
- 実際の最終更新日
- 必要に応じた画像情報
- 必要に応じた言語別URL

非公開記事、下書き記事、削除済み記事、noindex指定記事は含めない。

記事の追加、変更、削除に応じて再生成する。

実際の本文変更がない場合にlastmodを不必要に更新しない。

必要に応じて画像用サイトマップを生成する。

```text
sitemap.xml
sitemap-images.xml
```

既存サイトのサイトマップへ統合できる構造とする。

## 14. RSS・Atomフィード

公開記事の更新情報をRSSおよびAtom形式で生成する。

```text
rss.xml
atom.xml
```

以下を含める。

- 記事タイトル
- 記事URL
- 記事概要
- 公開日
- 更新日
- 著者
- カテゴリ
- 一意のID

必要に応じてカテゴリ別のRSSフィードを生成可能とする。

HTML内にフィードへの参照を追加する。

## 15. robots.txt・インデックス設定

robots.txtの設定候補を生成する。

検索エンジンによる情報収集、AI検索、AI学習への利用について、可能な範囲で個別設定を行う。

公開記事には必要に応じて以下を設定する。

```html
<meta name="robots" content="index,follow">
```

検索対象外の記事には以下を設定可能とする。

```html
<meta name="robots" content="noindex">
```

robots.txtだけで機密情報を保護しない。

非公開情報は公開フォルダに含めない。

PDF、Markdown等については、必要に応じてHTTPのX-Robots-TagやCanonicalヘッダーの設定例を生成する。

AIクローラーの名称と仕様は実装時点の公式情報を確認する。

既存サーバーのrobots.txtを無断で上書きしない。

## 16. IndexNow対応

公開記事の追加、更新、削除を対応検索エンジンへ通知する機能を追加可能とする。

IndexNowプロトコルを利用する。

- 所有権確認用キーファイルの生成支援
- 公開URLの通知
- 複数URLの一括通知
- 通知結果の保存
- エラー時の適切な再試行
- 同一内容の重複通知防止

通知は公開用ファイルの生成直後ではなく、Webサーバーへのアップロードおよび公開確認後に実行する。

削除記事については実際に公開が終了したことを確認して通知する。

オフラインでの記事編集・生成を妨げないこと。

通知による検索登録や検索順位を保証しないこと。

## 17. Google Search Console・Bing Webmaster Tools

公開サイトの検索状況を確認するため、以下との連携を考慮する。

- Google Search Console
- Bing Webmaster Tools

初期バージョンでは以下を実装する。

- サイト所有権確認用メタタグの設定
- 所有権確認用ファイルの出力支援
- サイトマップURLの表示
- 各管理画面へのリンク
- 公開記事URLのコピー

将来的には公式APIから以下を取得可能な構造とする。

- 検索表示回数
- クリック数
- CTR
- 平均掲載順位
- 検索キーワード
- インデックス状態
- クロール関連の情報

認証情報は公開用フォルダに保存しない。

一般的な技術記事にGoogle Indexing APIを利用して登録を強制する実装は行わない。

## 18. ページ表示速度最適化

公開HTMLは軽量な静的Webページとする。

以下を考慮する。

- CSSの最適化
- JavaScriptの最小化
- 不要ライブラリの除外
- 画像最適化
- 画像サイズ属性の設定
- 遅延読み込み
- レスポンシブ画像
- フォント最適化
- 不要な外部通信の削減
- レイアウトシフトの防止
- モバイル表示の最適化
- 外部CDNに依存しない構成

数式やMermaidは可能な限り公開前にレンダリングする。

Core Web Vitalsの目標値：

- LCP：2.5秒以下
- INP：200ms以下
- CLS：0.1以下

これらは公開環境で評価する目標値とし、ローカルテストだけで達成を保証しない。

Lighthouseによる性能評価を実行可能とする。

## 19. 著者情報・技術情報の信頼性

記事内に以下を表示可能とする。

- 著者名
- 法人名
- 技術分野
- 著者プロフィールへのリンク
- 公式Webサイトへのリンク
- GitHub等へのリンク
- 参考資料
- メーカーの公式資料
- 計測機材
- 実験方法
- 検証状態
- 記事の制約
- 訂正履歴
- 改訂履歴

実体験、専門性、情報の出所、透明性を重視する。

E-E-A-Tの考え方を参考にするが、独自のランキング係数として扱わない。

生成AIによる推論と人間による実測結果を区別する既存仕様を維持する。

## 20. SEO診断機能

記事生成前にSEOおよび公開品質の診断を行う。

確認項目：

- SEOタイトルの有無
- Meta Descriptionの有無
- タイトルの重複
- 説明文の重複
- h1の有無
- 見出し構造
- Canonical URLの妥当性
- 公開URLの重複
- 英語タイトルの有無
- 英語概要の有無
- 画像alt属性
- 画像容量
- リンク切れ
- 内部リンク
- 関連記事
- JSON-LD構文
- Dataset情報
- OGP画像
- サイトマップ登録
- robots設定
- AI向けMarkdown
- 構造化JSON
- 記事の公開状態
- 非公開情報の混入

診断結果は以下の3段階で表示する。

- OK
- Warning
- Error

SEO対応状況を100点満点で表示する機能も任意で実装する。

ただし、この点数は本アプリケーション独自のチェック項目の達成度であり、Google等のランキングスコアではない。

重大な公開エラーがある場合は出力確定を中止する。

## 21. 公開後の確認機能

記事をサーバーへアップロードした後、公開URLを確認できる機能を追加する。

- HTTPステータス
- HTTPS接続
- Canonical URL
- robots設定
- X-Robots-Tag
- HTML本文の取得
- 画像リンク
- PDFリンク
- Markdownリンク
- JSONリンク
- JSON-LD
- サイトマップへの掲載
- レスポンス時間

HTTP 200の確認のみで検索エンジンへの登録済みと判断しない。

公開済み状態と検索登録状態を分けて管理する。

## 22. 出力ファイル構成

```text
export/
  sitemap.xml
  sitemap-images.xml
  rss.xml
  atom.xml
  llms.txt
  articles.json
  articles.jsonl

  robots.example.txt

  article-id/
    index.html
    index.md
    article.pdf
    article.json
    citation.bib
    ogp.png

    img/
    attachments/
    assets/
```

追加の設定候補や診断結果は、公開フォルダとは分離して保存する。

```text
reports/
  article-id/
    seo-report.json
    seo-report.html
    link-check.json
    lighthouse-report.html
```

すべての公開成果物は同一の記事Revisionから生成する。

## 23. 推奨ライブラリ

既存のPythonおよびJavaScriptライブラリを積極的に利用する。

| ライブラリ | 用途 |
|---|---|
| Jinja2 | HTML・メタタグ生成 |
| BeautifulSoup4 | HTML構造検証 |
| lxml | XMLサイトマップ生成・検証 |
| jsonschema | 構造化データ検証 |
| Pillow | 画像・OGP画像生成 |
| Playwright | ブラウザ動作確認 |
| Lighthouse | SEO・性能評価 |
| httpx | 公開URL確認・IndexNow通信 |
| feedgen | RSS・Atom生成 |
| pyld | JSON-LD処理補助 |

ライブラリの採用前に保守状況、ライセンス、Windowsでの互換性を確認する。

不要な依存ライブラリは導入しない。

## 24. モジュール構成

既存のservicesディレクトリに以下の機能を追加する。

```text
services/
  seo/
    metadata_generator.py
    canonical_manager.py
    structured_data.py
    keyword_manager.py
    ogp_generator.py
    image_optimizer.py
    sitemap_generator.py
    feed_generator.py
    related_articles.py
    robots_generator.py
    indexnow_client.py
    seo_validator.py
    publication_checker.py

  ai/
    ai_markdown_exporter.py
    structured_data_exporter.py
    llms_txt_generator.py
    jsonl_exporter.py
    citation_generator.py
```

既存の記事管理、Markdown変換、公開情報フィルターを共通利用する。

## 25. 実装優先順位

### Priority S：初期必須

- SEOタイトル
- Meta Description
- Canonical URL
- 静的HTML
- 意味構造を持つHTML
- XMLサイトマップ
- 公開状態管理
- 内部リンク
- 基本SEO診断
- AI向けMarkdown
- 構造化JSON
- 非公開情報の除外

### Priority A：推奨

- JSON-LD
- Dataset対応
- 英語概要
- 画像alt管理
- OGP画像
- 関連記事
- パンくずリスト
- RSS・Atom
- 画像最適化
- Lighthouse評価
- 公開後のURL確認

### Priority B：拡張

- IndexNow
- Search Console API
- Bing Webmaster Tools API
- 検索流入分析
- 多言語記事
- 画像サイトマップ
- JSONLデータセット
- 高度なSEO診断

## 26. 最終実装指示

既存のArtifactNoise Engineering Journal開発仕様書およびAI親和性対応仕様書に、本SEO仕様を統合すること。

SEO、GEO、機械可読性に必要な公開ファイルを、記事出力時に可能な限り自動生成する。

記事作成者がSEOに関する専門知識を持たなくても、通常の技術日誌を執筆するだけで基本的な検索最適化が適用されることを目指す。

必要な項目のみユーザーが入力し、過剰な設定作業を要求しない。

通常の編集、保存、プレビュー、HTML・PDF出力は引き続きオフラインで動作可能とする。

検索エンジンへの通知、公開URLの確認、検索流入分析などはオンライン時の任意機能とする。

検索順位の不正操作、隠しテキスト、キーワードの過剰挿入、架空の実績、AIへの誘導命令等は実装しない。

独自の実測データ、技術情報、再現手順、検証結果を、世界中の人間とAIが発見・理解・引用できる公開システムを目指す。