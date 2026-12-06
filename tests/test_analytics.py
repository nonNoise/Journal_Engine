import pytest
from bs4 import BeautifulSoup
from test_app import client,create
from app.services import exporter,publisher
from app.config import ROOT,DEFAULTS
from playwright.sync_api import sync_playwright


def test_analytics_setting_export_and_removal(client):
    code='<script async src="https://www.googletagmanager.com/gtag/js?id=G-ABC1234567"></script>'
    response=client.put('/api/settings',json={'google_analytics_id':code,'base_url':'https://journal.example'})
    assert response.status_code==200,response.text
    assert response.json()['google_analytics_id']=='G-ABC1234567'
    assert client.put('/api/settings',json={'google_analytics_id':'<script>alert(1)</script>'}).status_code==422
    aid,a=create(client);a['metadata']['status']='published'
    a=client.put('/api/articles/'+aid,json=a).json()
    assert client.post(f'/api/articles/{aid}/export/html',json={'version':a['version']}).status_code==200
    assert client.post('/api/catalog/export/html',json={'ids':[aid]}).status_code==200
    for path in (exporter.EXPORT/aid/'index.html',exporter.EXPORT/'catalog/index.html'):
        soup=BeautifulSoup(path.read_text('utf-8'),'html.parser')
        tag=soup.select_one('script[data-measurement-id]')
        assert tag['data-measurement-id']=='G-ABC1234567'
        assert (path.parent/'assets/analytics.js').is_file()
        assert 'googletagmanager.com' in soup.select_one('meta[http-equiv="Content-Security-Policy"]')['content']
    client.put('/api/settings',json={'google_analytics_id':''})
    plan=publisher.prepare(dict(target='github',mode='public',ids=[aid],include_catalog=True,config={'github':{'owner':'owner','repo':'journal'}}))
    for name in ('index.html',aid+'/index.html'):
        assert b'data-measurement-id' not in publisher.PLANS[plan['id']]['files'][name]


def test_print_and_draft_have_no_tag():
    template=exporter.ENV.get_template('analytics_head.html')
    config=DEFAULTS|{'google_analytics_id':'G-ABC1234567'}
    assert 'data-measurement-id' not in template.render(config=config,printing=True,meta={'status':'published'})
    assert 'data-measurement-id' not in template.render(config=config,printing=False,meta={'status':'draft'})


@pytest.mark.parametrize('tag_id',['G-ABC1234567','GTM-ABC12345'])
def test_analytics_loader_public_only(tag_id):
    javascript=(ROOT/'app/static/analytics.js').read_text('utf-8')
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for origin,expected in [('https://journal.example',1),('http://127.0.0.1:8765',0)]:
            context=browser.new_context();seen=[]
            def serve(route):
                url=route.request.url
                if 'googletagmanager.com' in url:
                    seen.append(url);route.fulfill(body='',content_type='application/javascript')
                elif url.endswith('analytics.js'):
                    route.fulfill(body=javascript,content_type='application/javascript')
                else:
                    head=exporter.ENV.get_template('analytics_head.html').render(config=DEFAULTS|{'google_analytics_id':tag_id,'base_url':'https://journal.example'},printing=False,meta={'status':'published'})
                    route.fulfill(body='<html><head>'+head+'</head><body>test</body></html>',content_type='text/html')
            context.route('**/*',serve)
            page=context.new_page();page.goto(origin,wait_until='networkidle')
            assert len(seen)==expected
            if expected:
                if tag_id.startswith('GTM-'):
                    assert '/gtm.js?id='+tag_id in seen[0]
                    assert page.evaluate("window.dataLayer[1].event")=='gtm.js'
                else:
                    assert '/gtag/js?id='+tag_id in seen[0]
                    assert page.evaluate("window.dataLayer[1][0]")=='config'
            context.close()
        browser.close()


def test_container_install_code(client):
    code="""<script async src="https://www.googletagmanager.com/gtm.js?id=GTM-ABC12345"></script>
<script>window.dataLayer = window.dataLayer || [];function gtag(){dataLayer.push(arguments);}gtag('js', new Date());</script>"""
    response=client.put('/api/settings',json={'google_analytics_id':code})
    assert response.status_code==200,response.text
    assert response.json()['google_analytics_id']=='GTM-ABC12345'
    assert client.put('/api/settings',json={'google_analytics_id':'GTM-ABC12345 G-ABC1234567'}).status_code==422
