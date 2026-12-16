import json
import mimetypes
import shutil
import uuid
import logging
from html import escape
from html.parser import HTMLParser
from urllib.parse import unquote, urlparse
from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright
from fastapi import HTTPException
from app.config import ROOT, DATA, EXPORT, settings
from app.services.storage import LOCK, folder, read, safe, dump, atomic
from app.services.markdown_renderer import render
from app.services.file_operations import retry_io

def generation_stamp(article_updated_at=None):
    import hashlib
    from datetime import datetime, timezone, timedelta
    now=datetime.now(timezone(timedelta(hours=9)))
    asset_version=hashlib.sha256(b''.join((ROOT/'app/static/css'/name).read_bytes() for name in ('article.css','catalog.css','profile.css','print.css'))).hexdigest()[:12]
    result=dict(asset_version=asset_version,generated_at=now.strftime('%Y/%m/%d %H:%M'),generated_at_iso=now.isoformat(timespec='seconds'),software_version=json.loads((ROOT/'package.json').read_text('utf-8'))['version'])
    if article_updated_at:
        updated=datetime.fromisoformat(article_updated_at.replace('Z','+00:00'))
        if updated.tzinfo is None: updated=updated.replace(tzinfo=timezone(timedelta(hours=9)))
        updated=updated.astimezone(timezone(timedelta(hours=9)))
        result.update(article_updated=updated.strftime('%Y/%m/%d %H:%M'),article_updated_iso=updated.isoformat(timespec='seconds'))
    return result


LOGGER = logging.getLogger(__name__)

def cleanup_temporary(path):
    # Only owned temporary directories under EXPORT may be removed recursively.
    checked = safe(EXPORT, path.name)
    if checked.resolve() != path.resolve() or not path.name.startswith(('.stage-', '.previous-')):
        raise ValueError('Invalid export cleanup path')
    try:
        if checked.exists():
            retry_io(lambda: shutil.rmtree(checked))
    except OSError:
        LOGGER.warning('Temporary export cleanup deferred: %s', checked, exc_info=True)

def copy_assets(source, target, ignore=None):
    # Avoid copying directory timestamps/attributes: only file bytes are needed.
    target.mkdir(parents=True, exist_ok=True)
    entries = list(source.iterdir())
    excluded = set(ignore(str(source), [p.name for p in entries])) if ignore else set()
    for item in entries:
        if item.name in excluded:
            continue
        item = safe(source, item.name)
        dest = safe(target, item.name)
        if item.is_dir():
            copy_assets(item, dest, ignore)
        elif item.is_file():
            retry_io(lambda: shutil.copyfile(item, dest))

ENV = Environment(loader=FileSystemLoader(ROOT/'app/templates'), autoescape=select_autoescape())

class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = set()
    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ('src', 'href') and value and value.startswith(('img/', 'attachments/')):
                self.paths.add(unquote(value.split('#')[0].split('?')[0]))

def recover_exports():
    for name in ('.transaction.json', '.catalog-transaction.json'):
        recover_transaction(name)

def recover_transaction(name):
    """Complete a fully generated staged export after an interrupted directory swap."""
    record = safe(EXPORT, name)
    if not record.exists():
        return
    tx = json.loads(record.read_text('utf-8'))
    target, stage, old = (safe(EXPORT, tx[k]) for k in ('target','stage','old'))
    if stage.exists():
        if target.exists() and not old.exists():
            retry_io(lambda: target.rename(old))
        if not target.exists():
            retry_io(lambda: stage.rename(target))
    if not target.exists():
        if old.exists():
            old.rename(target)
        record.unlink()
        return
    if 'index' in tx:
        dump(EXPORT/'articles.json', tx['index'])
    for name,body in tx.get('site_files',{}).items():
        atomic(safe(EXPORT,name),body)
    record.unlink()
    if old.exists():
        cleanup_temporary(old)

def plan(aid, article=None):
    article = article or read(aid)
    from app.services.seo.metadata_generator import validate
    article['metadata']['seo']=validate(article['metadata'].get('seo',{}))
    rendered = render(article['markdown'], True, article['metadata'].get('publish_ai_details', False))
    refs = References()
    refs.feed(rendered['html'])
    public = article['metadata'].get('public_attachments', [])
    paths = sorted(p for p in refs.paths if p.startswith('img/') or p in public)
    seo=article['metadata'].get('seo',{})
    extra=[seo.get('cover_image'),seo.get('ogp_image')]
    extra += [d['path'] for d in seo.get('datasets',[]) if d['path'] in public]
    paths=sorted(set(paths)|{p for p in extra if p})
    for rel in paths:
        if not safe(folder(aid), rel).is_file():
            raise HTTPException(400, '参照ファイルがありません: ' + rel)
    return dict(files=paths, excluded=sorted(refs.paths-set(paths)), version=article['version'])

def pdf(stage, meta):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page()
            def route(req):
                parsed = urlparse(req.request.url)
                if parsed.netloc != 'journal.local':
                    return req.abort()
                rel = unquote(parsed.path.lstrip('/')) or 'print.html'
                try:
                    file = safe(stage, rel)
                    if not file.is_file():
                        return req.fulfill(status=404, body='Missing file')
                    req.fulfill(path=str(file), content_type=mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
                except HTTPException:
                    req.abort()
            page.route('**/*', route)
            page.goto('http://journal.local/print.html', wait_until='networkidle')
            page.evaluate('async () => { await window.articleReady; await document.fonts.ready; for(const d of document.querySelectorAll("details"))d.open=true; for(const i of document.images)i.loading="eager"; await Promise.all([...document.images].map(i=>i.decode())); }')
            page.pdf(path=str(stage/'article.pdf'), format='A4', landscape=bool(meta.get('landscape')),
                     print_background=True, display_header_footer=True,
                     header_template='<div style="font-size:8px;padding:0 16mm;width:100%;color:#666">'+escape(settings()['company']+' / '+meta['document_number'])+'</div>' if meta['pdf_template']=='technical-report' else '<span></span>',
                     footer_template='<div style="font-size:9px;text-align:center;width:100%"><span class="pageNumber"></span> / <span class="totalPages"></span></div>',
                     margin=dict(top='18mm', bottom='18mm', left='16mm', right='16mm'))
        finally:
            browser.close()

def export(aid, kind, version):
    with LOCK:
        recover_exports()
        article = read(aid)
        if version != article['version']:
            raise HTTPException(409, '記事が変更されました。公開対象を再確認してください。')
        manifest = plan(aid, article)
        meta = article['metadata']
        rendered = render(article['markdown'], True, meta.get('publish_ai_details', False))
        # Private attachment references become inert text; never leave accidental download links.
        import re
        rendered['html'] = re.sub(r'href="([^"]*)"',lambda m: '' if unquote(m[1].split('#')[0].split('?')[0]) in manifest['excluded'] else m[0],rendered['html'])
        EXPORT.mkdir(parents=True, exist_ok=True)
        target = safe(EXPORT, aid)
        stage = safe(EXPORT, '.stage-' + uuid.uuid4().hex)
        old = safe(EXPORT, '.previous-' + uuid.uuid4().hex)
        stage.mkdir()
        try:
            for rel in manifest['files']:
                dest = safe(stage, rel)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(safe(folder(aid), rel), dest)
            def vendor_filter(directory, names):
                if directory.endswith('files'):
                    return [n for n in names if not n.endswith('-400-normal.woff2')]
                return ['editor.js'] if 'editor.js' in names else []
            copy_assets(ROOT/'app/static/vendor', stage/'assets/vendor',ignore=vendor_filter)
            shutil.copy2(ROOT/'app/static/analytics.js', stage/'assets/analytics.js')
            shutil.copy2(ROOT/'app/static/css/article.css', stage/'assets/article.css')
            shutil.copy2(ROOT/'app/static/css/print.css', stage/'assets/print.css')
            logo = settings().get('logo', '')
            if logo:
                source = safe(ROOT/'app/static/branding', logo)
                if source.suffix.lower() not in ('.png','.jpg','.jpeg','.webp'):
                    raise HTTPException(400,'ロゴはPNG/JPEG/WebPを指定してください')
                shutil.copy2(source, stage/'assets'/source.name)
            from app.services.license_catalog import write_page
            write_page(stage,settings(),article=True)
            from app.services.seo.publication import build
            from app.services.seo.sitemap_generator import build as site_build,snapshots
            from app.services.seo.static_renderer import render as render_static
            rendered['html']=render_static(rendered['html'],stage)
            publication=build(article,rendered['html'],manifest,stage,kind,settings(),EXPORT)
            common = dict(**generation_stamp(meta['updated_at']),meta=meta, config=settings(), body=publication['body'], seo=publication['seo'],json_ld=publication['json_ld'], toc=rendered['toc'], has_x_posts=rendered.get('hasXPosts',False), has_maps=rendered.get('hasMaps',False),
                          has_pdf=kind in ('pdf','all'))
            (stage/'assets/vendor/article.js').unlink(missing_ok=True)
            (stage/'assets/vendor/article.js.LEGAL.txt').unlink(missing_ok=True)
            atomic(stage/'index.html', ENV.get_template('article.html').render(**common, printing=False))
            if kind in ('pdf','all'):
                if common['has_maps']:
                    from bs4 import BeautifulSoup
                    printable = BeautifulSoup(common['body'],'html.parser')
                    for frame in printable.select('.journal-map iframe'):
                        frame.decompose()
                    common['body'] = str(printable)
                atomic(stage/'print.html', ENV.get_template('article.html').render(**common, printing=True))
                pdf(stage, meta)
                (stage/'print.html').unlink()
            # Per-article committed output always comes from one source revision.
            dump(stage/'manifest.json', dict(version=article['version'], files=manifest['files']))
            dump(stage/'public-metadata.json', publication['snapshot'])
            site_files=site_build(snapshots(EXPORT,publication['snapshot']),settings())
            dump(EXPORT/'.transaction.json',dict(target=target.name,stage=stage.name,old=old.name,site_files=site_files))
            recover_transaction('.transaction.json')
            return dict(html=f'/export/{aid}/index.html',pdf=f'/export/{aid}/article.pdf' if kind in ('pdf','all') else None,files=manifest['files'])
        finally:
            if stage.exists() and not (EXPORT/'.transaction.json').exists():
                cleanup_temporary(stage)
