import json
import re
from html import escape
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from PIL import Image
from fastapi import HTTPException
from app.services import storage as store
from app.services.seo import metadata_generator as mg, structured_data, ogp_generator, seo_validator
from app.services.seo.sitemap_generator import snapshots,eligible,server_examples
from app.services.ai.ai_markdown_exporter import export as markdown_export

def reports(aid):
    return store.safe(store.DATA.parent/'reports',aid)

def prepare_body(article,html,manifest,stage=None):
    meta=article['metadata'];seo=mg.defaults(meta);soup=BeautifulSoup(html,'html.parser')
    for a in soup.select('a[href]'):
        from urllib.parse import unquote
        if unquote(a['href'].split('#')[0].split('?')[0]) in manifest['excluded']: del a['href']
    # Preserve meaning while reserving h1 for the article title.
    for h in soup.select('h1'): h.name='h2'
    for h in soup.select('h2[id],h3[id],h4[id],h5[id],h6[id]'):
        for anchor in h.select('a.header-anchor-link'):
            anchor['href']='#'+h['id'];anchor['tabindex']='-1'
    images=[];generated={}
    for image in soup.select('img'):
        src=image.get('src','');info=seo['images'].get(src,{})
        if 'alt' in info: image['alt']=info['alt']
        if info.get('decorative')=='true': image['alt']='';image['role']='presentation'
        file=store.safe(stage or store.folder(meta['id']),src)
        if not file.is_file(): continue
        with Image.open(file) as original: width,height=original.size
        display_width=int(image.get('width',width)) if str(image.get('width',width)).isdigit() else width
        image['width']=str(display_width);image['height']=str(max(1,round(height*display_width/width)))
        image['loading']='eager' if src==seo['cover_image'] else 'lazy';image['decoding']='async'
        if src==seo['cover_image']: image['fetchpriority']='high'
        if stage and (info.get('filename') or seo['optimize_images']):
            name=info.get('filename') or file.stem
            suffix='.webp' if seo['optimize_images'] else file.suffix.lower()
            new='img/'+name+suffix
            destination=store.safe(stage,new)
            if destination!=file:
                if destination.exists() and generated.get(new)!=src: raise HTTPException(400,'公開画像の名前が重複しています: '+new)
                if seo['optimize_images'] and not destination.exists():
                    with Image.open(file) as original: original.save(destination,format='WEBP',lossless=True)
                elif not destination.exists(): store.atomic(destination,file.read_bytes())
                generated[new]=src
                image['src']=new
            if seo['optimize_images']:
                variants=[]
                for size in (480,960):
                    if size>=width: continue
                    variant='img/'+name+'-'+str(size)+'w.webp'
                    dest=store.safe(stage,variant)
                    if dest.exists() and generated.get(variant)!=src: raise HTTPException(400,'最適化画像名が重複しています: '+variant)
                    if not dest.exists():
                        with Image.open(file) as original:
                            original.thumbnail((size,round(height*size/width)));original.save(dest,format='WEBP',lossless=True)
                    generated[variant]=src;variants.append(variant+' '+str(size)+'w')
                if variants:
                    image['srcset']=', '.join(variants+[image['src']+' '+str(width)+'w'])
                    image['sizes']='(max-width: 850px) calc(100vw - 68px), '+str(min(display_width,740))+'px'
        caption=info.get('caption') or info.get('english_caption','')
        if caption:
            fig=image.find_parent('figure')
            if not fig: fig=soup.new_tag('figure');image.wrap(fig)
            cap=fig.find('figcaption')
            if not cap: cap=soup.new_tag('figcaption');fig.append(cap)
            cap.string=caption+(' / '+info['english_caption'] if info.get('caption') and info.get('english_caption') else '')
        images.append(dict(src=image['src'],alt=image.get('alt',''),width=width,height=height,caption=caption,
                           license=info.get('license',''),copyrightNotice=info.get('copyright','')))
    if seo['show_english'] and (seo['english_title'] or seo['english_abstract']):
        soup.append(BeautifulSoup('<section lang="en"><h2>'+escape(seo['english_title'] or 'English Abstract')+'</h2><p>'+escape(seo['english_abstract'])+'</p></section>','html.parser'))
    if seo['key_findings']: soup.append(BeautifulSoup('<section><h2>Key Findings</h2><p>'+escape(seo['key_findings'])+'</p></section>','html.parser'))
    for d in seo['datasets']:
        if d['path'] not in meta['public_attachments']: raise HTTPException(400,'Datasetの添付を公開対象に指定してください: '+d['path'])
        text=''.join('<dt>'+escape(k)+'</dt><dd>'+escape(v)+'</dd>' for k,v in d.items() if k not in ('name','description','path'))
        soup.append(BeautifulSoup('<section class="dataset"><h2>'+escape(d['name'])+'</h2><p>'+escape(d['description'])+'</p><dl>'+text+'</dl><a href="'+escape(d['path'],quote=True)+'">データセットをダウンロード</a></section>','html.parser'))
    if seo['citations']: soup.append(BeautifulSoup('<section><h2>参考資料</h2><ul>'+''.join('<li><a href="'+escape(u,quote=True)+'">'+escape(u)+'</a></li>' for u in seo['citations'])+'</ul></section>','html.parser'))
    if seo['software_url']: soup.append(BeautifulSoup('<p>ソースコード: <a href="'+escape(seo['software_url'],quote=True)+'">'+escape(seo['software_url'])+'</a></p>','html.parser'))
    return soup,images

def related(meta,records):
    current=mg.defaults(meta);matches=[]
    for r in eligible(records):
        if r['id']==meta['id'] or not r.get('seo',{}).get('canonical'): continue
        other=r.get('seo',{});score=len(set(meta['tags'])&set(r['tags']))
        score+=2*bool(meta['category'] and meta['category']==r['category'])
        score+=3*bool(current['series'] and current['series']==other.get('series'))
        score+=sum(2 for k in ('product','part_number','field') if current['technical'].get(k) and current['technical'][k]==other.get('technical',{}).get(k))
        if score: matches.append((score,r))
    return [r for score,r in sorted(matches,key=lambda x:(-x[0],x[1]['id']))[:5]]

def build(article,html,manifest,stage,kind,config,export_root):
    meta=article['metadata'];soup,images=prepare_body(article,html,manifest,stage)
    from app.services.seo.sitemap_generator import current_urls
    records=current_urls(snapshots(export_root),config);seo=mg.generate(meta,soup,config)
    if seo['cover_image']:
        with Image.open(stage/seo['cover_image']) as cover: seo['cover_width'],seo['cover_height']=cover.size
    links=related(meta,records)
    if links: soup.append(BeautifulSoup('<nav class="related" aria-label="関連記事"><h2>関連記事</h2><ul>'+''.join('<li><a href="'+escape(r['seo']['canonical'],quote=True)+'">'+escape(r['title'])+'</a></li>' for r in links)+'</ul></nav>','html.parser'))
    report=seo_validator.diagnose(meta,seo,soup,stage,records)
    directory=reports(meta['id']);directory.mkdir(parents=True,exist_ok=True)
    store.dump(directory/'seo-report.json',report)
    store.atomic(directory/'seo-report.html','<!doctype html><meta charset="utf-8"><title>SEO診断</title><h1>SEO診断</h1><p>検索順位・登録を保証するものではありません。</p><ul>'+''.join('<li>'+escape(c['level']+' — '+c['message'])+'</li>' for c in report['checks'])+'</ul>')
    if report['errors']: raise HTTPException(400,'SEO診断に重大なエラーがあります: '+' / '.join(c['message'] for c in report['checks'] if c['level']=='Error'))
    ogp_generator.generate(stage,meta,seo,config)
    if not (stage/'favicon.png').exists():
        with Image.open(stage/'ogp.png') as img: img.thumbnail((64,64));img.save(stage/'favicon.png')
    graph=structured_data.generate(meta,seo,images)
    public={k:meta[k] for k in ('id','title','created_at','updated_at','emoji','category','tags','status','author')}
    from app.services.license_catalog import footer_settings
    public.update(footer_settings=footer_settings(config),google_analytics_id=config.get('google_analytics_id',''),url_policy=2,seo=seo,images=images,version=article['version'],has_pdf=kind in ('pdf','all'))
    # Never serialize the source metadata or original Markdown here.
    store.atomic(stage/'index.md',markdown_export(soup,meta['title']))
    store.dump(stage/'article.json',dict(schema_version=1,**public,body_html=str(soup),body_text=soup.get_text('\n',strip=True),structured_data=graph))
    bib=lambda value: re.sub(r'[{}\\\r\n]',' ',value)
    store.atomic(stage/'citation.bib','@misc{'+meta['id']+',\n  title = {'+bib(meta['title'])+'},\n  author = {'+bib(meta['author'])+'},\n  year = {'+seo['published_at'][:4]+'},\n  url = {'+bib(seo['canonical'])+'}\n}\n')
    store.atomic(directory/'robots.example.txt',server_examples(records+[public],config))
    canonical=seo['canonical']
    store.atomic(directory/'headers.example.txt','# Candidate configuration: merge manually; never deployed automatically.\n# Apply to article.pdf, index.md, article.json\nLink: <'+canonical+'>; rel="canonical"\n'+('X-Robots-Tag: noindex\n' if seo['robots'].startswith('noindex') else ''))
    old=next((r for r in snapshots(export_root) if r['id']==meta['id']),None)
    if old and old.get('seo',{}).get('canonical') and old['seo']['canonical']!=canonical:
        from urllib.parse import urlparse
        old_path=urlparse(old['seo']['canonical']).path
        store.atomic(directory/'redirects.example.txt','# Review before merging into Apache configuration. Old output/remote files are not deleted.\nRedirect 301 "'+old_path+'" "'+canonical+'"\n')
    return dict(body=str(soup),seo=seo,json_ld=json.dumps(graph,ensure_ascii=False).replace('<','\\u003c'),snapshot=public,report=report)
