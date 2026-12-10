import pytest
from app.services import storage, batch_exporter as batch, publisher


def articles(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DATA',tmp_path/'workspace')
    rows=[]
    for title,state in [('First','published'),('Draft','draft'),('Second','published')]:
        item=storage.create(title)
        rows.append(storage.save(item['metadata']['id'],'# '+title,{'status':state},item['version'])['metadata'])
    return rows


def test_exports_all_published_before_catalog_every_time(tmp_path,monkeypatch):
    rows=articles(tmp_path,monkeypatch);calls=[]
    monkeypatch.setattr(batch.exporter,'export',lambda aid,kind,version:calls.append((aid,kind)))
    def catalog(kind,ids):
        assert set(ids)=={rows[0]['id'],rows[2]['id']}
        assert len(calls)==2 and all(kind=='all' for _,kind in calls)
        calls.append(('catalog',kind));return {'count':len(ids)}
    monkeypatch.setattr(batch,'export_catalog',catalog)
    for _ in range(2):
        calls.clear()
        assert batch.export_all()['count']==2
        assert calls[-1]==('catalog','all')


def test_failed_article_does_not_update_catalog(tmp_path,monkeypatch):
    articles(tmp_path,monkeypatch)
    def fail(*args):raise RuntimeError('PDF failed')
    monkeypatch.setattr(batch.exporter,'export',fail)
    monkeypatch.setattr(batch,'export_catalog',lambda *args:pytest.fail('Catalog must not link to failed output'))
    with pytest.raises(RuntimeError,match='PDF failed'):batch.export_all()


@pytest.mark.parametrize('mode,states,catalog',[('public',{'published'},True),('source',{'published','draft'},False),('backup',set(),False)])
def test_bulk_upload_derives_scope_on_server(tmp_path,monkeypatch,mode,states,catalog):
    rows=articles(tmp_path,monkeypatch)
    monkeypatch.setattr(publisher,'prepare',lambda data:data)
    result=publisher.prepare_all({'mode':mode,'ids':['partial-client-selection'],'include_catalog':not catalog})
    assert set(result['ids'])=={row['id'] for row in rows if row['status'] in states}
    assert result['include_catalog'] is catalog


def test_bulk_endpoints_require_session_token(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    client=TestClient(app)
    for path in ('/api/site/export','/api/publisher/plan-all'):
        assert client.post(path,json={}).status_code==403
    client.headers['x-journal-token']=client.get('/api/session').json()['token']
    monkeypatch.setattr(batch,'export_all',lambda:{'count':2})
    assert client.post('/api/site/export').json()=={'count':2}
