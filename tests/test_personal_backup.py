import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path
import httpx
import pytest
from fastapi import HTTPException
from app.services import personal_backup as backup
from app.services.upload_transports import PublishError, git_blob_sha


def source(tmp_path):
    root=tmp_path/'source';data=root/'workspace'
    article=data/'articles/test-article';article.mkdir(parents=True)
    (article/'article.md').write_text('# Test\n日本語の記事','utf-8')
    (article/'metadata.json').write_text('{"id":"test-article","status":"draft"}','utf-8')
    (article/'img').mkdir();(article/'img/pic.png').write_bytes(b'image')
    history=data/'backups/test-article/revision';history.mkdir(parents=True)
    (history/'article.md').write_text('old','utf-8')
    branding=root/'app/static/branding';branding.mkdir(parents=True)
    (branding/'logo.png').write_bytes(b'logo')
    (branding/'unused.png').write_bytes(b'unused')
    (root/'config.toml').write_text('password="do-not-copy"','utf-8')
    (data/'unknown-secret.txt').write_text('do-not-copy','utf-8')
    payload,count=backup.make_snapshot(root,data,{'logo':'logo.png','company':'Test','password':'do-not-copy'},
                                       {'ssh':{'password':'do-not-copy','key_file':'C:/secret/key'}})
    return root,data,payload,count


def test_roundtrip_includes_history_and_settings_excludes_credentials(tmp_path):
    root,data,payload,count=source(tmp_path)
    dest=tmp_path/'restored';workspace=dest/'workspace'
    assert backup.restore_snapshot(payload,dest,workspace)==count
    assert (workspace/'articles/test-article/article.md').read_text('utf-8')=='# Test\n日本語の記事'
    assert (workspace/'backups/test-article/revision/article.md').read_text()=='old'
    assert (dest/'app/static/branding/logo.png').read_bytes()==b'logo'
    assert not (dest/'app/static/branding/unused.png').exists()
    assert not (dest/'config.toml').exists()
    assert not (workspace/'unknown-secret.txt').exists()
    settings=json.loads((workspace/'settings.json').read_text('utf-8'))
    connection=json.loads((workspace/'publisher.json').read_text('utf-8'))
    assert settings['company']=='Test' and 'password' not in settings
    assert connection['ssh']['key_file']=='' and 'password' not in connection['ssh']
    assert backup.restore_snapshot(payload,dest,workspace)==count


def test_conflicts_do_not_write_any_files(tmp_path):
    _,_,payload,_=source(tmp_path)
    dest=tmp_path/'dest';workspace=dest/'workspace';workspace.mkdir(parents=True)
    settings=workspace/'settings.json';settings.write_text('{"company":"existing"}')
    with pytest.raises(PublishError,match='overwritten'):
        backup.restore_snapshot(payload,dest,workspace)
    assert settings.read_text()=='{"company":"existing"}'
    assert not (workspace/'articles').exists()


def archive(files):
    output=io.BytesIO()
    manifest={'format':'journal-engine-personal','schema':1,
              'files':{name:hashlib.sha256(value).hexdigest() for name,value in files.items()}}
    with zipfile.ZipFile(output,'w') as z:
        for name,value in files.items():z.writestr(name,value)
        z.writestr('manifest.json',json.dumps(manifest))
    return output.getvalue()


@pytest.mark.parametrize('name',['../../escape','workspace/articles/../../escape','app/main.py','branding/../main.py','workspace/articles/a/C:evil'])
def test_untrusted_paths_never_write(tmp_path,name):
    with pytest.raises((PublishError,HTTPException)):
        backup.restore_snapshot(archive({name:b'evil'}),tmp_path,tmp_path/'workspace')
    assert not (tmp_path/'workspace').exists()


def test_case_collisions_rejected(tmp_path):
    files={'workspace/articles/a/test.txt':b'a','workspace/articles/a/TEST.txt':b'b'}
    with pytest.raises(PublishError,match='colliding'):
        backup.restore_snapshot(archive(files),tmp_path,tmp_path/'workspace')


def test_corruption_rejected_before_restore(tmp_path):
    content=archive({'workspace/settings.json':b'{}','workspace/publisher.json':b'{}'})
    output=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(content)) as original, zipfile.ZipFile(output,'w') as changed:
        for name in original.namelist():
            changed.writestr(name,b'{"changed":true}' if name=='workspace/settings.json' else original.read(name))
    with pytest.raises(PublishError,match='checksum'):
        backup.restore_snapshot(output.getvalue(),tmp_path,tmp_path/'workspace')
    assert not (tmp_path/'workspace').exists()


def test_failure_rolls_back_new_files(tmp_path,monkeypatch):
    _,_,payload,_=source(tmp_path);dest=tmp_path/'dest';workspace=dest/'workspace'
    original=Path.open
    def failing(path,*args,**kwargs):
        if args and args[0]=='xb' and path.name=='metadata.json':raise OSError('disk full')
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',failing)
    with pytest.raises(OSError,match='disk full'):
        backup.restore_snapshot(payload,dest,workspace)
    assert not [p for p in dest.rglob('*') if p.is_file()]


@pytest.mark.parametrize('private',[True,False])
def test_download_requires_private_repo_and_verified_blob(tmp_path,monkeypatch,private):
    _,_,payload,_=source(tmp_path);sha=git_blob_sha(payload);requests=[]
    def handler(request):
        requests.append(request.url.path)
        if request.url.path=='/repos/owner/articles':
            return httpx.Response(200,json={'private':private})
        if '/contents/' in request.url.path:
            return httpx.Response(200,json={'type':'file','path':backup.REMOTE_PATH,'size':len(payload),'sha':sha})
        assert request.url.path.endswith('/git/blobs/'+sha)
        return httpx.Response(200,json={'encoding':'base64','content':base64.b64encode(payload).decode()})
    real_client=httpx.Client
    monkeypatch.setattr(backup.httpx,'Client',lambda **kwargs:real_client(transport=httpx.MockTransport(handler),**kwargs))
    config=backup.repo_config('owner/articles','main')
    if private:
        assert backup.receive_snapshot(config,'test-token')==payload
        assert len(requests)==3
    else:
        with pytest.raises(PublishError,match='private'):
            backup.receive_snapshot(config,'test-token')
        assert len(requests)==1


def test_send_only_snapshot_to_root(monkeypatch):
    calls=[]
    monkeypatch.setattr(backup,'upload_github',lambda *args:calls.append(args) or {'message':'ok'})
    config=backup.repo_config('owner/articles','main')
    backup.send_snapshot(config,'test-token',b'zip',lambda *a:None)
    assert calls[0][0]['directory']==''
    assert calls[0][1]=={'journal-backup/snapshot.zip':b'zip'}

def test_local_zip_restore_does_not_request_github_token(tmp_path,monkeypatch):
    from scripts import personal_backup as cli
    snapshot=tmp_path/'snapshot.zip';snapshot.write_bytes(b'local snapshot')
    monkeypatch.setattr(cli,'ROOT',tmp_path)
    calls=[]
    monkeypatch.setattr(cli,'restore_snapshot',lambda data:calls.append(data) or 3)
    monkeypatch.setattr(cli.getpass,'getpass',lambda *args:pytest.fail('Local restore must not ask for token'))
    assert cli.main(['restore','--file',str(snapshot)])==0
    assert calls==[b'local snapshot']
