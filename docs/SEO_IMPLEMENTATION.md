# SEO・GEO・検索発見性の実装と使い方

更新: 2026-12-06。要求原文は [SEO_SPECIFICATION.md](SEO_SPECIFICATION.md)。初期必須項目と主な推奨項目を既存の静的出力に統合しました。検索登録・順位・AIでの引用・リッチリザルト表示を保証するものではありません。

## 基本操作

1. 共通の「設定」で公開先ベースURLをHTTPSで設定します。例: `https://example.com/journal`。ここがSSHの送信先フォルダー、に対応します。GitHubへの保存は別の非公開リポジトリに行い、Web公開工程とは分けます。
2. 記事編集画面の「SEO・公開設定」を開きます。SEOタイトル・説明は空欄でも記事から補います。「自動生成値を入力して編集」で修正できます。検索結果風プレビューは参考表示です。
3. 必要に応じてSlug、英語概要、著者、ライセンス、画像の説明、技術キーワードを設定し、「保存して診断」でOK / Warning / Errorを確認します。
4. 記事を「公開」状態にし、HTMLまたは一括出力します。出力済みファイルは自動で再出力されません。編集後は再出力してください。
5. 「アップロード」で対象を確認して送信します。編集後の古い出力、下書きの記事・一覧は公開送信を拒否します。原本バックアップモードは別扱いです。

下書きのHTML/PDFはローカル確認用に出力でき、HTMLにはnoindexを付けます。検索用索引・サイトマップ・公開アップロードから除外します。`export/`全体を手作業でコピーするとローカル確認用出力も含まれます。公開には対象を検査するアップロード機能を使用してください。noindex・robots.txtは機密保護やアクセス制限ではありません。

## 成果物とURL

ローカル保存先は従来どおり `export/<記事ID>/`。管理IDと公開URLを分離し、送信時に `<Slug>/` へ配置します。Slug未指定時は記事IDです。例: `ethercat/cm4-jitter` → `<公開先ベースURL>/ethercat/cm4-jitter/`。タイトル変更ではSlugは変わりません。Slugは英小文字・数字・ハイフンと階層区切りの `/` に対応し、公開パスの重複は拒否します。

| 記事ごとのファイル | 内容 |
|---|---|
| index.html | メタ情報、静的本文、英語概要、参考資料、関連記事、JSON-LD |
| index.md | 公開本文から作るMarkdown。表・図・MathML/SVGは必要に応じHTMLを併用 |
| article.json | 公開メタデータ、本文HTML・テキスト、構造化データ、Revisionハッシュ |
| article.pdf | PDF出力を選択した場合。同じRevisionから生成 |
| citation.bib | BibTeXの引用情報 |
| ogp.png / favicon.png | 1200×630のOGP画像とアイコン |
| public-metadata.json / manifest.json | 公開スナップショットと生成Revision |

共通出力は `sitemap.xml`、`sitemap-images.xml`、`rss.xml`、`atom.xml`、`llms.txt`、`articles.json`、`articles.jsonl`。出力済み公開記事の情報を使い、削除・下書き・noindexの記事を除外します。サイトマップ・フィードには公開URLが必要です。本文を再出力せずに出力済み記事のlastmodを変更しません。同一内容の再保存でも更新日時を増やしません。

送信時は選択した記事だけで共通ファイルを生成します。他の記事も索引に残す場合は、それらも選択してください。リモートの余分なファイルは削除しません。削除・非公開化・URL変更後の旧ファイルの取り下げはサーバー側で必要です。

明示Canonicalは通常空欄で構いません。指定してもファイルの配置先やホストは変えないため、実際の配置先と一致させてください。公開URLの変更時は警告し、再出力時に `reports/<記事ID>/redirects.example.txt` へApache向け301設定候補を出します。既存サーバー設定は変更しません。

記事一覧はローカルではIDへのリンク、送信時にはSlugへのリンクを使います。PDFリンクには正規URLを使用します。関連記事はカテゴリ・タグ・製品型番・技術分野・シリーズの共通性がある出力済み公開記事から最大5件選択します。新しい記事への関連リンクを古い記事側へ反映するには再出力が必要です。

## 画像・英語・Dataset

画像のalt、日英キャプション、公開用画像名、対象製品・技術、著作権、ライセンスを設定できます。装飾画像は明示して空altにできます。幅・高さ、遅延読み込み、主要画像の優先読み込みに対応します。任意の可逆WebP生成では必要に応じて480/960px版とsrcsetも生成します。原本の名前・内容は変更しません。OGPはロゴ・タイトル・カテゴリ・日付・アイキャッチから自動生成するか、独自画像を指定できます。

データセットは添付を選択し、別途「画像・添付」で公開対象にしてください。名称、説明、作成者、ライセンス、日付、変数、単位、計測条件、期間、形式を設定できます。本文の説明・リンクとDataset / DataDownloadを同時生成し、非公開添付の指定は出力エラーになります。

英語タイトル・概要・Key Findingsは入力したものを表示します。自動翻訳や架空の測定結果は作りません。記事言語ja/enを設定できますが、対訳ページ管理と相互hreflangは未実装です。存在しない翻訳ページのhreflangは出しません。

JSON-LDはArticle / BlogPosting / TechArticle、Person、Organization、BreadcrumbList、ImageObject、指定した公開ソースコードのSoftwareSourceCodeに対応します。技術キーワードは本文・記事タイトル中に見つかるものだけ採用し、表記揺れは自動一致しない場合があります。[GoogleのDataset資料](https://developers.google.com/search/docs/appearance/structured-data/dataset)と[Article資料](https://developers.google.com/search/docs/appearance/structured-data/article)を参考に実装しました。

## AI方針・公開フィルター

公開Markdown・JSONは原本のコピーではなくHTMLと同じ公開済み本文から作ります。非公開添付のリンクを無効化し、ファイルを含めません。AIプロンプト・参照URLは既存の公開許可設定に従い、AI由来・未検証・実測等のラベルは維持します。

AI検索と学習の方針は `reports/<記事ID>/robots.example.txt` に反映します。OAI-SearchBotは検索、GPTBotは学習に対応させます。この分離は[OpenAIのクローラー公式資料](https://developers.openai.com/api/docs/bots)に基づきます。候補を確認し、オリジンのルートにある既存robots.txtへ手動で統合してください。既存robots.txtは上書きも自動送信もしません。すべてのAIサービスを独立制御できる設定ではありません。

`llms.txt`は公開記事への補助的な索引で、対応サービスや効果は保証しません。GoogleのAI検索でも基本的な検索最適化が基礎になります。[GoogleのAI機能向けガイド](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)

## 診断・公開確認・所有権確認

診断はタイトル・説明・URL・重複・見出し・画像説明/容量・ローカル参照・公開状態・内部リンク・Dataset等を確認します。重大なエラーでは出力を確定せず、以前の出力を維持します。外部リンクの到達性、内容の真偽、検索サービスのリッチリザルト適格性まではオフライン診断で判定しません。独自の順位スコアは付けません。

診断は `reports/<記事ID>/seo-report.json` / `seo-report.html`、HTTPヘッダー候補は `headers.example.txt` です。公開フォルダー・アップロードには含めません。

「出力済み記事の公開URLを確認」は押したときだけ通信します。HTTPS、HTTP状態、Canonical、robots、X-Robots-Tag、本文、JSON-LD、画像/PDF/Markdown/JSON、サイトマップを確認して `link-check.json` に保存します。同一オリジンのリンク最大30件、HTML等は4MB、各要求15秒が上限で、リダイレクトは自動追跡しません。検索登録状態は「未確認」として公開確認と区別します。

Google/Bingの所有権確認メタタグのcontent値を設定できます。確認ファイルは「技術情報・画像・データ」タブで生成・保存できます。保存先は `reports/site/`。管理画面が指定する公開先へ手動配置してください。確認識別子は公開情報で、API認証情報の保存機能ではありません。

## Lighthouse・性能

数式・Mermaidは生成時にローカルChromiumで描画し、公開ページから実行用JavaScriptを除外します。CSS・フォント・画像はローカル配信でCDNに依存しません。

任意の評価ツールは本体と分離しています。Node 22.19以降とChromeが必要です。

```powershell
npm ci --prefix scripts/lighthouse
node scripts/lighthouse.mjs https://example.com/journal/article/ 記事ID
```

必要なら `CHROME_PATH` 環境変数でChromeの実行ファイルを指定します。結果は `reports/<記事ID>/lighthouse-report.html` / `.json`。ローカルHTTP試験にも対応します。評価は指定URLへアクセスする操作で、オフライン編集・出力の必須条件にはしません。Lighthouseは[GoogleChrome公式プロジェクト](https://github.com/GoogleChrome/lighthouse)のApache-2.0ツールで、依存は専用lockfileに固定しています。

ローカル試験でレポート生成を確認しました。公開環境でLCP 2.5秒以下・INP 200ms以下・CLS 0.1以下を達成したとは判断しません。通常のナビゲーション試験だけで実利用時のINPも確定しません。

## 今回含めていない拡張

- Priority BのIndexNow送信・再試行・重複通知管理、Search Console/Bing API、検索流入分析。
- 対訳ページと相互hreflang、機械翻訳、カテゴリ別フィード、明示的なシリーズ前回/次回ナビ。
- サーバー設定の自動変更、旧URLファイルの自動削除、Google Indexing APIの使用。

画像サイトマップと記事索引用JSONLは今回含めています。JSONLは記事索引であり、計測添付を自動でデータセットへ変換するものではありません。


GitHubはプログラム本体（Public）・記事原本（Private）・HTML成果物（別のPrivate）に分離します。詳細は [GITHUB_REPOSITORIES.md](GITHUB_REPOSITORIES.md) を参照してください。
