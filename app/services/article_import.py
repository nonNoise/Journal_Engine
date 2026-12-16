"""Fetch a pinned GitHub revision and review article changes before applying."""
import hashlib
import json
import re
import secrets
import time
import zipfile

from fastapi import HTTPException
from app.config import DEFAULTS, settings
from app.services.site_settings import image_name, validate_settings
from app.services import github_ssh, personal_backup as backup, storage as store
from app.services.publisher import parse_github_url
from app.services.seo.metadata_generator import validate, public_path
from app.services.upload_transports import PublishError

plans = {}


def download(config, kind):
    with github_ssh.repository(config) as (git, _):
        git('fetch', '--depth=1', '--no-tags', 'origin', 'refs/heads/'+config['branch'])
        commit = git('rev-parse', 'FETCH_HEAD').decode().strip()
        path = backup.REMOTE_PATH if kind != 'source' else 'source/articles'
        listing = git('ls-tree', '-rlz', commit, '--', path)
        files = {}
        total = 0
        for entry in listing.split(b'\0'):
            if not entry:
                continue
            info, raw = entry.split(b'\t', 1)
            mode, obj, sha, size = info.decode().split()
            name = raw.decode('utf-8')
            if mode not in ('100644','100755') or obj != 'blob':
                raise PublishError('リンクやサブモジュールは取り込めません。')
            total += int(size)
            if total > backup.MAX_BYTES or len(files) >= backup.MAX_FILES:
                raise PublishError('記事データは256MB・10000ファイルまでです。')
            if kind != 'source':
                if name != path or total > backup.MAX_ZIP:
                    raise PublishError('バックアップZIPの形式またはサイズが不正です。')
                unpacked = backup.unpack_snapshot(git('cat-file','blob',sha), store.ROOT, store.DATA)
                return commit, unpacked
            files[name.removeprefix('source/articles/')] = git('cat-file','blob',sha)
        return commit, files


def group(files):
    if not files:
        raise PublishError('記事が見つかりません。送信時に使った形式とブランチを確認してください。')
    groups = {}
    names = set()
    for name, content in files.items():
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}/(?:article\.md|metadata\.json|(?:img|attachments)/[^./\\][^/\\]*)', name):
            raise PublishError('記事に対応していないファイルがあります。')
        store.safe(store.DATA/'articles', name)
        if name.casefold() in names:
            raise PublishError('大文字と小文字だけが異なるファイルがあります。')
        names.add(name.casefold())
        aid, rel = name.split('/',1)
        groups.setdefault(aid,{})[rel] = content
    for aid, entries in groups.items():
        entries['article.md'].decode('utf-8')
        meta = json.loads(entries['metadata.json'])
        if (not isinstance(meta,dict) or meta.get('id') != aid or meta.get('status') not in ('published','draft')
            or not all(isinstance(meta.get(k),str) for k in ('title','created_at','updated_at','category','emoji','author'))
            or not all(isinstance(meta.get(k),list) and all(isinstance(v,str) for v in meta[k]) for k in ('tags','public_attachments'))):
            raise PublishError('記事情報が不正です。'+aid)
        validate(meta.get('seo',{}))
    return groups


def inspect(groups):
    rows = []
    versions = {}
    paths = set()
    canonical = set()
    locals_by_id = {m['id']:m for m in store.articles()}
    for aid, entries in groups.items():
        meta = json.loads(entries['metadata.json'])
        base = store.safe(store.DATA/'articles', aid)
        if base.exists() and aid not in locals_by_id:
            raise HTTPException(409,'記事IDが既存のフォルダーと競合しています。')
        hashes = {}
        changed = False
        for rel, payload in entries.items():
            target = store.safe(base, rel)
            previous = target.read_bytes() if target.exists() else None
            hashes[rel] = hashlib.sha256(previous).digest() if previous is not None else None
            if previous != payload:
                if rel == 'metadata.json' and previous and json.loads(previous) == meta:
                    continue
                changed = True
        versions[aid] = hashes
        state = 'new' if aid not in locals_by_id else 'update' if changed else 'same'
        rows.append(dict(title=meta['title'], state=state, id=aid))
        locals_by_id[aid] = meta
    for meta in locals_by_id.values():
        path = public_path(meta)
        url = meta.get('seo',{}).get('canonical')
        if path in paths or (url and url in canonical):
            raise HTTPException(409,'公開URLが重複しています。記事のスラッグまたは正規URLを確認してください。')
        paths.add(path)
        if url:
            canonical.add(url)
    return rows, versions


SITE_FIELDS = ('company','author','subtitle','accent','logo','intro_eyebrow','intro_title',
               'intro_description','profile_enabled','profile_name','profile_bio','profile_avatar',
               'profile_github','profile_x','profile_website','profile_rss','footer_banner',
               'footer_banner_url','footer_banner_alt','footer_license_enabled','footer_license_label')


def prepare_site(snapshot):
    raw = json.loads(snapshot['workspace/settings.json'])
    if not isinstance(raw, dict) or not any(k in raw for k in SITE_FIELDS):
        raise PublishError('サイト設定が見つかりません。')
    current = settings()
    values = current.copy()
    images = {}
    for key in SITE_FIELDS:
        if key not in raw:
            continue
        value = raw[key]
        if type(value) is not type(DEFAULTS[key]):
            raise PublishError('サイト設定の形式が不正です。'+key)
        if key in ('logo','profile_avatar','footer_banner') and value:
            payload = snapshot.get('branding/'+value)
            if payload is None:
                raise PublishError('バックアップに画像がありません。'+key)
            value = image_name(payload)
            images[value] = payload
        values[key] = value
    validate_settings(values, store.ROOT, images)
    return current, values, images


def preview(data):
    owner, repo = parse_github_url(data.get('url'))
    branch, kind = data.get('branch'), data.get('kind')
    if not owner or kind not in ('source','backup','site','migration') or not isinstance(branch,str) or not re.fullmatch(r'[A-Za-z0-9_./-]{1,255}',branch):
        raise HTTPException(422,'GitHubのSSH URL・ブランチ・形式を指定してください。')
    try:
        commit, files = download(dict(owner=owner,repo=repo,branch=branch), kind)
        snapshot = files if kind != 'source' else {}
        if kind != 'source' and not snapshot:
            raise PublishError('journal-backup/snapshot.zip がありません。移行元で復元用バックアップを送信してください。')
        if kind != 'source':
            files = {k.removeprefix('workspace/articles/'):v for k,v in snapshot.items()
                     if k.startswith('workspace/articles/') and kind != 'site'}
        groups = {} if kind in ('site','migration') and not files else group(files)
        with store.LOCK:
            site = prepare_site(snapshot) if kind in ('site','migration') else None
            summary = None
            if site:
                before, after, images = site
                summary = dict(company=after['company'], profile=after['profile_name'],
                               images=len(images), changes=sum(before[k]!=after[k] for k in SITE_FIELDS),
                               logo=bool(after['logo']), avatar=bool(after['profile_avatar']), banner=bool(after['footer_banner']))
            rows, versions = inspect(groups) if groups else ([], {})
            key = secrets.token_urlsafe(24)
            plans.clear()
            plans[key] = (time.monotonic(), groups, versions, site)
        return dict(id=key, commit=commit, rows=rows, files=len(files), site=summary)
    except PublishError as exc:
        raise HTTPException(400,str(exc)) from exc
    except OSError as exc:
        if getattr(exc,'winerror',None) in (32,33):
            raise HTTPException(409,'ファイルが使用中です。同期処理などが終わってから再度読み込んでください。') from exc
        raise HTTPException(500,'ファイルを読み込めません。保存先のアクセス権と空き容量を確認してください。') from exc
    except zipfile.BadZipFile as exc:
        raise HTTPException(400,'バックアップZIPを開けません。復元用バックアップを再作成してください。') from exc
    except (KeyError,ValueError,TypeError,AttributeError) as exc:
        raise HTTPException(400,'記事またはバックアップの形式を確認してください。') from exc


def apply(data):
    with store.LOCK:
        plan = plans.pop(str(data.get('id')), None)
        if not plan or time.monotonic()-plan[0] > 1800:
            raise HTTPException(410,'確認期限が切れました。もう一度読み込んでください。')
        _, groups, versions, site = plan
        if site and (data.get('confirm_site') is not True or settings()!=site[0]):
            raise HTTPException(409,'サイト設定の上書きを再度確認してください。')
        rows, current = inspect(groups) if groups else ([], {})
        if current != versions:
            raise HTTPException(409,'確認後にローカル記事が変更されました。再度読み込んでください。')
        if data.get('confirmed') is not True or (any(r['state']=='update' for r in rows) and data.get('overwrite') is not True):
            raise HTTPException(409,'既存記事の更新を確認してください。')
        undo, created = [], []
        try:
            for row in rows:
                if row['state']=='same':
                    continue
                aid = row['id']
                base = store.safe(store.DATA/'articles',aid)
                if row['state']=='update':
                    store.backup(aid)
                for folder in (base,base/'img',base/'attachments'):
                    if not folder.exists():
                        folder.mkdir()
                        created.append(folder)
                for rel, payload in groups[aid].items():
                    target = store.safe(base,rel)
                    old = target.read_bytes() if target.exists() else None
                    if old != payload:
                        undo.append((target,old))
                        store.atomic(target,payload)
            if site:
                _, values, images = site
                for name, payload in images.items():
                    target = store.safe(store.ROOT/'app/static/branding',name)
                    if target.exists():
                        if target.read_bytes()!=payload:
                            raise HTTPException(409,'同名の画像と内容が異なります。')
                        continue
                    undo.append((target,None))
                    store.atomic(target,payload)
                target = store.safe(store.DATA,'settings.json')
                undo.append((target,target.read_bytes() if target.exists() else None))
                store.dump(target,values)
        except Exception:
            for target,old in reversed(undo):
                if old is None:
                    target.unlink(missing_ok=True)
                else:
                    store.atomic(target,old)
            for folder in reversed(created):
                folder.rmdir()
            raise
        return dict(count=sum(row['state']!='same' for row in rows))
