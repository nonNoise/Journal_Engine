from urllib.parse import urlparse,unquote
from app.services.seo.metadata_generator import valid_url

def diagnose(meta,seo,soup,stage=None,others=()):
    checks=[]
    def add(key,level,message): checks.append(dict(key=key,level=level,message=message))
    for key,label in [('title','SEOタイトル'),('description','説明文'),('english_title','英語タイトル'),('english_abstract','英語概要')]:
        add(key,'OK' if seo[key] else ('Error' if key=='title' else 'Warning'),label+('を設定済み' if seo[key] else 'がありません'))
    add('h1','OK' if meta['title'].strip() else 'Error','記事タイトルのh1を生成します' if meta['title'].strip() else '記事タイトルが空です')
    add('canonical','OK' if valid_url(seo['canonical']) else ('Error' if seo['canonical'] else 'Warning'),'Canonical: '+(seo['canonical'] or '公開先ベースURL未設定'))
    for other in others:
        if other.get('id')==meta['id']: continue
        for key in ('title','description','canonical','public_path'):
            if seo[key] and other.get('seo',{}).get(key)==seo[key]: add('duplicate-'+key,'Error' if key in ('canonical','public_path') else 'Warning',key+' が別記事と重複しています')
    levels=[int(t.name[1]) for t in soup.select('h1,h2,h3,h4,h5,h6')]
    add('headings','Warning' if any(b>a+1 for a,b in zip([1]+levels,levels)) or 1 in levels else 'OK','記事タイトルはh1。本文見出しの階層を確認してください' if 1 in levels else '本文の見出し階層を確認しました')
    missing=[i.get('src','') for i in soup.select('img') if not i.get('alt') and i.get('role')!='presentation']
    add('image-alt','Warning' if missing else 'OK','説明のない画像: '+str(len(missing)))
    anchors={t.get('id') for t in soup.select('[id]')}
    for a in soup.select('a[href^="#"]'):
        if a['href'][1:] and a['href'][1:] not in anchors: add('anchor','Warning','本文内リンク先がありません: '+a['href'])
    if stage:
        for node in soup.select('[href],[src]'):
            ref=node.get('src') or node.get('href','');parsed=urlparse(ref)
            if parsed.scheme or ref.startswith(('#','/')): continue
            if ref.startswith(('img/','attachments/')):
                from app.services.storage import safe
                path=safe(stage,unquote(parsed.path))
                if not path.is_file(): add('broken-link','Error','参照ファイルがありません: '+ref)
                elif node.name=='img' and path.stat().st_size>2*1024*1024: add('image-size','Warning','2MB超の画像: '+ref)
    add('status','OK' if meta['status']=='published' else 'Warning','公開記事' if meta['status']=='published' else '下書き：検索用一覧・サイトマップ・公開アップロードから除外')
    add('robots','OK' if seo['indexable'] else 'Warning',seo['robots'])
    add('related','OK' if soup.select('.related a') else 'Warning','関連記事・内部リンクあり' if soup.select('.related a') else '関連記事がありません。一覧からリンクしてください')
    add('private','Warning' if meta.get('publish_ai_details') else 'OK','AIプロンプトの公開が許可されています' if meta.get('publish_ai_details') else '公開フィルター適用：非公開添付とAIプロンプトを除外')
    add('structured-data','OK','公開内容からArticle系JSON-LD・Markdown・構造化JSONを生成します')
    add('datasets','Warning' if any(not d.get('license') for d in seo['datasets']) else 'OK',str(len(seo['datasets']))+'件のDataset。ライセンス未入力の項目は確認してください')
    add('ogp','OK','指定画像または記事タイトルから1200×630pxのOGP画像を生成します')
    add('sitemap','OK' if meta['status']=='published' and seo['indexable'] and seo['canonical'] else 'Warning','出力済み公開記事のみサイトマップ対象（下書き・削除・noindex・URL未設定は除外）')
    unmatched=[k for k in meta.get('seo',{}).get('keywords',[]) if k not in seo['keywords']]
    if unmatched: add('keywords','Warning','本文・記事タイトルに見つからないため構造化データから除外: '+', '.join(unmatched))
    add('external-links','Warning','外部リンクの到達性はオフライン診断では未確認です')
    return {'checks':checks,'errors':sum(c['level']=='Error' for c in checks),'warnings':sum(c['level']=='Warning' for c in checks)}
