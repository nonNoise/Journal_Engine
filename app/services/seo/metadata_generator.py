import re
from copy import deepcopy
from datetime import datetime
from urllib.parse import urlparse
from fastapi import HTTPException

DEFAULTS=dict(title='',description='',english_title='',english_abstract='',key_findings='',
              slug='',canonical='',language='ja',indexable=True,ai_search='allow',ai_training='unspecified',
              license='',company='',published_at='',modified_at='',keywords=[],technical={},
              cover_image='',ogp_image='',show_english=True,schema_type='TechArticle',
              datasets=[],images={},citations=[],series='',author_url='',software_url='',
              google_verification='',bing_verification='',optimize_images=False)
TECHNICAL=('field','manufacturer','product','part_number','protocol','software','version','os','target','measurement','japanese','english','abbreviation','full_name')

def defaults(meta):
    return deepcopy(DEFAULTS) | {k:v for k,v in meta.get('seo',{}).items() if k in DEFAULTS}

def valid_url(value):
    try:
        p=urlparse(value)
        return p.scheme=='https' and bool(p.hostname) and not (p.username or p.password or p.query or p.fragment) and not any(c.isspace() or ord(c)<32 or c in '\"<>\\' for c in value) and not re.search(r'%0[ad]',value,re.I)
    except ValueError: return False

def validate(value):
    if not isinstance(value,dict): raise HTTPException(422,'SEO設定はオブジェクトで指定してください')
    out=deepcopy(DEFAULTS)|{k:v for k,v in value.items() if k in DEFAULTS}
    for key,default in DEFAULTS.items():
        v=out[key]
        if type(v) is not type(default): raise HTTPException(422,'SEO設定の形式が不正です: '+key)
        if isinstance(v,str) and (len(v)>10000 or '\x00' in v): raise HTTPException(422,'SEO設定が長すぎるか不正です: '+key)
    slug=out['slug']
    if slug and (not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*',slug) or len(slug)>150 or slug.split('/')[0] in ('catalog','assets','source','img','attachments')):
        raise HTTPException(422,'Slugは英小文字・数字・ハイフンを使用してください。カテゴリ/slugの形式も使えます')
    for key in ('canonical','author_url','software_url'):
        if out[key] and not valid_url(out[key]): raise HTTPException(422,key+' はクエリ・認証情報を含まないHTTPS URLで指定してください')
    if out['language'] not in ('ja','en'): raise HTTPException(422,'言語はjaまたはenを指定してください')
    if out['schema_type'] not in ('Article','BlogPosting','TechArticle'): raise HTTPException(422,'記事の構造化データ型が不正です')
    if out['ai_search'] not in ('allow','disallow') or out['ai_training'] not in ('allow','disallow','unspecified'): raise HTTPException(422,'AI公開方針が不正です')
    for key in ('keywords','citations'):
        if len(out[key])>100 or not all(isinstance(v,str) and len(v)<2000 for v in out[key]): raise HTTPException(422,key+' は100件以内の文字列一覧です')
    if any(not valid_url(v) for v in out['citations']): raise HTTPException(422,'参考資料はHTTPS URLで指定してください')
    if any(k not in TECHNICAL or not isinstance(v,str) or len(v)>2000 for k,v in out['technical'].items()): raise HTTPException(422,'技術キーワードの形式が不正です')
    for key in ('published_at','modified_at'):
        if out[key]:
            try: datetime.fromisoformat(out[key])
            except ValueError: raise HTTPException(422,'日付はISO形式で指定してください: '+key)
    for key in ('cover_image','ogp_image'):
        if out[key] and not re.fullmatch(r'img/[A-Za-z0-9_.-]+',out[key]): raise HTTPException(422,'画像は記事のimg/内から指定してください')
    if len(out['datasets'])>50 or len(out['images'])>500: raise HTTPException(422,'データセットまたは画像設定が多すぎます')
    for d in out['datasets']:
        if not isinstance(d,dict) or any(not isinstance(v,str) or len(v)>5000 for v in d.values()): raise HTTPException(422,'Datasetの値は文字列で指定してください')
        if not d.get('name') or not d.get('description') or not d.get('path','').startswith('attachments/') or len(d['path'].split('/'))!=2: raise HTTPException(422,'Datasetにはname・description・attachments/内のpathが必要です')
        from app.services.storage import safe,DATA
        safe(DATA,d['path'])
        if d.get('date'):
            try: datetime.fromisoformat(d['date'])
            except ValueError: raise HTTPException(422,'Dataset公開日はISO形式で指定してください')
    for path,d in out['images'].items():
        if not re.fullmatch(r'img/[A-Za-z0-9_.-]+',path) or not isinstance(d,dict) or any(not isinstance(v,str) or len(v)>2000 for v in d.values()): raise HTTPException(422,'画像情報の形式が不正です')
        if d.get('filename') and not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',d['filename']): raise HTTPException(422,'公開画像名は拡張子なしの英数字・ハイフンで指定してください')
    return out

def public_path(meta):
    return defaults(meta)['slug'] or meta['id']

def generate(meta, soup, config):
    seo=defaults(meta)
    text=soup.get_text(' ',strip=True)
    base=config.get('base_url','').rstrip('/')
    canonical=seo['canonical'] or (base+'/'+public_path(meta)+'/' if base else '')
    keywords=list(dict.fromkeys(seo['keywords']+meta['tags']+[v for v in seo['technical'].values() if v]))
    public_text=(meta['title']+' '+text).casefold()
    keywords=[k for k in keywords if k.casefold() in public_text]
    seo['technical']={k:v for k,v in seo['technical'].items() if v and v.casefold() in public_text}
    return seo|dict(title=seo['title'] or meta['title'],description=seo['description'] or meta.get('abstract') or text[:160],
        canonical=canonical,public_path=public_path(meta),company=seo['company'] or config['company'],
        published_at=seo['published_at'] or meta['created_at'],modified_at=seo['modified_at'] or meta['updated_at'],
        keywords=keywords,robots='index,follow,max-image-preview:large' if seo['indexable'] and meta['status']=='published' else 'noindex,follow',
        base_url=base,author=meta['author'])
