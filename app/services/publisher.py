"""Reviewed immutable upload plans. Credentials are never persisted."""
import hashlib
import json
import re
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from fastapi import HTTPException
from app.config import settings
from app.services.license_catalog import footer_settings
from app.services import storage as store, exporter
from app.services.upload_transports import upload_sftp, upload_github, probe_ssh, PublishError, github_path

DEFAULTS={'ssh':dict(host='',port=22,username='',remote_dir='/var/www/journal',key_file='',fingerprint=''),
          'ssh_source':dict(host='',port=22,username='',remote_dir='/var/backups/journal',key_file='',fingerprint=''),
          'github':dict(transport='api',owner='',repo='',branch='main',directory='docs'),
          'github_source':dict(transport='api',owner='',repo='',branch='main',directory='')}
LOCK=threading.RLock()
PLANS={}
EXECUTOR=ThreadPoolExecutor(max_workers=1,thread_name_prefix='journal-upload')
MAX_BYTES=256*1024*1024

def article_home_link(content, route):
    """Normalize even older exported headers for their deployed article path."""
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(content,'html.parser')
    header=soup.select_one('header.brand')
    if header is None: return content
    link=header.select_one('a.brand-home')
    if link is None:
        link=soup.new_tag('a')
        for child in list(header.contents): link.append(child.extract())
        header.append(link)
    link['class']=['brand-home']
    base=settings().get('base_url','').rstrip('/')
    link['href']=base+'/' if base else '../'*len(route.strip('/').split('/'))
    link['aria-label']='TOPページへ戻る'
    link['style']='color:inherit;text-decoration:none'
    return str(soup).encode('utf-8')


def public_url(base_url, article_id):
    return base_url.rstrip('/')+'/'+article_id+'/index.html'

def get_config():
    path=store.safe(store.DATA,'publisher.json')
    saved=json.loads(path.read_text('utf-8')) if path.exists() else {}
    return {kind:{k:saved.get(kind,{}).get(k,v) for k,v in defaults.items()} for kind,defaults in DEFAULTS.items()}

def parse_github_url(value):
    if not isinstance(value,str) or len(value)>2000:
        raise HTTPException(422,'GitHub保存先URLが不正です')
    value=value.strip()
    if not value: return '', ''
    match=re.fullmatch(r'git@github\.com:([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?',value)
    if not match or any(part in ('.','..') for part in match.groups()):
        raise HTTPException(422,'GitHub保存先は git@github.com:OWNER/REPOSITORY.git の形式で入力してください')
    return match.groups()


def validate_config(data, target=None):
    if not isinstance(data,dict): raise HTTPException(422,'接続設定が不正です')
    current=get_config()
    for kind,defaults in DEFAULTS.items():
        incoming=data.get(kind,{})
        if not isinstance(incoming,dict): raise HTTPException(422,'接続設定が不正です')
        if kind in ('github','github_source') and 'url' in incoming:
            owner,repo=parse_github_url(incoming['url'])
            incoming=incoming|{'owner':owner,'repo':repo}
            if owner and 'transport' not in incoming: incoming['transport']='ssh'
        for k in defaults:
            if k in incoming: current[kind][k]=incoming[k]
        for k,v in current[kind].items():
            if k=='port':
                if type(v) is not int or not 1<=v<=65535: raise HTTPException(422,'SSHポートが不正です')
            elif not isinstance(v,str) or len(v)>2000 or any(ord(c)<32 for c in v):
                raise HTTPException(422,'接続設定の文字列が不正です')
    for kind in ('ssh','ssh_source'):
        ssh=current[kind]
        if ssh['host'] and not re.fullmatch(r'[A-Za-z0-9_.:\-]+',ssh['host']): raise HTTPException(422,'SSHホスト名が不正です')
        if not ssh['remote_dir'].startswith('/') or not ssh['remote_dir'].rstrip('/'): raise HTTPException(422,'SSHは専用フォルダーの絶対パスを指定してください')
        if ssh['fingerprint'] and not re.fullmatch(r'SHA256:[A-Za-z0-9+/]{43}',ssh['fingerprint']): raise HTTPException(422,'SSHホスト鍵の指紋が不正です')
        if target==kind and not all(ssh[k] for k in ('host','username','fingerprint')): raise HTTPException(422,'SSHホスト名・ユーザー名・ホスト鍵を設定してください')
    paths=[current[k]['remote_dir'] for k in ('ssh','ssh_source')]+[current[k]['directory'] for k in ('github','github_source')]
    for path in paths:
        if '\\' in path or any(p in ('.','..','.git','.github') for p in path.split('/')): raise HTTPException(422,'保存先のパスが不正です')
    public_ssh=current['ssh'];private_ssh=current['ssh_source']
    if public_ssh['host'] and (public_ssh['host'].lower(),public_ssh['port'])==(private_ssh['host'].lower(),private_ssh['port']):
        public_dir=public_ssh['remote_dir'].rstrip('/');private_dir=private_ssh['remote_dir'].rstrip('/')
        if public_dir==private_dir or public_dir.startswith(private_dir+'/') or private_dir.startswith(public_dir+'/'):
            raise HTTPException(422,'公開用と原稿用のSSHフォルダーは、互いに含まれない別の場所を指定してください')
    for kind in ('github','github_source'):
        gh=current[kind]
        if gh['transport'] not in ('api','ssh'): raise HTTPException(422,'GitHub認証方式が不正です')
        if gh['directory'].startswith('/') or ':' in gh['directory']: raise HTTPException(422,'GitHub保存先は相対パスで指定してください')
        if gh['directory'].strip('/').split('/')[0]=='source': raise HTTPException(422,'sourceは原本用です')
        for k in ('owner','repo'):
            if gh[k] and not re.fullmatch(r'[A-Za-z0-9_.\-]+',gh[k]): raise HTTPException(422,'GitHubの所有者・リポジトリ名が不正です')
        if not re.fullmatch(r'[A-Za-z0-9_./\-]+',gh['branch']) or '..' in gh['branch'] or gh['branch'].startswith(('/','.','-')) or gh['branch'].endswith(('/','.lock','.')): raise HTTPException(422,'ブランチ名が不正です')
        if target==kind and not all(gh[k] for k in ('owner','repo','branch')): raise HTTPException(422,('記事原本用' if kind=='github_source' else 'HTML用')+'GitHubの所有者・リポジトリを設定してください')
    public=current['github'];source=current['github_source']
    if all(public[k] and source[k] for k in ('owner','repo')) and (public['owner'].lower(),public['repo'].lower())==(source['owner'].lower(),source['repo'].lower()): raise HTTPException(422,'記事原本とHTMLには別々の非公開リポジトリを指定してください')
    return current

def save_config(data):
    values=validate_config(data)
    store.dump(store.safe(store.DATA,'publisher.json'),values)
    return values

def ssh_fingerprint(data):
    cfg={'host':data.get('host',''),'port':data.get('port',22)}
    if not isinstance(cfg['host'],str) or not re.fullmatch(r'[A-Za-z0-9_.:\-]{1,2000}',cfg['host']): raise HTTPException(422,'SSHホスト名を入力してください')
    if type(cfg['port']) is not int or not 1<=cfg['port']<=65535: raise HTTPException(422,'SSHポートが不正です')
    try: return probe_ssh(cfg['host'],cfg['port'])
    except Exception as exc: raise HTTPException(400,'SSHホスト鍵を取得できません。ホスト名・ポート・接続状態を確認してください。') from exc

def prepare_all(data):
    mode=data.get('mode','public')
    if mode not in ('public','source','backup'):
        raise HTTPException(422,'一括送信の対象が不正です')
    with store.LOCK:
        rows=store.articles()
        ids=[row['id'] for row in rows if mode=='source' or (mode=='public' and row['status']=='published')]
        return prepare(data|{'ids':ids,'include_catalog':mode=='public'})


def prepare(data):
    target=data.get('target'); mode=data.get('mode','public'); ids=data.get('ids',[])
    if target not in ('ssh','github') or mode not in ('public','source','both','backup'):
        raise HTTPException(422,'アップロード先または対象が不正です')
    if target=='ssh' and mode=='both': raise HTTPException(422,'SSHは生成物と原稿を個別に送信してください')
    if not isinstance(ids,list) or not all(isinstance(x,str) for x in ids): raise HTTPException(422,'記事指定が不正です')
    selected=target+'_source' if mode in ('source','backup') else target
    values=validate_config(data.get('config',{}),selected)
    cfg=values[selected]
    if target=='github' and mode=='backup': cfg=cfg|{'directory':''}
    if target=='github' and mode=='both':
        validate_config(data.get('config',{}),'github_source')
        cfg=cfg|{'source_config':values['github_source']}
    files={}; total=0
    def add(name,content):
        nonlocal total
        if name in files: return
        if target=='github' and len(content)>95*1024*1024: raise HTTPException(413,'GitHubに送信できるファイルは95MB以下です: '+name)
        total+=len(content)
        if total>MAX_BYTES or len(files)>=10000: raise HTTPException(413,'一度の送信上限（256MB・10000ファイル）を超えています。記事を分けてください')
        files[name]=content
    def collect(root,prefix):
        for item in sorted(root.rglob('*')):
            rel=item.relative_to(root).as_posix()
            checked=store.safe(root,rel)
            if any(part.startswith('.') for part in rel.split('/')): continue
            if checked.is_file(): add(prefix+rel,checked.read_bytes())
    with store.LOCK:
        exporter.recover_exports()
        public_index=[]
        public_records=[]
        routes={}
        if mode=='backup':
            from app.services.personal_backup import make_snapshot, REMOTE_PATH
            for article in (store.DATA/'articles').glob('*'):
                if article.is_dir() and not article.name.startswith('.'): store.read(article.name)
            try: content,_=make_snapshot(root=store.ROOT,data=store.DATA,values=settings(),connection=values)
            except PublishError as exc: raise HTTPException(400,str(exc)) from exc
            add(REMOTE_PATH,content)
        for aid in dict.fromkeys([] if mode=='backup' else ids):
            article=store.folder(aid)
            if mode in ('source','both'):
                source=store.read(aid)
                prefix='source/articles/'+aid+'/'
                add(prefix+'article.md',source['markdown'].encode('utf-8'))
                add(prefix+'metadata.json',json.dumps(source['metadata'],ensure_ascii=False,indent=2).encode('utf-8'))
                for kind in ('img','attachments'): collect(store.safe(article,kind),prefix+kind+'/')
            if mode in ('public','both'):
                current_article=store.read(aid)
                current=current_article['metadata']
                if current['status']!='published': raise HTTPException(400,'下書き記事は公開送信できません。公開状態に変更して再出力してください: '+aid)
                folder=store.safe(exporter.EXPORT,aid)
                if not (folder/'index.html').is_file(): raise HTTPException(400,aid+' のHTMLを先に出力してください')
                meta=json.loads(store.safe(folder,'public-metadata.json').read_text('utf-8'))
                if (meta.get('footer_settings',{})!=footer_settings(settings()) or meta.get('google_analytics_id','')!=settings().get('google_analytics_id','') or meta.get('seo',{}).get('base_url','').rstrip('/')!=settings().get('base_url','').rstrip('/') or (meta.get('seo') and meta.get('url_policy')!=2)):
                    if meta.get('version')!=current_article['version']: raise HTTPException(400,'記事が出力後に変更されています。再出力してください: '+aid)
                    exporter.export(aid,'all' if (folder/'article.pdf').is_file() else 'html',current_article['version'])
                    meta=json.loads(store.safe(folder,'public-metadata.json').read_text('utf-8'))
                if meta.get('version')!=current_article['version']: raise HTTPException(400,'記事が出力後に変更されています。HTML・PDFを再出力してください: '+aid)
                if meta.get('status','published')!='published': raise HTTPException(400,'下書き状態の出力です。公開状態で再出力してください: '+aid)
                route=meta.get('seo',{}).get('public_path',aid)
                routes[aid]=route
                public_records.append(meta)
                for name in ('index.html','licenses.html','article.pdf','public-metadata.json','manifest.json','index.md','article.json','citation.bib','ogp.png','favicon.png'):
                    file=store.safe(folder,name)
                    if file.is_file():
                        content=file.read_bytes()
                        if name=='index.html': content=article_home_link(content,route)
                        add(route+'/'+name,content)
                for kind in ('img','attachments','assets'):
                    child=store.safe(folder,kind)
                    if child.exists(): collect(child,route+'/'+kind+'/')
                public_index.append(dict(id=aid,title=meta['title'],date=meta['created_at'][:10],emoji=meta['emoji'],category=meta['category'],tags=meta['tags'],html=aid+'/index.html',pdf=aid+'/article.pdf' if aid+'/article.pdf' in files else None))
        if mode in ('public','both'):
            add('articles.json',json.dumps(public_index,ensure_ascii=False,indent=2).encode('utf-8'))
            from app.services.seo.sitemap_generator import build as site_build
            if any('seo' in row for row in public_records):
                # Generate indexes from this exact selection, not unrelated local exports.
                total-=len(files.pop('articles.json'))
                for name,content in site_build(public_records,settings()).items(): add(name,content.encode('utf-8'))
            if data.get('include_catalog'):
                catalog=store.safe(exporter.EXPORT,'catalog')
                if not (catalog/'index.html').is_file(): raise HTTPException(400,'記事一覧を先にHTML出力してください')
                record=catalog/'manifest.json'
                if not record.is_file(): raise HTTPException(400,'記事一覧を再出力してください')
                catalog_info=json.loads(record.read_text('utf-8'))
                if not catalog_info.get('all_published') or any(store.read(i)['metadata']['status']!='published' for i in catalog_info['ids']): raise HTTPException(400,'記事一覧に下書きが含まれています。公開記事だけで一覧を再出力してください')
                if catalog_info.get('footer_settings',{})!=footer_settings(settings()) or catalog_info.get('google_analytics_id','')!=settings().get('google_analytics_id','') or catalog_info.get('url_policy')!=2 or catalog_info.get('base_url','').rstrip('/')!=settings().get('base_url','').rstrip('/'):
                    from app.services.catalog_exporter import export_catalog
                    export_catalog('all' if (catalog/'catalog.pdf').is_file() else 'html',catalog_info['ids'])
                missing=set(catalog_info['ids'])-set(routes)
                if missing: raise HTTPException(400,'リンク切れを防ぐため、記事一覧に掲載した記事も送信対象に選択してください: '+', '.join(sorted(missing)))
                for name in ('index.html','licenses.html','catalog.pdf'):
                    file=store.safe(catalog,name)
                    if file.is_file():
                        content=file.read_bytes()
                        if name=='index.html':
                            from bs4 import BeautifulSoup
                            soup=BeautifulSoup(content,'html.parser')
                            for a in soup.select('a[href]'):
                                href=a['href']
                                for article_id,route in routes.items():
                                    if href.startswith('../'+article_id+'/'): a['href']='../'+route+'/'+href.split('/',2)[2]
                            content=str(soup).encode('utf-8')
                        add('catalog/'+name,content)
                        if name in ('index.html','licenses.html'):
                            # Keep the old catalog URL working, but serve the actual page at the root.
                            from urllib.parse import urlsplit
                            top=BeautifulSoup(content,'html.parser')
                            for node in top.select('[href], [src]'):
                                for attr in ('href','src'):
                                    value=node.get(attr)
                                    if not value or value.startswith(('#','/')): continue
                                    parsed=urlsplit(value)
                                    if parsed.scheme or parsed.netloc: continue
                                    if value=='licenses.html' or (name=='licenses.html' and value=='index.html'): continue
                                    node[attr]=value[3:] if value.startswith('../') else 'catalog/'+value
                            canonical=top.select_one('link[rel="canonical"]')
                            if canonical: canonical['href']=settings()['base_url'].rstrip('/')+'/'
                            add(name,str(top).encode('utf-8'))
                collect(store.safe(catalog,'assets'),'catalog/assets/')
            add('.nojekyll',b'')
    if not files: raise HTTPException(400,'送信対象がありません')
    job_id=secrets.token_urlsafe(24)
    manifest=[]
    for p,b in sorted(files.items()):
        destination=cfg.get('source_config',cfg) if p.startswith('source/articles/') else cfg
        remote_path=github_path(destination,p) if target=='github' else cfg['remote_dir'].rstrip('/')+'/'+p
        repository=destination['owner']+'/'+destination['repo'] if target=='github' else ''
        manifest.append(dict(path=p,remote_path=remote_path,repository=repository,size=len(b),sha256=hashlib.sha256(b).hexdigest()))
    with LOCK:
        for old in list(PLANS):
            if PLANS[old]['state']!='running' and time.monotonic()-PLANS[old]['created']>1800: del PLANS[old]
        if sum(p['state'] in ('prepared','running') for p in PLANS.values())>=2:
            for old in list(PLANS):
                if PLANS[old]['state']=='prepared': del PLANS[old];break
            else: raise HTTPException(409,'送信中です。完了後に再実行してください')
        PLANS[job_id]=dict(footer_settings=footer_settings(settings()),google_analytics_id=settings().get('google_analytics_id',''),base_url=settings().get('base_url','').rstrip('/'),id=job_id,state='prepared',target=target,mode=mode,config=cfg,files=files,manifest=manifest,total=total,done=0,transfer=dict(phase='preparing',sent_bytes=0,total_bytes=0),current='',created=time.monotonic(),result=None,error=None)
    return status(job_id)

def status(job_id):
    with LOCK:
        item=PLANS.get(job_id)
        if not item: raise HTTPException(404,'送信確認の有効期限が切れました。対象を再確認してください')
        cfg=item['config']
        destination=f"{cfg['username']}@{cfg['host']}:{cfg['port']}{cfg['remote_dir']}" if item['target']=='ssh' else f"github.com/{cfg['owner']}/{cfg['repo']} / {cfg['branch']} / {cfg['directory'] or '(root)'}"
        if 'source_config' in cfg:
            source=cfg['source_config'];destination+=' (HTML) / '+source['owner']+'/'+source['repo']+' / '+source['branch']+' (記事原本)'
        return {k:item[k] for k in ('id','state','target','mode','manifest','total','done','current','result','error','transfer')}|dict(destination=destination,github_auth=('api' if any(c.get('transport','api')=='api' for c in [cfg]+([cfg['source_config']] if 'source_config' in cfg else [])) else 'ssh'))

def start(job_id, credentials, confirmed):
    if confirmed is not True: raise HTTPException(400,'送信対象を確認してから実行してください')
    if not isinstance(credentials,dict) or any(not isinstance(v,str) or len(v)>10000 for v in credentials.values()): raise HTTPException(422,'認証情報が不正です')
    with LOCK:
        item=PLANS.get(job_id)
        if not item or time.monotonic()-item['created']>1800: raise HTTPException(410,'送信確認の有効期限が切れました')
        if item['mode'] not in ('source','backup') and item.get('footer_settings',{})!=footer_settings(settings()):
            raise HTTPException(409,'フッター設定が変更されました。送信ファイルを再確認してください。')
        if item['mode'] not in ('source','backup') and item.get('google_analytics_id','')!=settings().get('google_analytics_id',''):
            raise HTTPException(409,'Google Analytics設定が変更されました。送信ファイルを再確認してください。')
        if item['mode'] not in ('source','backup') and item.get('base_url','')!=settings().get('base_url','').rstrip('/'):
            raise HTTPException(409,'公開先ベースURLが変更されました。送信ファイルを再確認してください。')
        if item['state']!='prepared': raise HTTPException(409,'この送信は既に実行済みです')
        item['state']='running'
        EXECUTOR.submit(_run,item,{k:v for k,v in credentials.items() if k in ('password','passphrase','token')})
    return status(job_id)

def _run(item, credentials):
    def progress(done,path,transfer=None):
        with LOCK:
            item.update(done=done,current=path)
            if transfer is not None: item['transfer']=transfer
    try:
        transport=upload_sftp if item['target']=='ssh' else upload_github
        if item['target']=='github' and item['mode']=='both':
            public={p:b for p,b in item['files'].items() if not p.startswith('source/articles/')}
            source={p:b for p,b in item['files'].items() if p.startswith('source/articles/')}
            first=transport(item['config'],public,credentials,progress)
            with LOCK: item['result']=dict(message='HTML用リポジトリへの反映は完了しました。',url=first.get('url',''))
            second=transport(item['config']['source_config'],source,credentials,lambda n,p:progress(len(public)+n,p))
            result=dict(message='別々の非公開リポジトリに反映しました。\nHTML: '+first['message']+'\n原本: '+second['message'],url=first.get('url',''),source_url=second.get('url',''))
        else:
            result=transport(item['config'],item['files'],credentials,progress)
        with LOCK: item.update(state='complete',result=result)
    except Exception as exc:
        message=str(exc) if isinstance(exc,PublishError) else '送信に失敗しました。接続先・権限・ネットワークを確認してください。'
        if item.get('result'): message='HTML用リポジトリは反映済みです。原本用の送信に失敗しました。 '+message
        with LOCK: item.update(state='failed',error=message)
    finally:
        credentials.clear()
        with LOCK: item['files']={}
