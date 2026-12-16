"""Portable private snapshots. Credentials and installed software are excluded."""
import base64
import hashlib
import io
import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
import httpx
from app.config import DEFAULTS, ROOT, DATA, settings
from app.services import storage
from app.services.publisher import DEFAULTS as PUBLISH_DEFAULTS, get_config
from app.services.upload_transports import PublishError, upload_github, git_blob_sha

REMOTE_PATH = 'journal-backup/snapshot.zip'
MAX_ZIP = 95 * 1024 * 1024
MAX_BYTES = 256 * 1024 * 1024
MAX_FILES = 10000


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, indent=2).encode('utf-8')


def destination(name, root, data):
    if name in ('workspace/settings.json', 'workspace/publisher.json'):
        return storage.safe(data, name.split('/', 1)[1])
    if name.startswith(('workspace/articles/', 'workspace/backups/')):
        relative = name.split('/', 1)[1]
        if any(p.startswith('.') for p in relative.split('/')):
            raise PublishError('Hidden files are not allowed in snapshots.')
        return storage.safe(data, relative)
    if name.startswith('branding/'):
        filename = name.split('/', 1)[1]
        if '/' in filename or '\\' in filename or Path(filename).suffix.lower() not in ('.png','.jpg','.jpeg','.webp'):
            raise PublishError('Invalid branding image.')
        return storage.safe(root / 'app/static/branding', filename)
    raise PublishError('Unexpected snapshot path: ' + name)


def make_snapshot(root=ROOT, data=DATA, values=None, connection=None):
    values = settings() if values is None else values
    connection = get_config() if connection is None else connection
    # Only known app settings: never copy arbitrary config.toml or credentials.
    values = {key: values.get(key, default) for key, default in DEFAULTS.items()}
    connection = {kind: {key: connection.get(kind, {}).get(key, default)
                        for key, default in defaults.items()}
                  for kind, defaults in PUBLISH_DEFAULTS.items()}
    for kind in ('ssh','ssh_source'):
        connection[kind]['key_file'] = ''  # Local key paths are not portable.
    files = {'workspace/settings.json': json_bytes(values),
             'workspace/publisher.json': json_bytes(connection)}
    total = sum(map(len, files.values()))
    def add(name, content):
        nonlocal total
        total += len(content)
        if total > MAX_BYTES or len(files) >= MAX_FILES:
            raise PublishError('Snapshot exceeds 256 MB or 10000 files.')
        destination(name, root, data)
        files[name] = content
    for kind in ('articles', 'backups'):
        base = data / kind
        for item in sorted(base.rglob('*')):
            checked = storage.safe(base, item.relative_to(base).as_posix())
            if checked.name == '.pending.json':
                raise PublishError('Unfinished article save. Start then stop Journal before backup.')
            if any(p.startswith('.') for p in item.relative_to(base).parts):
                continue
            if checked.is_file():
                if checked.stat().st_size + total > MAX_BYTES:
                    raise PublishError('Snapshot exceeds 256 MB.')
                add('workspace/' + kind + '/' + item.relative_to(base).as_posix(), checked.read_bytes())
    for key in ('logo', 'profile_avatar', 'footer_banner'):
        filename = values.get(key)
        if filename:
            target = destination('branding/' + filename, root, data)
            if not target.is_file():
                raise PublishError('Referenced branding image is missing: ' + filename)
            if target.stat().st_size + total > MAX_BYTES:
                raise PublishError('Snapshot exceeds 256 MB.')
            add('branding/' + filename, target.read_bytes())
    manifest = dict(format='journal-engine-personal', schema=1,
                    created_at=datetime.now(timezone.utc).isoformat(),
                    files={name: hashlib.sha256(content).hexdigest() for name, content in files.items()})
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in sorted(files.items()):
            archive.writestr(name, content)
        archive.writestr('manifest.json', json_bytes(manifest))
    result = output.getvalue()
    if len(result) > MAX_ZIP:
        raise PublishError('Compressed snapshot exceeds GitHub backup limit (95 MB).')
    return result, len(files)


def unpack_snapshot(content, root, data):
    if len(content) > MAX_ZIP:
        raise PublishError('Snapshot exceeds 95 MB.')
    files = {}
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_FILES + 1 or sum(x.file_size for x in entries) > MAX_BYTES + 2*1024*1024:
            raise PublishError('Snapshot exceeds extraction limits.')
        names = [x.filename for x in entries]
        if len(names) != len(set(names)) or 'manifest.json' not in names:
            raise PublishError('Invalid snapshot manifest or duplicate paths.')
        for item in entries:
            if item.is_dir() or ((item.external_attr >> 16) & 0o170000) == 0o120000:
                raise PublishError('Snapshot links and directory entries are not allowed.')
            if item.filename != 'manifest.json':
                destination(item.filename, root, data)
        manifest = json.loads(archive.read('manifest.json'))
        if manifest.get('format') != 'journal-engine-personal' or manifest.get('schema') != 1:
            raise PublishError('Unsupported snapshot format.')
        hashes = manifest.get('files')
        if not isinstance(hashes, dict) or set(hashes) != set(names) - {'manifest.json'}:
            raise PublishError('Snapshot file list does not match manifest.')
        for name, digest in hashes.items():
            payload = archive.read(name)
            if hashlib.sha256(payload).hexdigest() != digest:
                raise PublishError('Snapshot checksum mismatch: ' + name)
            files[name] = payload
    return files


def inspect_snapshot(content, root=ROOT, data=DATA):
    files = unpack_snapshot(content, root, data)
    # Check all conflicts before writing anything. Fresh installs and exact retries are allowed.
    targets = {}
    for name in files:
        target = destination(name, root, data)
        normalized = str(target).casefold()
        if normalized in targets:
            raise PublishError('Snapshot has colliding file paths.')
        targets[normalized] = name
        if target.exists() and (not target.is_file() or target.read_bytes() != files[name]):
            raise PublishError('Existing personal data would be overwritten: ' + name + '. Restore into a fresh project folder.')
        for parent in target.parents:
            if parent.exists() and not parent.is_dir():
                raise PublishError('A file blocks the restore destination.')
    for filename in ('workspace/settings.json', 'workspace/publisher.json'):
        if filename not in files or not isinstance(json.loads(files[filename]), dict):
            raise PublishError('Snapshot settings are missing or invalid.')
    return files


def restore_snapshot(content, root=ROOT, data=DATA):
    files = inspect_snapshot(content, root, data)
    created = []
    try:
        for name, payload in files.items():
            target = destination(name, root, data)
            if target.exists():
                if not target.is_file() or target.read_bytes() != payload:
                    raise PublishError('Restore destination changed during restore.')
                continue
            # Exclusive creation prevents overwriting a concurrent writer.
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                created.append(target)
                stream.write(payload)
    except Exception:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise
    return len(files)


def repo_config(repository, branch):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise PublishError('Use --repo OWNER/PRIVATE_REPOSITORY.')
    if not branch or '..' in branch or any(ord(c) < 32 for c in branch):
        raise PublishError('Invalid branch.')
    owner, repo = repository.split('/')
    if owner in ('.','..') or repo in ('.','..'):
        raise PublishError('Invalid repository name.')
    return dict(owner=owner, repo=repo, branch=branch, directory='')


def send_snapshot(config, token, content, progress):
    return upload_github(config, {REMOTE_PATH: content}, {'token': token}, progress)


def receive_snapshot(config, token):
    root = f"/repos/{config['owner']}/{config['repo']}"
    with httpx.Client(base_url='https://api.github.com', timeout=120, follow_redirects=False,
                      headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json',
                               'X-GitHub-Api-Version': '2022-11-28'}) as client:
        def get(path, limit=2*1024*1024):
            chunks = []; size = 0
            with client.stream('GET', root + path) as response:
                if not response.is_success:
                    raise PublishError(f'GitHub HTTP {response.status_code}. Check repository, branch and token permissions.')
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > limit:
                        raise PublishError('GitHub response exceeds backup limits.')
                    chunks.append(chunk)
            return json.loads(b''.join(chunks))
        repository = get('')
        if repository.get('private') is not True or repository.get('visibility','private') != 'private':
            raise PublishError('Restore source must be a private repository.')
        # Resolve the branch through Contents, then download its immutable Git blob.
        entry = get('/contents/' + REMOTE_PATH + '?ref=' + quote(config['branch'], safe=''))
        if entry.get('type') != 'file' or entry.get('path') != REMOTE_PATH or entry.get('size', MAX_ZIP+1) > MAX_ZIP:
            raise PublishError('Invalid backup entry.')
        sha = entry.get('sha', '')
        if not re.fullmatch('[0-9a-f]{40}', sha):
            raise PublishError('Invalid Git blob hash.')
        blob = get('/git/blobs/' + sha, limit=MAX_ZIP*2)
        if blob.get('encoding') != 'base64':
            raise PublishError('Unsupported GitHub blob encoding.')
        payload = base64.b64decode(''.join(blob['content'].split()), validate=True)
        if len(payload) > MAX_ZIP or git_blob_sha(payload) != sha:
            raise PublishError('Downloaded backup checksum mismatch.')
        return payload
