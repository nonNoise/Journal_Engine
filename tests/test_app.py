import io
import json
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from app.main import app
from app.services import storage, media, exporter
import app.config as config
import app.main as main

@pytest.fixture
def client(tmp_path,monkeypatch):
    for module in (storage,exporter,config,main):
        monkeypatch.setattr(module,'DATA',tmp_path/'workspace')
        monkeypatch.setattr(module,'EXPORT',tmp_path/'export')
    c=TestClient(app)
    c.headers['x-journal-token']=c.get('/api/session').json()['token']
    return c

def create(client):
    r=client.post('/api/articles',json={'title':'日本語の技術日誌'})
    assert r.status_code==200,r.text
    a=r.json()
    return a['metadata']['id'],a

def test_logo_import_copies_validated_bytes_and_requires_save(client, tmp_path, monkeypatch):
    monkeypatch.setattr(main, 'ROOT', tmp_path/'app-root')
    before=client.get('/api/settings').json()['logo']
    stream=io.BytesIO()
    Image.new('RGBA',(140,48),(20,100,200,128)).save(stream,format='PNG')
    data=stream.getvalue()
    result=client.post('/api/settings/logo',files={'file':('会社ロゴ.png',data,'image/png')})
    assert result.status_code==200,result.text
    logo=result.json()['logo']
    assert (main.ROOT/'app/static/branding'/logo).read_bytes()==data
    assert client.get('/api/settings').json()['logo']==before
    assert client.put('/api/settings',json={'logo':logo}).status_code==200
    assert client.get('/api/settings').json()['logo']==logo
    assert client.post('/api/settings/logo',files={'file':('fake.png',b'<script>bad</script>')}).status_code==400
    assert client.put('/api/settings',json={'logo':''}).status_code==200

def test_crud_conflict_backup_restore(client):
    aid,a=create(client)
    original_markdown=a['markdown']
    a['markdown']='## 実測\n日本語データ'
    response=client.put('/api/articles/'+aid,json=a)
    assert response.status_code==200
    assert client.put('/api/articles/'+aid,json=a).status_code==409
    latest=response.json()
    history=client.get('/api/articles/'+aid+'/backups').json()
    assert history
    restored=client.post(f'/api/articles/{aid}/restore/{history[0]}',json={'version':latest['version']})
    assert restored.status_code==200
    assert restored.json()['markdown']==original_markdown
    clone=client.post('/api/articles/'+aid+'/duplicate').json()
    assert clone['metadata']['id']!=aid
    assert client.delete('/api/articles/'+aid).status_code==200
    assert client.get('/api/articles/'+aid).status_code==404

def test_upload_validation_dedup_and_path(client):
    aid,a=create(client)
    stream=io.BytesIO();Image.new('RGB',(20,12),'red').save(stream,format='PNG')
    first=client.post(f'/api/articles/{aid}/images',files={'file':('test.png',stream.getvalue(),'image/png')})
    assert first.status_code==200
    second=client.post(f'/api/articles/{aid}/images',files={'file':('test.png',stream.getvalue(),'image/png')})
    assert second.json()['duplicate']
    assert client.post(f'/api/articles/{aid}/images',files={'file':('fake.png',b'bad','image/png')}).status_code==400
    assert client.post(f'/api/articles/{aid}/attachments',files={'file':('CON.txt',b'bad')}).status_code==400
    assert client.post(f'/api/articles/{aid}/attachments',files={'file':('../escape.txt',b'bad')}).status_code==400
    assert client.get(f'/api/articles/{aid}/assets/attachments/%2e%2e%2fmetadata.json').status_code==400
    for path in ('../escape','x/../../x','C:/a','CON','a:stream','x\\..\\a'):
        with pytest.raises(Exception): storage.safe(storage.DATA,path)

def test_origin_host_and_token(client):
    assert client.get('/api/articles',headers={'host':'evil.test'}).status_code==403
    assert client.post('/api/articles',json={},headers={'origin':'https://evil.test'}).status_code==403
    assert client.post('/api/articles',json={},headers={'x-journal-token':'bad'}).status_code==403
    assert client.get('/api/session',headers={'sec-fetch-site':'cross-site'}).status_code==403

def test_recover_pending_commit(client):
    aid,a=create(client)
    a['markdown']='recovered transaction'
    storage.dump(storage.folder(aid)/'.pending.json',a)
    assert storage.read(aid)['markdown']=='recovered transaction'
    assert not (storage.folder(aid)/'.pending.json').exists()

def test_export_privacy_and_failed_export_preserves_previous(client,monkeypatch):
    aid,a=create(client)
    file=client.post(f'/api/articles/{aid}/attachments',files={'file':('secret.csv',b'secret')}).json()['path']
    a['markdown']=f'## 公開記事\n[内部]({file})\n\n:::ai ChatGPT {{"prompt":"PRIVATE_PROMPT"}}\n回答\n:::'
    a=client.put('/api/articles/'+aid,json=a).json()
    result=client.post(f'/api/articles/{aid}/export/html',json={'version':a['version']})
    assert result.status_code==200,result.text
    output=exporter.EXPORT/aid/'index.html'
    before=output.read_bytes()
    assert b'PRIVATE_PROMPT' not in before
    assert not (exporter.EXPORT/aid/file).exists()
    def fail(*args): raise RuntimeError('simulated PDF failure')
    monkeypatch.setattr(exporter,'pdf',fail)
    response=client.post(f'/api/articles/{aid}/export/all',json={'version':a['version']})
    assert response.status_code==500
    assert output.read_bytes()==before
    index=json.loads((exporter.EXPORT/'articles.json').read_text('utf-8'))
    assert index == []  # Drafts are excluded from discovery indexes

def test_trash_recovery_and_validation(client):
    aid,a=create(client)
    a['metadata']['tags']='invalid'
    assert client.put('/api/articles/'+aid,json=a).status_code==422
    client.delete('/api/articles/'+aid)
    trash=client.get('/api/trash').json()
    assert len(trash)==1
    assert client.post('/api/trash/'+trash[0]['name']+'/restore').json()['id']==aid
    assert client.get('/api/articles/'+aid).status_code==200

def test_corrupt_png_and_missing_file_fail_safely(client):
    import base64
    aid,a=create(client)
    broken=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jX1kAAAAASUVORK5CYII=')
    assert client.post(f'/api/articles/{aid}/images',files={'file':('broken.png',broken)}).status_code==400
    a['markdown']='![](img/missing.png)'
    a=client.put('/api/articles/'+aid,json=a).json()
    assert client.get('/api/articles/'+aid+'/export-plan').status_code==400

def test_interrupted_export_directory_swap_recovers(client):
    root=exporter.EXPORT
    root.mkdir(parents=True)
    stage=root/'.stage-test';stage.mkdir();(stage/'index.html').write_text('new')
    old=root/'.previous-test';old.mkdir();(old/'index.html').write_text('old')
    storage.dump(root/'.transaction.json',dict(target='article-test',stage=stage.name,old=old.name,index=[{'id':'article-test'}]))
    exporter.recover_exports()
    assert (root/'article-test/index.html').read_text()=='new'
    assert not old.exists()
    assert not (root/'.transaction.json').exists()
    assert json.loads((root/'articles.json').read_text())[0]['id']=='article-test'

def test_article_directory_is_portable(client,tmp_path):
    import shutil
    aid,a=create(client)
    copied=tmp_path/'portable'/aid
    shutil.copytree(storage.folder(aid),copied)
    assert (copied/'article.md').read_text('utf-8')==a['markdown']
    assert json.loads((copied/'metadata.json').read_text('utf-8'))['id']==aid

def test_successful_export_survives_locked_old_directory(client, monkeypatch):
    aid, article = create(client)
    endpoint = f'/api/articles/{aid}/export/html'
    assert client.post(endpoint, json={'version':article['version']}).status_code == 200
    original = exporter.shutil.rmtree
    def locked(path, *args, **kwargs):
        if path.name.startswith('.previous-'):
            exc = PermissionError('locked by sync client')
            exc.winerror = 32
            raise exc
        return original(path, *args, **kwargs)
    monkeypatch.setattr(exporter.shutil, 'rmtree', locked)
    monkeypatch.setattr('app.services.file_operations.time.sleep', lambda _: None)
    response = client.post(endpoint, json={'version':article['version']})
    assert response.status_code == 200, response.text
    assert (exporter.EXPORT/aid/'index.html').is_file()
    assert not (exporter.EXPORT/'.transaction.json').exists()

def test_cleanup_does_not_hide_export_failure(client, monkeypatch):
    aid, article = create(client)
    def fail_pdf(*args): raise ValueError('original PDF error')
    def fail_cleanup(*args): raise PermissionError('cleanup locked')
    monkeypatch.setattr(exporter, 'pdf', fail_pdf)
    monkeypatch.setattr(exporter.shutil, 'rmtree', fail_cleanup)
    with pytest.raises(ValueError, match='original PDF error'):
        exporter.export(aid, 'pdf', article['version'])

def test_transient_sharing_violation_retried(monkeypatch):
    from app.services.file_operations import retry_io
    monkeypatch.setattr('app.services.file_operations.time.sleep', lambda _: None)
    calls = []
    def operation():
        calls.append(1)
        if len(calls) < 3:
            exc = PermissionError('sharing violation'); exc.winerror = 32
            raise exc
        return 'complete'
    assert retry_io(operation) == 'complete'
    assert len(calls) == 3

def test_catalog_selected_articles_links_pdf_and_failure(client, monkeypatch):
    from pypdf import PdfReader
    aid, article=create(client)
    omitted, other=create(client)
    other['metadata']['title']='PRIVATE_OMITTED_TITLE'
    client.put('/api/articles/'+omitted,json=other)
    client.put('/api/settings',json={'intro_title':'一覧出力の確認','intro_description':'説明文テスト','subtitle':'試験用サブタイトル','profile_name':'プロフィール試験','profile_bio':'研究と実験の記録','profile_website':'https://example.com/profile'})
    assert client.post(f'/api/articles/{aid}/export/html',json={'version':article['version']}).status_code==200
    index_before=(exporter.EXPORT/'articles.json').read_bytes()
    response=client.post('/api/catalog/export/all',json={'ids':[aid]})
    assert response.status_code==200,response.text
    target=exporter.EXPORT/'catalog'
    html=(target/'index.html').read_text('utf-8')
    assert '一覧出力の確認' in html and '試験用サブタイトル' in html
    assert f'../{aid}/index.html' in html
    assert 'PRIVATE_OMITTED_TITLE' not in html
    assert 'プロフィール試験' in html and 'https://example.com/profile' in html
    text=''.join(''.join(p.extract_text().split()) for p in PdfReader(target/'catalog.pdf').pages)
    assert '一覧出力の確認' in text and '日本語の技術日誌' in text
    assert 'プロフィール試験' in text
    assert (exporter.EXPORT/'articles.json').read_bytes()==index_before
    old_html=(target/'index.html').read_bytes()
    old_pdf=(target/'catalog.pdf').read_bytes()
    def fail(*args): raise RuntimeError('PDF failure')
    monkeypatch.setattr(exporter,'pdf',fail)
    assert client.post('/api/catalog/export/all',json={'ids':[]}).status_code==500
    assert (target/'index.html').read_bytes()==old_html
    assert (target/'catalog.pdf').read_bytes()==old_pdf
    assert client.post('/api/catalog/export/html',json={'ids':[omitted]}).status_code==200
    updated=(target/'index.html').read_text('utf-8')
    assert '記事HTML未出力' in updated and f'../{omitted}/index.html' not in updated
    assert not (target/'catalog.pdf').exists()
    assert client.post('/api/catalog/export/html',json={'ids':['../invalid']}).status_code==400

def test_profile_validation_visibility_and_escaping(client):
    for url in ('javascript:alert(1)','//evil.example','https://user:password@example.com'):
        assert client.put('/api/settings',json={'profile_x':url}).status_code==422
    assert client.put('/api/settings',json={'profile_avatar':'../private.png'}).status_code==422
    assert client.put('/api/settings',json={'profile_enabled':'false'}).status_code==422
    assert client.put('/api/settings',json={'profile_name':'<script>PROFILE_MARKER</script>','profile_bio':'one\ntwo','profile_enabled':True}).status_code==200
    assert client.post('/api/catalog/export/html',json={'ids':[]}).status_code==200
    output=exporter.EXPORT/'catalog/index.html'
    html=output.read_text('utf-8')
    assert '&lt;script&gt;PROFILE_MARKER&lt;/script&gt;' in html
    assert '<script>PROFILE_MARKER' not in html
    assert client.put('/api/settings',json={'profile_enabled':False}).status_code==200
    assert client.post('/api/catalog/export/html',json={'ids':[]}).status_code==200
    assert 'PROFILE_MARKER' not in output.read_text('utf-8')

def test_pdf_long_ai_japanese_math_mermaid_and_images(client):
    from pypdf import PdfReader
    aid,a=create(client)
    stream=io.BytesIO();Image.new('RGB',(640,220),'#2585dc').save(stream,format='PNG')
    img=client.post(f'/api/articles/{aid}/images',files={'file':('chart.png',stream.getvalue())}).json()['path']
    source='## 実験概要\n日本語の計測結果。\n\n![]('+img+')\n\n|条件|結果|\n|---|---|\n|無負荷|1500 rpm|\n\n$$\nT = m g r\n$$\n\n```mermaid\ngraph LR\n A[電源] --> B[モーター]\n```\n\n:::ai ChatGPT {"status":"検証済み","prompt":"PRIVATE_PROMPT"}\n'
    source+='\n\n'.join(f'CHECKPOINT{i:03d} 日本語の長文検証。測定条件と結果を比較し、再現性を確認します。' for i in range(100))
    source+='\n:::\n\n## 最終結果\nEND_OF_DOCUMENT'
    a['markdown']=source
    a=client.put('/api/articles/'+aid,json=a).json()
    response=client.post(f'/api/articles/{aid}/export/all',json={'version':a['version']})
    assert response.status_code==200,response.text
    file=exporter.EXPORT/aid/'article.pdf'
    reader=PdfReader(file)
    text='\n'.join(p.extract_text() for p in reader.pages)
    compact=''.join(text.split())
    assert len(reader.pages)>=4
    assert '日本語' in compact and '生成AIによる回答' in compact and '検証済み' in compact
    assert '電源' in compact and 'モーター' in compact
    assert 'PRIVATE_PROMPT' not in text
    for i in range(100): assert f'CHECKPOINT{i:03d}' in text
    assert 'END_OF_DOCUMENT' in text
    assert (exporter.EXPORT/aid/img).is_file()
    # Keep representative QA artifacts outside disposable pytest temp folders.
    import shutil
    from pathlib import Path
    qa=Path(__file__).resolve().parents[1]/'test-results'
    qa.mkdir(exist_ok=True)
    shutil.copy2(file,qa/'long-report.pdf')
