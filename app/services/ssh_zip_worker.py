"""Standard-library worker executed by python3 on the SSH server."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import tempfile
import zipfile


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda:source.read(262144),b''): h.update(chunk)
    return h.digest()


def checked(root, relative):
    path=root
    for part in relative.parts:
        path=path/part
        if path.is_symlink(): raise ValueError('Symbolic link in destination')
    return path


def deploy(archive, root, expected):
    root=Path(os.path.abspath(root))
    checked(Path(root.anchor),root.relative_to(root.anchor))
    archive=Path(archive)
    if digest(archive).hex()!=expected: raise ValueError('Archive checksum mismatch')
    stage=Path(tempfile.mkdtemp(prefix='.an-stage-',dir=root))
    try:
        with zipfile.ZipFile(archive) as z:
            entries=z.infolist()
            if len(entries)>10000 or sum(i.file_size for i in entries)>256*1024*1024:
                raise ValueError('Archive exceeds limits')
            names=set()
            for item in entries:
                rel=PurePosixPath(item.filename)
                if (not rel.parts or rel.is_absolute() or any(p in ('.','..') for p in item.filename.split('/'))
                    or '\\' in item.filename or ':' in item.filename or item.is_dir()
                    or stat.S_ISLNK(item.external_attr>>16) or item.filename in names):
                    raise ValueError('Invalid archive member')
                names.add(item.filename)
                target=checked(root,rel)
                if target.exists() and not target.is_file(): raise ValueError('Destination is not a regular file')
                for parent in target.parents:
                    if parent==root: break
                    if parent.exists() and not parent.is_dir(): raise ValueError('Destination parent is not a directory')
                dest=stage.joinpath(*rel.parts)
                dest.parent.mkdir(parents=True,exist_ok=True)
                with z.open(item) as source,dest.open('xb') as output:
                    shutil.copyfileobj(source,output,262144)
                os.chmod(dest,0o644)
        uploaded=skipped=0
        order=sorted(names,key=lambda p:(p=='index.html',p.endswith(('.html','articles.json')),p))
        for name in order:
            rel=PurePosixPath(name)
            target=checked(root,rel)
            source=stage.joinpath(*rel.parts)
            if target.is_file() and target.stat().st_size==source.stat().st_size and digest(target)==digest(source):
                skipped+=1
            else:
                target.parent.mkdir(parents=True,exist_ok=True)
                checked(root,rel)
                os.replace(source,target)
                uploaded+=1
        return dict(uploaded=uploaded,skipped=skipped)
    finally:
        shutil.rmtree(stage)


if __name__=='__main__':
    try:
        print(json.dumps(deploy(*sys.argv[1:])))
    except Exception as exc:
        print(json.dumps(dict(error=type(exc).__name__)))
        sys.exit(1)
