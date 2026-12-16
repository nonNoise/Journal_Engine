"""Portable article storage. One process, serialized commits, durable recovery records."""
import hashlib
import json
import os
import re
import shutil
import threading
import uuid
from datetime import datetime
from pathlib import Path
from fastapi import HTTPException
from app.config import DATA, EXPORT, ROOT, settings
from app.services.file_operations import retry_io

LOCK = threading.RLock()
RESERVED = re.compile(r'^(con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\.|$)', re.I)

def now():
    return datetime.now().astimezone().isoformat(timespec='microseconds')

def safe(root, name):
    root = Path(root)
    parts = name.replace('\\', '/').split('/')
    if not name or any(p in ('', '.', '..') or RESERVED.match(p) or p.endswith((' ', '.')) or re.search(r'[<>:"|?*\x00-\x1f]', p) for p in parts):
        raise HTTPException(400, '不正なファイルパスです')
    candidate = root.joinpath(*parts)
    for p in [root, candidate, *candidate.parents]:
        if p.is_symlink() or (hasattr(p, 'is_junction') and p.is_junction()):
            raise HTTPException(400, 'リンクされたフォルダーは使用できません')
    if not candidate.resolve().is_relative_to(root.resolve()):
        raise HTTPException(400, '管理領域外のパスです')
    return candidate

def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Keep temp names short: long imported logo names can exceed Windows MAX_PATH.
    temp = path.with_name('.tmp-' + uuid.uuid4().hex)
    try:
        with temp.open('wb') as f:
            f.write(content if isinstance(content, bytes) else content.encode('utf-8'))
            f.flush()
            os.fsync(f.fileno())
        retry_io(lambda: os.replace(temp, path))
    finally:
        temp.unlink(missing_ok=True)

def dump(path, value):
    atomic(path, json.dumps(value, ensure_ascii=False, indent=2))

def folder(aid):
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}', aid):
        raise HTTPException(400, '不正な記事IDです')
    path = safe(DATA / 'articles', aid)
    if not path.is_dir():
        raise HTTPException(404, '記事が見つかりません')
    return path

def recover(path):
    pending = safe(path, '.pending.json')
    if pending.exists():
        value = json.loads(pending.read_text('utf-8'))
        atomic(safe(path, 'article.md'), value['markdown'])
        dump(safe(path, 'metadata.json'), value['metadata'])
        pending.unlink()

def read(aid):
    with LOCK:
        path = folder(aid)
        recover(path)
        md = safe(path, 'article.md').read_text('utf-8')
        meta = json.loads(safe(path, 'metadata.json').read_text('utf-8'))
        from app.services.seo.metadata_generator import defaults
        meta['seo']=defaults(meta)
        version = hashlib.sha256((md + json.dumps(meta, sort_keys=True)).encode()).hexdigest()
        return dict(markdown=md, metadata=meta, version=version)

TEMPLATE_NAMES = {'journal':'技術日誌','experiment':'実験・計測記録',
                  'hardware':'ハードウェア開発','software':'ソフトウェア開発'}


def article_templates():
    items = []
    for personal, folder in ((False, ROOT/'app/article_templates'), (True, DATA/'templates')):
        for path in sorted(folder.glob('*'), key=lambda p: p.name.casefold()):
            if path.name.startswith('.') or path.suffix.lower() != '.md':
                continue
            try:
                file = safe(folder, path.name)
                if not file.is_file():
                    continue
                markdown = file.read_text('utf-8-sig')
            except (HTTPException, OSError, UnicodeError):
                continue
            key = 'personal/'+path.name if personal else path.stem
            label = path.stem+'（個人用）' if personal else TEMPLATE_NAMES.get(key,key)
            items.append(dict(id=key, label=label, markdown=markdown))
    return items


def create(title='無題の記事', template='journal'):
    with LOCK:
        md = next((t['markdown'] for t in article_templates() if t['id']==template), None)
        if md is None:
            if template != 'journal':
                raise HTTPException(422,'テンプレートを読み込めません。新規記事を開き直してください。')
            md = ''
        aid = datetime.now().strftime('%Y%m%d-') + uuid.uuid4().hex[:10]
        path = safe(DATA / 'articles', aid)
        path.mkdir(parents=True)
        (path / 'img').mkdir()
        (path / 'attachments').mkdir()
        meta = dict(schema_version=1, id=aid, title=title, emoji='📝', author=settings()['author'],
                    created_at=now(), updated_at=now(), category='', tags=[], status='draft',
                    document_number='AN-' + aid, revision='1.0', pdf_template='technical-report',
                    html_template='zenn', public_attachments=[], publish_ai_details=False,
                    landscape=False, cover=False, abstract='', affiliation='')
        atomic(path / 'article.md', md)
        dump(path / 'metadata.json', meta)
        return read(aid)

def backup(aid):
    path = folder(aid)
    dest = safe(DATA / 'backups', aid + '/' + datetime.now().strftime('%Y%m%d_%H%M%S_') + uuid.uuid4().hex[:8])
    # Copy only checked regular files; never follow user-created filesystem links.
    for item in path.rglob('*'):
        checked = safe(path, item.relative_to(path).as_posix())
        if checked.is_file() and not checked.name.startswith('.'):
            target = dest / item.relative_to(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(checked, target)
    return dest.name

def save(aid, markdown, metadata, version):
    with LOCK:
        old = read(aid)
        if version != old['version']:
            raise HTTPException(409, '別タブまたは外部で変更されました。本文を退避して記事を開き直してください。')
        backup(aid)
        meta = old['metadata'] | {k:v for k,v in metadata.items() if k in old['metadata'] and k not in ('id','created_at','schema_version','updated_at')}
        from app.services.seo.metadata_generator import validate,public_path
        meta['seo']=validate(meta['seo'])
        for other in (DATA/'articles').iterdir():
            if other.name==aid or not other.is_dir() or other.name.startswith('.'): continue
            other_meta=read(other.name)['metadata']
            if public_path(other_meta)==public_path(meta) or (meta['seo']['canonical'] and meta['seo']['canonical']==other_meta['seo']['canonical']):
                raise HTTPException(422,'別記事と公開URLが重複しています')
        for key in ('title','emoji','author','category','document_number','revision','affiliation','abstract'):
            if not isinstance(meta[key],str) or len(meta[key]) > 10000:
                raise HTTPException(422,'文書情報の形式が不正です: '+key)
        for key in ('tags','public_attachments'):
            if not isinstance(meta[key],list) or not all(isinstance(x,str) for x in meta[key]):
                raise HTTPException(422,'一覧の形式が不正です: '+key)
        if meta['status'] not in ('draft','published') or meta['pdf_template'] not in ('journal','technical-report','research'):
            raise HTTPException(422,'文書の状態またはテンプレートが不正です')
        if markdown==old['markdown'] and meta==old['metadata']: return old
        meta['updated_at'] = now()
        path = folder(aid)
        dump(safe(path, '.pending.json'), dict(markdown=markdown, metadata=meta))
        recover(path)
        from app.services.seo.sitemap_generator import refresh
        refresh()
        return read(aid)

def articles():
    root = DATA / 'articles'
    root.mkdir(parents=True, exist_ok=True)
    result = []
    with LOCK:
        for p in root.iterdir():
            if p.is_dir() and not p.name.startswith('.'):
                value = read(p.name)
                meta = value['metadata']
                out = EXPORT / p.name
                result.append(meta | dict(html_exists=(out/'index.html').exists(), pdf_exists=(out/'article.pdf').exists()))
    return sorted(result, key=lambda a: a['updated_at'], reverse=True)
