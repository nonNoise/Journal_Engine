import json
import os
import re
import secrets
import shutil
import sys
import uuid
from pathlib import Path
from contextlib import asynccontextmanager
from urllib.parse import urlparse
from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Body
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from app.config import ROOT, DATA, EXPORT, settings
from app.services import storage as s, media, exporter
from app.services.markdown_renderer import render

@asynccontextmanager
async def lifespan(app):
    exporter.recover_exports()
    yield

app = FastAPI(title='ArtifactNoise Engineering Journal', docs_url=None, redoc_url=None, lifespan=lifespan)
TOKEN = secrets.token_urlsafe(32)
SHUTDOWN_TOKEN = os.environ.get('AN_SHUTDOWN_TOKEN', secrets.token_urlsafe(32))
INSTANCE_ID = os.environ.get('AN_INSTANCE_ID', secrets.token_hex(16))

@app.middleware('http')
async def local_only(request: Request, call_next):
    host = request.headers.get('host','')
    parsed = urlparse('http://' + host)
    if parsed.hostname not in ('127.0.0.1','localhost','testserver'):
        return JSONResponse({'detail':'Host rejected'},403)
    origin = request.headers.get('origin')
    if origin and origin != 'http://' + host:
        return JSONResponse({'detail':'Origin rejected'},403)
    if request.headers.get('sec-fetch-site') == 'cross-site':
        return JSONResponse({'detail':'Cross-site request rejected'},403)
    if request.method not in ('GET','HEAD','OPTIONS') and request.url.path != '/api/shutdown':
        if request.headers.get('x-journal-token') != TOKEN:
            return JSONResponse({'detail':'操作トークンが無効です。再読み込みしてください。'},403)
    try:
        if int(request.headers.get('content-length','0')) > (settings()['max_upload_mb']+2)*1024*1024:
            return JSONResponse({'detail':'ファイルサイズ上限を超えました'},413)
    except ValueError:
        return JSONResponse({'detail':'Invalid content length'},400)
    response = await call_next(request)
    if request.url.path=='/' or request.url.path.startswith(('/api/','/static/')): response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    return response

@app.exception_handler(RuntimeError)
async def runtime_error(request, exc):
    return JSONResponse({'detail':str(exc)},500)

@app.get('/')
def index():
    return FileResponse(ROOT/'app/templates/editor.html')

@app.get('/api/session')
def session():
    import hashlib
    version=json.loads((ROOT/'package.json').read_text('utf-8'))['version']
    info=ROOT/'app/static/vendor/build-info.json'
    built_at=json.loads(info.read_text('utf-8')).get('built_at','') if info.is_file() else ''
    digest=hashlib.sha256()
    paths=[ROOT/'app/static/vendor/editor.js']+sorted((ROOT/'app').rglob('*.py'))+sorted((ROOT/'app/templates').glob('*.html'))
    for path in paths:
        if path.is_file(): digest.update(path.read_bytes())
    return dict(token=TOKEN, settings=settings(), instance=INSTANCE_ID,
                app_info=dict(version=version,updated_at=built_at,build=digest.hexdigest()[:8],root=str(ROOT),data=str(DATA)))

@app.get('/api/trash')
def trash():
    root=s.safe(DATA,'trash')
    if not root.exists(): return []
    result=[]
    for p in root.iterdir():
        path=s.safe(root,p.name)
        if path.is_dir():
            meta=json.loads(s.safe(path,'metadata.json').read_text('utf-8'))
            result.append(dict(name=p.name,title=meta['title']))
    return result

@app.post('/api/trash/{name}/restore')
def restore_trash(name: str):
    with s.LOCK:
        path=s.safe(DATA,'trash/'+name)
        if not path.is_dir(): raise HTTPException(404,'記事がありません')
        meta=json.loads(s.safe(path,'metadata.json').read_text('utf-8'))
        dest=s.safe(DATA,'articles/'+meta['id'])
        if dest.exists(): raise HTTPException(409,'同じIDの記事が既にあります')
        path.rename(dest)
        from app.services.seo.sitemap_generator import refresh
        refresh()
        return dict(id=meta['id'])

@app.get('/api/articles')
def list_articles():
    return s.articles()

@app.post('/api/articles')
def create(data: dict=Body(default={})):
    return s.create(str(data.get('title','無題の記事')),data.get('template','journal'))

@app.get('/api/articles/{aid}')
def get_article(aid: str):
    return s.read(aid)

@app.put('/api/articles/{aid}')
def save_article(aid: str, data: dict=Body(...)):
    if not isinstance(data.get('markdown'),str) or not isinstance(data.get('metadata'),dict):
        raise HTTPException(422,'記事の形式が不正です')
    if len(data['markdown'])>2_000_000:
        raise HTTPException(413,'記事が大きすぎます')
    return s.save(aid,data['markdown'],data['metadata'],data.get('version'))

@app.delete('/api/articles/{aid}')
def delete_article(aid: str):
    with s.LOCK:
        path=s.folder(aid)
        trash=s.safe(DATA,'trash/'+aid+'-'+uuid.uuid4().hex[:8])
        trash.parent.mkdir(parents=True,exist_ok=True)
        path.rename(trash)
        from app.services.seo.sitemap_generator import refresh
        refresh()
    return dict(ok=True)

@app.post('/api/articles/{aid}/duplicate')
def duplicate(aid: str):
    with s.LOCK:
        old=s.read(aid)
        new=s.create(old['metadata']['title']+'（複製）')
        nid=new['metadata']['id']
        for kind in ('img','attachments'):
            for item in s.safe(s.folder(aid),kind).iterdir():
                item=s.safe(s.folder(aid),kind+'/'+item.name)
                if item.is_file(): shutil.copy2(item,s.safe(s.folder(nid),kind+'/'+item.name))
        return s.save(nid,old['markdown'],old['metadata']|{'status':'draft','seo':old['metadata']['seo']|{'slug':'','canonical':''}},new['version'])

@app.post('/api/articles/{aid}/open-folder')
def open_folder(aid: str):
    path=s.folder(aid)
    if sys.platform=='win32': os.startfile(path)
    return dict(path=str(path))

@app.post('/api/articles/{aid}/preview')
def preview(aid: str, data: dict=Body(...)):
    s.folder(aid)
    return render(data.get('markdown',''))

@app.post('/api/articles/{aid}/images')
async def upload_image(aid: str, file: UploadFile=File(...)):
    data=await file.read(settings()['max_upload_mb']*1024*1024+1)
    with s.LOCK: return media.store(aid,data,file.filename or 'image.png',True)

@app.post('/api/articles/{aid}/attachments')
async def upload_attachment(aid: str, file: UploadFile=File(...)):
    data=await file.read(settings()['max_upload_mb']*1024*1024+1)
    with s.LOCK: return media.store(aid,data,file.filename or 'file.bin')

@app.get('/api/articles/{aid}/images')
def images(aid: str): return media.listing(aid,'img')

@app.get('/api/articles/{aid}/attachments')
def attachments(aid: str): return media.listing(aid,'attachments')

@app.delete('/api/articles/{aid}/assets/{path:path}')
def delete_asset(aid: str,path: str,force: bool=False):
    with s.LOCK:
        if not path.startswith(('img/','attachments/')): raise HTTPException(400,'Invalid asset')
        article=s.read(aid)
        if path in article['markdown'] and not force: raise HTTPException(409,'使用中のファイルです')
        s.backup(aid)
        s.safe(s.folder(aid),path).unlink(missing_ok=True)
    return dict(ok=True)

@app.get('/api/articles/{aid}/assets/{path:path}')
def asset(aid: str,path: str):
    if not path.startswith(('img/','attachments/')): raise HTTPException(400,'Invalid asset')
    file=s.safe(s.folder(aid),path)
    if not file.is_file(): raise HTTPException(404,'ファイルがありません')
    if path.startswith('attachments/'):
        return FileResponse(file,filename=file.name,media_type='application/octet-stream')
    return FileResponse(file)

@app.get('/api/articles/{aid}/export-plan')
def export_plan(aid: str): return exporter.plan(aid)

@app.post('/api/articles/{aid}/export/{kind}')
def export_article(aid: str,kind: str,data: dict=Body(...)):
    if kind not in ('html','pdf','all'): raise HTTPException(400,'Unknown export')
    try:
        return exporter.export(aid,kind,data.get('version'))
    except HTTPException:
        raise
    except Exception as exc:
        import logging
        logging.getLogger(__name__).exception('Export failed for %s (%s)', aid, kind)
        message = '出力ファイルが使用中です。少し待って再実行してください。' if isinstance(exc, PermissionError) else '出力に失敗しました。詳細は .runtime/server.log を確認してください。'
        raise HTTPException(500, message) from exc

@app.get('/api/articles/{aid}/backups')
def backups(aid: str):
    s.folder(aid)
    root=s.safe(DATA,'backups/'+aid)
    return sorted([p.name for p in root.iterdir() if p.is_dir()],reverse=True) if root.exists() else []

@app.post('/api/articles/{aid}/restore/{name}')
def restore(aid: str,name: str,data: dict=Body(...)):
    with s.LOCK:
        old=s.read(aid)
        if old['version']!=data.get('version'): raise HTTPException(409,'記事が変更されています')
        src=s.safe(DATA,'backups/'+aid+'/'+name)
        if not src.is_dir(): raise HTTPException(404,'バックアップがありません')
        md=s.safe(src,'article.md').read_text('utf-8')
        meta=json.loads(s.safe(src,'metadata.json').read_text('utf-8'))
        s.backup(aid)
        for kind in ('img','attachments'):
            for item in s.safe(src,kind).glob('*'):
                checked=s.safe(src,kind+'/'+item.name)
                if checked.is_file(): s.atomic(s.safe(s.folder(aid),kind+'/'+item.name),checked.read_bytes())
        return s.save(aid,md,meta,old['version'])

@app.get('/api/templates')
def templates():
    return [dict(id=p.stem,markdown=p.read_text('utf-8')) for p in (ROOT/'app/article_templates').glob('*.md')]

@app.post('/api/catalog/export/{kind}')
def export_catalog(kind: str, data: dict=Body(...)):
    from app.services.catalog_exporter import export_catalog as generate
    try:
        return generate(kind,data.get('ids'))
    except HTTPException:
        raise
    except Exception as exc:
        import logging
        logging.getLogger(__name__).exception('Catalog export failed')
        raise HTTPException(500,'記事一覧の出力に失敗しました。少し待って再実行してください。詳細は .runtime/server.log を確認してください。') from exc

@app.post('/api/import/preview')
def import_preview(data: dict=Body(...)):
    from app.services.article_import import preview
    return preview(data)


@app.post('/api/import/apply')
def import_apply(data: dict=Body(...)):
    from app.services.article_import import apply
    return apply(data)


@app.post('/api/site/export')
def export_site():
    from app.services.batch_exporter import export_all
    try:
        return export_all()
    except HTTPException:
        raise
    except Exception as exc:
        import logging
        logging.getLogger(__name__).exception('Full site export failed')
        raise HTTPException(500,'一括出力に失敗しました。一部の記事は出力済みの場合があります。原因を解消して一括出力を再実行してください。詳細は .runtime/server.log を確認してください。') from exc

@app.post('/api/publisher/plan-all')
def publisher_plan_all(data: dict=Body(...)):
    from app.services.publisher import prepare_all
    return prepare_all(data)

@app.get('/api/settings')
def get_settings(): return settings()

@app.get('/api/publisher/config')
def publisher_config():
    from app.services.publisher import get_config
    return get_config()

@app.post('/api/articles/{aid}/seo-diagnosis')
def seo_diagnosis(aid: str):
    from app.services.seo.publication import prepare_body,related
    from app.services.seo.metadata_generator import generate
    from app.services.seo.seo_validator import diagnose
    from app.services.seo.sitemap_generator import snapshots
    with s.LOCK:
        article=s.read(aid);manifest=exporter.plan(aid,article)
        html=render(article['markdown'],True,article['metadata'].get('publish_ai_details',False))['html']
        soup,images=prepare_body(article,html,manifest)
        seo=generate(article['metadata'],soup,settings())
        records=snapshots(EXPORT)
        return dict(seo=seo,report=diagnose(article['metadata'],seo,soup,s.folder(aid),records),related=[r['title'] for r in related(article['metadata'],records)])

@app.post('/api/articles/{aid}/publication-check')
def publication_check(aid: str):
    from app.services.seo.publication_checker import check
    s.folder(aid)
    return check(aid)

@app.post('/api/seo/verification')
def generate_verification(data: dict=Body(...)):
    from app.services.seo.verification import generate
    return generate(data.get('service'),data.get('token'))

@app.get('/api/seo/verification/{name}')
def download_verification(name: str):
    if not (re.fullmatch(r'google[A-Za-z0-9_-]+\.html',name) or name=='BingSiteAuth.xml'): raise HTTPException(404,'確認ファイルがありません')
    file=s.safe(s.DATA.parent/'reports/site',name)
    if not file.is_file(): raise HTTPException(404,'確認ファイルがありません')
    return FileResponse(file,filename=name,media_type='application/octet-stream')

@app.put('/api/publisher/config')
def publisher_config_save(data: dict=Body(...)):
    from app.services.publisher import save_config
    return save_config(data)

@app.post('/api/publisher/ssh-fingerprint')
def publisher_fingerprint(data: dict=Body(...)):
    from app.services.publisher import ssh_fingerprint
    return ssh_fingerprint(data)

@app.post('/api/publisher/plan')
def publisher_plan(data: dict=Body(...)):
    from app.services.publisher import prepare
    return prepare(data)

@app.post('/api/publisher/run/{job_id}')
def publisher_run(job_id: str, data: dict=Body(...)):
    from app.services.publisher import start
    return start(job_id,data.get('credentials',{}),data.get('confirmed'))

@app.get('/api/publisher/jobs/{job_id}')
def publisher_status(job_id: str):
    from app.services.publisher import status
    return status(job_id)

@app.post('/api/settings/logo')
async def import_logo(file: UploadFile=File(...)):
    import hashlib
    import io
    from PIL import Image, UnidentifiedImageError
    data = await file.read(10 * 1024 * 1024 + 1)
    if not data or len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, 'ロゴ画像は10MB以下で指定してください')
    try:
        with Image.open(io.BytesIO(data)) as image:
            fmt = image.format
            if fmt not in ('PNG','JPEG','WEBP'):
                raise ValueError('Unsupported image')
            image.verify()
        with Image.open(io.BytesIO(data)) as image:
            image.load()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise HTTPException(400, '有効なPNG・JPEG・WebP画像を選択してください') from exc
    name = 'logo-' + hashlib.sha256(data).hexdigest() + '.' + {'PNG':'png','JPEG':'jpg','WEBP':'webp'}[fmt]
    with s.LOCK:
        s.atomic(s.safe(ROOT/'app/static/branding', name), data)
    return dict(logo=name)

@app.put('/api/settings')
def put_settings(data: dict=Body(...)):
    values=settings() | {k:v for k,v in data.items() if k in settings()}
    if not isinstance(values['footer_license_enabled'],bool): raise HTTPException(422,'ライセンスリンク表示の指定が不正です')
    for key,limit in (('footer_banner',200),('footer_banner_url',2000),('footer_banner_alt',200),('footer_license_label',80)):
        if not isinstance(values[key],str) or len(values[key])>limit: raise HTTPException(422,'フッター設定が不正です')
    banner=values['footer_banner']
    if banner:
        if '/' in banner or '\\' in banner: raise HTTPException(422,'バナー画像は参照して取り込んでください')
        file=s.safe(ROOT/'app/static/branding',banner)
        if file.suffix.lower() not in ('.png','.jpg','.jpeg','.webp') or not file.is_file(): raise HTTPException(422,'バナー画像は参照して取り込んでください')
    link=values['footer_banner_url']
    parsed=urlparse(link)
    if link and (parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password or any(c.isspace() for c in link)):
        raise HTTPException(422,'バナーのリンク先はhttp/httpsのURLで指定してください')
    analytics=values['google_analytics_id']
    if not isinstance(analytics,str) or len(analytics)>20000: raise HTTPException(422,'Google Analyticsの設定が不正です')
    analytics=analytics.strip()
    if analytics:
        ids=set(re.findall(r'\b(?:GTM|G)-[A-Z0-9]{4,32}\b',analytics))
        if len(ids)!=1: raise HTTPException(422,'G-またはGTM-で始まるIDを1つ、またはそのIDを含む設置コードを貼り付けてください')
        analytics=ids.pop()
    values['google_analytics_id']=analytics
    if not isinstance(values['profile_enabled'],bool):
        raise HTTPException(422,'プロフィール表示の指定が不正です')
    for key, limit in (('profile_name',120),('profile_bio',2000)):
        if not isinstance(values[key],str) or len(values[key])>limit:
            raise HTTPException(422,f'プロフィールは名前120文字・自己紹介2000文字以内で入力してください')
    for key in ('profile_github','profile_x','profile_website','profile_rss'):
        value=values[key]
        if not isinstance(value,str) or len(value)>2000:
            raise HTTPException(422,'プロフィールのURLが不正です')
        parsed=urlparse(value)
        if value and (parsed.scheme not in ('https','http') or not parsed.hostname or parsed.username or parsed.password):
            raise HTTPException(422,'プロフィールのリンクはhttp/httpsの完全なURLで指定してください')
    avatar=values['profile_avatar']
    if not isinstance(avatar,str): raise HTTPException(422,'プロフィール画像が不正です')
    if avatar:
        if '/' in avatar or '\\' in avatar: raise HTTPException(422,'プロフィール画像はファイル名のみ指定してください')
        image=s.safe(ROOT/'app/static/branding',avatar)
        if image.suffix.lower() not in ('.png','.jpg','.jpeg','.webp') or not image.is_file():
            raise HTTPException(422,'プロフィール画像を参照して取り込んでください')
    if not isinstance(values['subtitle'],str) or len(values['subtitle']) > 120:
        raise HTTPException(422,'サブタイトルは120文字以内で入力してください')
    for key, label, limit in (('intro_eyebrow','記事一覧の英字見出し',120),('intro_title','記事一覧のメイン見出し',200),('intro_description','記事一覧の説明文',1000)):
        if not isinstance(values[key],str) or len(values[key]) > limit:
            raise HTTPException(422,f'{label}は{limit}文字以内で入力してください')
    if not isinstance(values['port'],int) or not 1024<=values['port']<=65535: raise HTTPException(422,'Invalid port')
    if not isinstance(values['autosave_seconds'],int) or not 1<=values['autosave_seconds']<=300: raise HTTPException(422,'Invalid autosave')
    if not isinstance(values['max_upload_mb'],int) or not 1<=values['max_upload_mb']<=500: raise HTTPException(422,'Invalid size')
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',values['accent']): raise HTTPException(422,'Invalid color')
    if values['logo']:
        if '/' in values['logo'] or '\\' in values['logo']: raise HTTPException(422,'ロゴはファイル名のみ指定してください')
        logo=s.safe(ROOT/'app/static/branding',values['logo'])
        if logo.suffix.lower() not in ('.png','.jpg','.jpeg','.webp') or not logo.is_file(): raise HTTPException(422,'app/static/brandingにロゴ画像を置いてください')
    for key in ('back_url','base_url'):
        if values[key] and urlparse(values[key]).scheme not in ('http','https'): raise HTTPException(422,'URLはhttp/httpsを指定してください')
    s.dump(s.safe(DATA,'settings.json'),values)
    return values

@app.post('/api/shutdown')
def shutdown(request: Request):
    if request.headers.get('x-shutdown-token')!=SHUTDOWN_TOKEN: raise HTTPException(403,'Not authorized')
    import threading
    threading.Timer(0.5,lambda: os._exit(0)).start()
    return dict(ok=True)

@app.get('/export/{path:path}')
def exported(path: str):
    if any(part.startswith('.') for part in path.replace('\\','/').split('/')): raise HTTPException(404,'出力がありません')
    file=s.safe(EXPORT,path)
    if not file.is_file(): raise HTTPException(404,'出力がありません')
    if '/attachments/' in path: return FileResponse(file,filename=file.name,media_type='application/octet-stream')
    return FileResponse(file)

app.mount('/static',StaticFiles(directory=ROOT/'app/static'),name='static')
