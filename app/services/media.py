import hashlib
import io
import uuid
from datetime import datetime
from PIL import Image, UnidentifiedImageError
from fastapi import HTTPException
from app.config import settings
from app.services.storage import folder, safe, atomic, read

def store(aid, data, name, image=False):
    if not data or len(data) > settings()['max_upload_mb'] * 1024 * 1024:
        raise HTTPException(413, 'ファイルが空か、サイズ上限を超えています')
    root = folder(aid)
    if image:
        try:
            with Image.open(io.BytesIO(data)) as im:
                fmt = im.format
                if fmt not in ('PNG', 'JPEG', 'WEBP'):
                    raise ValueError('PNG・JPEG・WebPのみ対応しています')
                im.verify()
            with Image.open(io.BytesIO(data)) as im:
                im.load()
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
            raise HTTPException(400, '有効な画像ではありません') from exc
        digest = hashlib.sha256(data).hexdigest()
        for p in safe(root, 'img').iterdir():
            p = safe(root, 'img/' + p.name)
            if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == digest:
                return dict(path='img/' + p.name, duplicate=True)
        name = datetime.now().strftime('%Y%m%d_%H%M%S_') + uuid.uuid4().hex[:8] + '.' + {'PNG':'png','JPEG':'jpg','WEBP':'webp'}[fmt]
        rel = 'img/' + name
    else:
        if '/' in name or '\\' in name:
            raise HTTPException(400, 'ファイル名が不正です')
        safe(root, 'attachments/' + name)
        # Keep a recognizable basename without overwriting an existing attachment.
        rel = 'attachments/' + uuid.uuid4().hex[:8] + '_' + name
    atomic(safe(root, rel), data)
    return dict(path=rel, duplicate=False)

def listing(aid, kind):
    article = read(aid)
    root = folder(aid)
    result = []
    for p in safe(root, kind).iterdir():
        p = safe(root, kind + '/' + p.name)
        if not p.is_file():
            continue
        rel = kind + '/' + p.name
        info = dict(name=p.name, path=rel, size=p.stat().st_size, used=rel in article['markdown'],
                    public=rel in article['metadata'].get('public_attachments', []))
        if kind == 'img':
            with Image.open(p) as im:
                info.update(width=im.width, height=im.height)
            info['sha256'] = hashlib.sha256(p.read_bytes()).hexdigest()
        result.append(info)
    return result
