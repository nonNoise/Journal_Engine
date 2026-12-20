import base64
import io
import json
import stat
import threading
from types import SimpleNamespace
import httpx
import pytest
from fastapi import HTTPException
from app.services import publisher as pub, storage, exporter, upload_transports as tx

@pytest.fixture
def workspace(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DATA',tmp_path/'workspace')
    monkeypatch.setattr(exporter,'EXPORT',tmp_path/'export')
    pub.PLANS.clear()
    yield tmp_path
    pub.PLANS.clear()

def prepared_article():
    article=storage.create('Upload test')
    aid=article['metadata']['id']
    article=storage.save(aid,':::ai AI {"prompt":"PRIVATE_PROMPT"}\nsource text\n:::',{'status':'published'},article['version'])
    root=exporter.EXPORT/aid;root.mkdir(parents=True)
    (root/'index.html').write_text('<h1>PUBLIC_ONLY</h1>')
    storage.dump(root/'public-metadata.json',{k:article['metadata'][k] for k in ('id','title','created_at','emoji','category','tags')}|{'version':article['version']})
    (root/'.secret').write_text('DO_NOT_SEND')
    (storage.folder(aid)/'attachments/private.txt').write_text('PRIVATE_ATTACHMENT')
    return aid

def request(aid,mode='public'):
    return dict(target='github',mode=mode,ids=[aid],config={'github':{'owner':'owner','repo':'journal'},'github_source':{'owner':'owner','repo':'journal-source'}})

def test_api_requires_token_and_explicit_confirmation(workspace,monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    client=TestClient(app)
    aid=prepared_article()
    assert client.post('/api/publisher/plan',json=request(aid)).status_code==403
    client.headers['x-journal-token']=client.get('/api/session').json()['token']
    response=client.post('/api/publisher/plan',json=request(aid,'both'))
    assert response.status_code==200,response.text
    job=response.json()['id']
    assert client.post('/api/publisher/run/'+job,json={'credentials':{'token':'test-secret'}}).status_code==400
    monkeypatch.setattr(pub,'upload_github',lambda *args:dict(message='simulated'))
    monkeypatch.setattr(pub.EXECUTOR,'submit',lambda fn,*args:fn(*args))
    response=client.post('/api/publisher/run/'+job,json={'confirmed':True,'credentials':{'token':'test-secret'}})
    assert response.status_code==200,response.text
    result=client.get('/api/publisher/jobs/'+job)
    assert result.json()['state']=='complete'
    assert 'test-secret' not in result.text

def test_snapshot_modes_and_credentials_not_saved(workspace):
    aid=prepared_article()
    plan=pub.prepare(request(aid))
    public=pub.PLANS[plan['id']]['files']
    assert all('source/' not in p and '.secret' not in p for p in public)
    assert all(b'PRIVATE_' not in b for b in public.values())
    assert any(p['remote_path']==f'docs/{aid}/index.html' for p in plan['manifest'])
    raw=pub.prepare(request(aid,'source'))
    source=pub.PLANS[raw['id']]['files']
    assert b'PRIVATE_PROMPT' in source[f'source/articles/{aid}/article.md']
    assert f'source/articles/{aid}/attachments/private.txt' in source
    assert all(p['remote_path'].startswith('source/articles/') for p in raw['manifest'])
    both=pub.prepare(request(aid,'both'))
    assert f'{aid}/index.html' in pub.PLANS[both['id']]['files']
    saved=pub.save_config({'github':{'owner':'owner','repo':'journal','token':'NEVER_SAVE'},'ssh':{'password':'NEVER_SAVE'}})
    assert 'NEVER_SAVE' not in (storage.DATA/'publisher.json').read_text()
    assert 'token' not in saved['github']

def test_confirmation_single_run_snapshot_and_secret_cleanup(workspace,monkeypatch):
    aid=prepared_article();plan=pub.prepare(request(aid,'source'))
    original=pub.PLANS[plan['id']]['files'][f'source/articles/{aid}/article.md']
    (storage.folder(aid)/'article.md').write_text('changed after review')
    event=threading.Event();seen={}
    def upload(config,files,credentials,progress):
        seen.update(data=files[f'source/articles/{aid}/article.md'],credentials=credentials)
        progress(len(files),'last')
        return {'message':'done'}
    monkeypatch.setattr(pub,'upload_github',upload)
    with pytest.raises(HTTPException) as exc:pub.start(plan['id'],{'token':'secret'},False)
    assert exc.value.status_code==400
    # Run synchronously so the test checks final cleanup, without timing sleeps.
    monkeypatch.setattr(pub.EXECUTOR,'submit',lambda fn,*args:fn(*args))
    done=pub.start(plan['id'],{'token':'secret'},True)
    assert done['state']=='complete' and seen['data']==original
    assert seen['credentials']=={} and pub.PLANS[plan['id']]['files']=={}
    assert 'secret' not in json.dumps(done)
    with pytest.raises(HTTPException):pub.start(plan['id'],{},True)

def test_paths_fingerprints_and_failure_messages(workspace,monkeypatch):
    for cfg in ({'ssh':{'remote_dir':'/'}},{'ssh':{'remote_dir':'/a/../b'}},{'github':{'directory':'../outside'}},{'github':{'directory':'source'}},{'github':{'branch':'main..bad'}}):
        with pytest.raises(HTTPException):pub.validate_config(cfg)
    aid=prepared_article()
    with pytest.raises(HTTPException):pub.prepare(dict(target='ssh',mode='source',ids=[aid]))
    with pytest.raises(HTTPException):pub.prepare(dict(target='ssh',mode='public',ids=[aid],config={'ssh':{'host':'example.com','username':'u'}}))
    plan=pub.prepare(request(aid))
    def fail(*args):raise RuntimeError('Authorization: secret')
    monkeypatch.setattr(pub,'upload_github',fail)
    monkeypatch.setattr(pub.EXECUTOR,'submit',lambda fn,*args:fn(*args))
    failed=pub.start(plan['id'],{'token':'secret'},True)
    assert failed['state']=='failed' and 'secret' not in json.dumps(failed)

def test_github_atomic_commit_and_conflict(monkeypatch):
    original_client=httpx.Client
    for concurrent in (False,True):
        calls=[];heads=[]
        def handler(req):
            path=req.url.path;body=json.loads(req.content) if req.content else None
            calls.append((req.method,path,body))
            if path=='/repos/o/r': return httpx.Response(200,json={'private':True,'visibility':'private'})
            if path.endswith('/git/ref/heads/main'):
                heads.append(1)
                return httpx.Response(200,json={'object':{'sha':'concurrent' if concurrent and len(heads)>1 else 'head'}})
            if path.endswith('/git/commits/head'): return httpx.Response(200,json={'tree':{'sha':'base'}})
            if path.endswith('/git/trees/base'): return httpx.Response(200,json={'tree':[{'path':'unrelated.txt','type':'blob','mode':'100644','sha':'unchanged'}]})
            if path.endswith('/git/blobs'):
                return httpx.Response(201,json={'sha':tx.git_blob_sha(base64.b64decode(body['content']))})
            if path.endswith('/git/trees'): return httpx.Response(201,json={'sha':'tree'})
            if path.endswith('/git/commits'): return httpx.Response(201,json={'sha':'commit'})
            if '/git/refs/' in path:return httpx.Response(200,json={'object':{'sha':'commit'}})
            raise AssertionError(path)
        monkeypatch.setattr(tx.httpx,'Client',lambda **kw:original_client(transport=httpx.MockTransport(handler),**kw))
        cfg={'owner':'o','repo':'r','branch':'main','directory':'docs'}
        files={'index.html':b'public','source/articles/a/article.md':b'private'}
        if concurrent:
            with pytest.raises(tx.PublishError,match='更新'):tx.upload_github(cfg,files,{'token':'secret'},lambda *args:None)
            assert not any(method=='PATCH' for method,_,_ in calls)
        else:
            result=tx.upload_github(cfg,files,{'token':'secret'},lambda *args:None)
            assert result['commit']=='commit'
            tree=next(b for m,p,b in calls if m=='POST' and p.endswith('/git/trees'))
            assert tree['base_tree']=='base'
            assert {entry['path'] for entry in tree['tree']}=={'docs/index.html','source/articles/a/article.md'}
            assert calls[-1][2]=={'sha':'commit','force':False}

class FakeSFTP:
    def __init__(self):self.entries={'/':None};self.fail_replace=False;self.writes=0;self.stats=[]
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def get_channel(self):return SimpleNamespace(settimeout=lambda value:None)
    def lstat(self,path):
        self.stats.append(path)
        if path not in self.entries:raise FileNotFoundError(path)
        data=self.entries[path]
        return SimpleNamespace(st_mode=stat.S_IFDIR if data is None else stat.S_IFREG,st_size=len(data or b''))
    stat=lstat
    def mkdir(self,path):self.entries[path]=None
    def file(self,path,mode):
        if mode=='rb': return io.BytesIO(self.entries[path])
        self.writes+=1
        assert 'w' in mode and 'x' in mode
        parent=self
        class Writer(io.BytesIO):
            def close(self):parent.entries[path]=self.getvalue();super().close()
        return Writer()
    def rename(self,src,dest):
        assert dest not in self.entries
        self.entries[dest]=self.entries.pop(src)
    def posix_rename(self,src,dest):
        if self.fail_replace:raise OSError('unsupported')
        self.entries[dest]=self.entries.pop(src)
    def remove(self,path):
        if path not in self.entries:raise FileNotFoundError(path)
        del self.entries[path]

def test_sftp_requires_zip_support_and_checks_pinned_key(monkeypatch):
    key=SimpleNamespace(asbytes=lambda:b'host key')
    fs=FakeSFTP();authenticated=[]
    class Client:
        def set_missing_host_key_policy(self,policy):self.policy=policy
        def connect(self,*args,**kw):self.policy.missing_host_key(self,'host',key);authenticated.append(True)
        def open_sftp(self):return fs
        def close(self):pass
    monkeypatch.setattr(tx.paramiko,'SSHClient',Client)
    cfg={'host':'host','port':22,'username':'user','remote_dir':'/journal','key_file':'','fingerprint':tx.fingerprint(key)}
    with pytest.raises(tx.PublishError,match='ZIP'):
        tx.upload_sftp(cfg,{'index.html':b'html'},{},lambda *args:None)
    assert fs.writes==0
    authenticated.clear();cfg['fingerprint']='SHA256:wrong'
    with pytest.raises(tx.PublishError,match='ホスト鍵'):
        tx.upload_sftp(cfg,{'x':b'x'},{},lambda *args:None)
    assert not authenticated


def test_split_repositories_and_partial_failure(workspace,monkeypatch):
    aid=prepared_article()
    cfg=request(aid,'both')['config']
    saved=pub.save_config(cfg)
    assert saved['github']['repo']=='journal'
    assert saved['github_source']['repo']=='journal-source'
    with pytest.raises(HTTPException,match='別々'):
        pub.save_config({'github_source':{'owner':'OWNER','repo':'JOURNAL'}})
    monkeypatch.setattr(pub.EXECUTOR,'submit',lambda fn,*args:fn(*args))
    calls=[]
    def upload(config,files,credentials,progress):
        calls.append((config['repo'],list(files)))
        progress(len(files),'last')
        return {'message':'done','url':'https://github.com/owner/'+config['repo']+'/commit/abc'}
    monkeypatch.setattr(pub,'upload_github',upload)
    plan=pub.prepare(request(aid,'both'))
    assert {f['repository'] for f in plan['manifest']}=={'owner/journal','owner/journal-source'}
    result=pub.start(plan['id'],{'token':'private-token'},True)
    assert result['state']=='complete'
    assert calls[0][0]=='journal' and all(not p.startswith('source/') for p in calls[0][1])
    assert calls[1][0]=='journal-source' and all(p.startswith('source/articles/') for p in calls[1][1])
    assert result['done']==len(result['manifest'])
    assert 'source_url' in result['result']
    def fail_second(config,*args):
        if config['repo']=='journal-source':raise tx.PublishError('原本送信失敗')
        return {'message':'done'}
    monkeypatch.setattr(pub,'upload_github',fail_second)
    retry=pub.prepare(request(aid,'both'))
    result=pub.start(retry['id'],{'token':'private-token'},True)
    assert result['state']=='failed' and 'HTML用リポジトリは反映済み' in result['error']


def test_public_repository_is_rejected_before_content_upload(monkeypatch):
    original=httpx.Client
    for response in ({'private':False,'visibility':'public'},{'private':True,'visibility':'internal'},{}):
        calls=[]
        def handler(req):
            calls.append((req.method,req.url.path))
            return httpx.Response(200,json=response)
        monkeypatch.setattr(tx.httpx,'Client',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
        with pytest.raises(tx.PublishError,match='非公開'):
            tx.upload_github({'owner':'o','repo':'public-program','branch':'main','directory':''},{'index.html':b'private data'},{'token':'secret'},lambda *args:None)
        assert calls==[('GET','/repos/o/public-program')]


def test_root_catalog_links_and_legacy_url(workspace):
    from bs4 import BeautifulSoup
    from urllib.parse import urljoin, urlsplit
    aid=prepared_article()
    root=exporter.EXPORT/aid
    metadata=json.loads((root/'public-metadata.json').read_text())
    metadata['url_policy']=2
    metadata['seo']={'public_path':'hardware/test-note'}
    storage.dump(root/'public-metadata.json',metadata)
    (root/'article.pdf').write_bytes(b'pdf')
    catalog=exporter.EXPORT/'catalog'
    (catalog/'assets').mkdir(parents=True)
    (catalog/'assets/catalog.css').write_text('body{}')
    (catalog/'assets/logo.png').write_bytes(b'image')
    (catalog/'catalog.pdf').write_bytes(b'catalog pdf')
    (catalog/'index.html').write_text(f'<html><head><link rel="stylesheet" href="assets/catalog.css"></head><body><h1>TOP</h1><img src="assets/logo.png"><a href="../{aid}/index.html">Article</a><a href="../{aid}/article.pdf">PDF</a><a href="catalog.pdf">Catalog PDF</a><a href="https://example.org/">External</a></body></html>')
    storage.dump(catalog/'manifest.json',{'ids':[aid],'all_published':True,'url_policy':2})
    plan=pub.prepare(request(aid)|{'include_catalog':True})
    files=pub.PLANS[plan['id']]['files']
    top=BeautifulSoup(files['index.html'],'html.parser')
    assert top.h1.text=='TOP' and not top.select('meta[http-equiv="refresh"]')
    assert top.select_one('a')['href']=='hardware/test-note/index.html'
    for page in ('index.html','catalog/index.html'):
        soup=BeautifulSoup(files[page],'html.parser')
        for node in soup.select('[href],[src]'):
            link=node.get('href',node.get('src'))
            resolved=urlsplit(urljoin('https://example.test/'+page,link))
            if resolved.hostname=='example.test': assert resolved.path.lstrip('/') in files
    with pytest.raises(HTTPException,match='掲載した記事'):
        pub.prepare(request(aid)|{'include_catalog':True,'ids':[]})

def private_ssh_config():
    return {'host':'private.example','username':'backup','remote_dir':'/home/backup/journal','fingerprint':'SHA256:'+'A'*43}


def test_ssh_source_uses_independent_destination(workspace):
    aid=prepared_article()
    payload=dict(target='ssh',mode='source',ids=[aid],config={'ssh_source':private_ssh_config()})
    plan=pub.prepare(payload)
    assert plan['destination'].startswith('backup@private.example:22/home/backup/journal')
    assert all(row['remote_path'].startswith('/home/backup/journal/source/articles/') for row in plan['manifest'])
    assert b'PRIVATE_PROMPT' in pub.PLANS[plan['id']]['files'][f'source/articles/{aid}/article.md']


@pytest.mark.parametrize('directory',['/public','/public/private','/'])
def test_private_ssh_cannot_overlap_public(workspace,directory):
    public=private_ssh_config()|{'remote_dir':'/public'}
    private=private_ssh_config()|{'remote_dir':directory}
    with pytest.raises(HTTPException):
        pub.validate_config({'ssh':public,'ssh_source':private})


def test_ssh_private_settings_do_not_save_password(workspace):
    cfg=pub.save_config({'ssh_source':private_ssh_config()|{'password':'DO_NOT_SAVE','passphrase':'DO_NOT_SAVE'}})
    assert cfg['ssh_source']['host']=='private.example'
    assert 'DO_NOT_SAVE' not in (storage.DATA/'publisher.json').read_text('utf-8')


@pytest.mark.parametrize('target',['ssh','github'])
def test_browser_backup_contains_all_articles_and_settings(workspace,monkeypatch,target):
    from app.config import DEFAULTS
    from app.services.personal_backup import inspect_snapshot
    monkeypatch.setattr(pub,'settings',lambda:DEFAULTS|{'company':'Backup company'})
    first=storage.create('First');second=storage.create('Second')
    cfg={'ssh_source':private_ssh_config(),'github_source':{'owner':'owner','repo':'private','directory':'ignored-for-backup'}}
    plan=pub.prepare(dict(target=target,mode='backup',ids=[],config=cfg))
    snapshot=pub.PLANS[plan['id']]['files']['journal-backup/snapshot.zip']
    files=inspect_snapshot(snapshot,workspace/'restore',workspace/'restore/workspace')
    for article in (first,second):
        assert 'workspace/articles/'+article['metadata']['id']+'/article.md' in files
    assert json.loads(files['workspace/settings.json'])['company']=='Backup company'
    assert json.loads(files['workspace/publisher.json'])['ssh_source']['key_file']==''
    if target=='github':assert plan['manifest'][0]['remote_path']=='journal-backup/snapshot.zip'
    else:assert plan['manifest'][0]['remote_path']=='/home/backup/journal/journal-backup/snapshot.zip'

@pytest.mark.parametrize('empty,branch',[(True,'main'),(True,'backup'),(False,'backup')])
def test_github_initializes_empty_repository_or_missing_branch(monkeypatch,empty,branch):
    original_client=httpx.Client;calls=[];initialized=False
    payload=b'new article data'
    def handler(req):
        nonlocal initialized
        path=req.url.path;body=json.loads(req.content) if req.content else None
        calls.append((req.method,path,body))
        if path=='/repos/o/r':return httpx.Response(200,json={'private':True,'default_branch':'main'})
        if path.endswith('/git/ref/heads/'+branch):
            if empty and initialized and branch=='main':return httpx.Response(200,json={'object':{'sha':'initial'}})
            return httpx.Response(409 if empty else 404,json={'message':'missing'})
        if path.endswith('/branches'):return httpx.Response(200,json=[] if empty else [{'name':'main'}])
        if path.endswith('/contents/README.md'):
            assert empty and req.method=='PUT' and 'sha' not in body and 'branch' not in body
            initialized=True
            return httpx.Response(201,json={'commit':{'sha':'initial'}})
        if path.endswith('/git/ref/heads/main'):return httpx.Response(200,json={'object':{'sha':'initial'}})
        if path.endswith('/git/commits/initial'):return httpx.Response(200,json={'tree':{'sha':'base'}})
        if path.endswith('/git/trees/base'):return httpx.Response(200,json={'tree':[{'path':'README.md','type':'blob','mode':'100644','sha':'readme'},{'path':'docs/article.md','type':'blob','mode':'100644','sha':'old'}]})
        if path.endswith('/git/blobs'):return httpx.Response(201,json={'sha':tx.git_blob_sha(base64.b64decode(body['content']))})
        if path.endswith('/git/trees'):return httpx.Response(201,json={'sha':'tree'})
        if path.endswith('/git/commits'):return httpx.Response(201,json={'sha':'new'})
        if path.endswith('/git/refs') or path.endswith('/git/refs/heads/main'):return httpx.Response(201,json={'object':{'sha':'new'}})
        raise AssertionError((req.method,path))
    monkeypatch.setattr(tx.httpx,'Client',lambda **kw:original_client(transport=httpx.MockTransport(handler),**kw))
    monkeypatch.setattr(tx.time,'sleep',lambda *args:None)
    result=tx.upload_github({'owner':'o','repo':'r','branch':branch,'directory':'docs'},{'article.md':payload},{'token':'secret'},lambda *args:None)
    assert result['commit']=='new'
    tree=next(body for method,path,body in calls if method=='POST' and path.endswith('/git/trees'))
    assert tree=={'base_tree':'base','tree':[{'path':'docs/article.md','mode':'100644','type':'blob','sha':tx.git_blob_sha(payload)}]}
    assert bool([c for c in calls if c[0]=='PUT'])==empty
    if branch=='main':assert calls[-1]==('PATCH','/repos/o/r/git/refs/heads/main',{'sha':'new','force':False})
    else:assert calls[-1]==('POST','/repos/o/r/git/refs',{'ref':'refs/heads/backup','sha':'new'})


def test_github_initialization_race_never_overwrites_readme(monkeypatch):
    original_client=httpx.Client;calls=[]
    def handler(req):
        calls.append(req)
        if req.url.path=='/repos/o/r':return httpx.Response(200,json={'private':True,'default_branch':'main'})
        if '/git/ref/' in req.url.path:return httpx.Response(409,json={})
        if req.url.path.endswith('/branches'):return httpx.Response(200,json=[])
        if req.method=='PUT':
            assert 'sha' not in json.loads(req.content)
            return httpx.Response(422,json={'message':'sha required'})
        raise AssertionError('Should stop after initialization conflict')
    monkeypatch.setattr(tx.httpx,'Client',lambda **kw:original_client(transport=httpx.MockTransport(handler),**kw))
    with pytest.raises(tx.PublishError):
        tx.upload_github({'owner':'o','repo':'r','branch':'main','directory':''},{'article.md':b'new'},{'token':'secret'},lambda *args:None)
    assert len([r for r in calls if r.method!='GET'])==1

@pytest.mark.parametrize('url',[ 'git@github.com:example-user/example-journal.git', 'git@github.com:example-user/example-journal', ' git@github.com:example-user/example-journal.git '])
def test_github_url_config_roundtrip(workspace,url):
    cfg=pub.save_config({'github_source':{'url':url}})
    assert cfg['github_source']['owner']=='example-user'
    assert cfg['github_source']['repo']=='example-journal'
    assert cfg['github_source']['transport']=='ssh'
    assert pub.get_config()['github_source']==cfg['github_source']
    cleared=pub.save_config({'github_source':{'url':''}})
    assert cleared['github_source']['owner']==cleared['github_source']['repo']==''


@pytest.mark.parametrize('url',['git@evil.example:owner/repo.git','git@github.com:owner/../repo.git','git@github.com:owner/repo.git;whoami','git@github.com:./repo.git','git@github.com:owner/..','https://user:secret@github.com/owner/repo','git@github.com:owner/repo.git\nextra'])
def test_invalid_github_urls_rejected(workspace,url):
    with pytest.raises(HTTPException):pub.validate_config({'github_source':{'url':url}})


def test_github_url_cannot_bypass_separate_repo_rule(workspace):
    with pytest.raises(HTTPException,match='別々'):
        pub.validate_config({'github':{'url':'git@github.com:owner/repo.git'},'github_source':{'owner':'OWNER','repo':'REPO'}})
