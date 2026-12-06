import io
import json
import shutil
from urllib.parse import urlparse, parse_qs
from xml.etree import ElementTree as ET
from bs4 import BeautifulSoup
from PIL import Image
from test_app import client,create
from app.services import storage,exporter,publisher
from app.services.seo import publication_checker

def test_public_revision_metadata_dataset_images_and_upload(client):
    aid,a=create(client)
    client.put('/api/settings',json={'base_url':'https://example.com/journal'})
    image=io.BytesIO();Image.new('RGB',(1200,480),'navy').save(image,format='PNG')
    img=client.post(f'/api/articles/{aid}/images',files={'file':('chart.png',image.getvalue())}).json()['path']
    data=client.post(f'/api/articles/{aid}/attachments',files={'file':('実測.csv',b'time,volts\n1,24')}).json()['path']
    private=client.post(f'/api/articles/{aid}/attachments',files={'file':('private.txt',b'PRIVATE_BYTES')}).json()['path']
    a['markdown']=f'# 実験結果\nEtherCAT jitter measured.\n\n![]({img})\n![]({img})\n\n[内部]({private})\n\n:::ai ChatGPT {{"prompt":"SECRET_PROMPT","url":"https://secret.example"}}\n仮説です\n:::\n'
    a['metadata'].update(status='published',public_attachments=[data])
    a['metadata']['seo'].update(slug='ethercat/cm4-jitter',english_title='EtherCAT jitter',english_abstract='Measured cycle jitter.',keywords=['EtherCAT','FAKE_KEYWORD'],
        datasets=[dict(name='Jitter data',description='Measured voltages',path=data,license='CC-BY-4.0',variableMeasured='voltage',unit='V')],
        images={img:dict(alt='実測波形',caption='計測結果',filename='jitter-waveform',license='CC-BY-4.0')},optimize_images=True,ai_training='disallow')
    response=client.put('/api/articles/'+aid,json=a);assert response.status_code==200,response.text;a=response.json()
    result=client.post(f'/api/articles/{aid}/export/html',json={'version':a['version']});assert result.status_code==200,result.text
    root=exporter.EXPORT/aid;soup=BeautifulSoup((root/'index.html').read_text('utf-8'),'html.parser')
    assert len(soup.select('h1'))==1
    canonical='https://example.com/journal/ethercat/cm4-jitter/'
    assert parse_qs(urlparse(soup.select_one('.share-x')['href']).query)['url']==[canonical]
    assert parse_qs(urlparse(soup.select_one('.share-facebook')['href']).query)['u']==[canonical]
    assert soup.select_one('meta[name="twitter:image"]')['content']==canonical+'ogp.png'
    assert soup.select_one('meta[property="og:image:width"]')['content']=='1200'
    assert soup.select_one('.share-image')['download']==aid+'-ogp.png'
    catalog=client.post('/api/catalog/export/html',json={'ids':[aid]})
    assert catalog.status_code==200,catalog.text
    catalog_html=BeautifulSoup((exporter.EXPORT/'catalog/index.html').read_text('utf-8'),'html.parser')
    assert len(catalog_html.select('.social-links a'))==2
    assert soup.select_one('link[rel=canonical]')['href']=='https://example.com/journal/ethercat/cm4-jitter/'
    graph=json.loads(soup.select_one('script[type="application/ld+json"]').string)
    assert any(n['@type']=='Dataset' for n in graph['@graph'])
    assert 'FAKE_KEYWORD' not in graph['@graph'][0]['keywords']
    assert soup.select_one('img')['width']=='1200'
    assert soup.select_one('img')['src']=='img/jitter-waveform.webp'
    assert '480w' in soup.select_one('img')['srcset']
    assert (root/'img/jitter-waveform-960w.webp').exists()
    assert (root/img).exists() and (root/'img/jitter-waveform.webp').exists()
    assert (root/data).exists() and not (root/private).exists()
    for name in ('index.html','index.md','article.json','public-metadata.json'):
        text=(root/name).read_text('utf-8')
        assert 'SECRET_PROMPT' not in text and 'secret.example' not in text and 'PRIVATE_BYTES' not in text
    exported=json.loads((root/'article.json').read_text('utf-8'));assert exported['version']==a['version']
    assert '生成AIによる回答' in (root/'index.md').read_text('utf-8')
    assert Image.open(root/'ogp.png').size==(1200,630)
    for name in ('sitemap.xml','sitemap-images.xml','rss.xml','atom.xml'): ET.parse(exporter.EXPORT/name)
    sitemap=(exporter.EXPORT/'sitemap.xml').read_text('utf-8');assert 'ethercat/cm4-jitter/' in sitemap
    original_date=a['metadata']['updated_at']
    same=client.put('/api/articles/'+aid,json=a).json();assert same['metadata']['updated_at']==original_date
    assert (exporter.EXPORT/'sitemap.xml').read_text('utf-8')==sitemap
    plan=publisher.prepare(dict(target='github',mode='public',ids=[aid],config={'github':{'owner':'owner','repo':'journal'}}))
    files=publisher.PLANS[plan['id']]['files'];assert 'ethercat/cm4-jitter/index.md' in files and 'sitemap.xml' in files
    assert 'robots.txt' not in files and not any(p.startswith('reports/') for p in files)
    assert (storage.DATA.parent/'reports'/aid/'robots.example.txt').exists()
    qa=storage.ROOT/'test-results';qa.mkdir(exist_ok=True);shutil.copy2(root/'ogp.png',qa/'seo-ogp.png')
    shutil.copy2(root/'index.html',qa/'seo.html')
    a['metadata']['seo']['indexable']=False
    assert client.put('/api/articles/'+aid,json=a).status_code==200
    assert 'ethercat/cm4-jitter/' not in (exporter.EXPORT/'sitemap.xml').read_text('utf-8')

def test_slug_collision_unsafe_metadata_and_private_dataset(client):
    aid,a=create(client);other,b=create(client)
    a['metadata']['seo']['slug']='permanent'
    a=client.put('/api/articles/'+aid,json=a).json()
    b['metadata']['seo']['slug']='permanent'
    assert client.put('/api/articles/'+other,json=b).status_code==422
    b['metadata']['seo']['slug']='../escape'
    assert client.put('/api/articles/'+other,json=b).status_code==422
    a['metadata']['title']='Changed title'
    a=client.put('/api/articles/'+aid,json=a).json();assert a['metadata']['seo']['slug']=='permanent'
    for url in ('javascript:alert(1)','https://user:pass@example.com/','https://example.com/?q=x','https://example.com/\nheader'):
        bad={**a,'metadata':a['metadata']|{'seo':a['metadata']['seo']|{'canonical':url}}}
        assert client.put('/api/articles/'+aid,json=bad).status_code==422
    data=client.post(f'/api/articles/{aid}/attachments',files={'file':('secret.csv',b'private')}).json()['path']
    a['metadata']['seo']['datasets']=[dict(name='Secret',description='Do not publish',path=data)]
    a=client.put('/api/articles/'+aid,json=a).json()
    assert client.post(f'/api/articles/{aid}/export/html',json={'version':a['version']}).status_code==400

def test_json_ld_injection_and_draft_exclusion(client):
    aid,a=create(client)
    a['metadata']['title']='</script><script>alert(1)</script>'
    a['markdown']='## Plain\nThis article is a draft.'
    a=client.put('/api/articles/'+aid,json=a).json()
    response=client.post(f'/api/articles/{aid}/export/html',json={'version':a['version']});assert response.status_code==200,response.text
    soup=BeautifulSoup((exporter.EXPORT/aid/'index.html').read_text('utf-8'),'html.parser')
    assert len(soup.select('script'))==1
    assert 'noindex' in soup.select_one('meta[name=robots]')['content']
    json.loads(soup.select_one('script').string)
    assert json.loads((exporter.EXPORT/'articles.json').read_text('utf-8'))==[]
    try: publisher.prepare(dict(target='github',ids=[aid],config={'github':{'owner':'owner','repo':'repo'}}))
    except Exception as e: assert e.status_code==400
    else: raise AssertionError('Draft was uploadable')

def test_verification_files_are_separate_from_public_output(client):
    response=client.post('/api/seo/verification',json={'service':'google','token':'googleabc123'})
    assert response.status_code==200,response.text
    result=response.json()
    assert client.get(result['download']).text=='google-site-verification: googleabc123.html'
    assert not (exporter.EXPORT/'googleabc123.html').exists()
    assert client.post('/api/seo/verification',json={'service':'google','token':'../unsafe'}).status_code==422
    result=client.post('/api/seo/verification',json={'service':'bing','token':'ABCDEF'}).json()
    assert ET.fromstring(client.get(result['download']).text).find('user').text=='ABCDEF'

def test_static_math_diagrams_and_remote_checks(client,monkeypatch):
    aid,a=create(client);client.put('/api/settings',json={'base_url':'https://example.com/journal'})
    a['metadata']['status']='published';a['markdown']='## Diagram\n\n$$x^2$$\n\n```mermaid\ngraph LR\n A[Measured] --> B[Result]\n```'
    a=client.put('/api/articles/'+aid,json=a).json()
    response=client.post(f'/api/articles/{aid}/export/html',json={'version':a['version']});assert response.status_code==200,response.text
    root=exporter.EXPORT/aid;html=(root/'index.html').read_bytes();soup=BeautifulSoup(html,'html.parser')
    assert soup.select_one('svg') and soup.select_one('.katex')
    assert soup.select_one('a.header-anchor-link')['tabindex']=='-1'
    assert soup.select_one('a.header-anchor-link')['href']=='#section-1'
    assert not soup.select('script[src]') and not (root/'assets/vendor/article.js').exists()
    def fetch(url):
        if url.endswith('sitemap.xml'):return 200,{},(exporter.EXPORT/'sitemap.xml').read_bytes()
        return (200,{},html) if url.endswith('/') else (200,{},b'content')
    monkeypatch.setattr(publication_checker,'fetch',fetch)
    result=client.post(f'/api/articles/{aid}/publication-check').json()
    assert all(c['ok'] for c in result['checks']),result
    assert result['indexing'].startswith('未確認')
    assert (storage.DATA.parent/'reports'/aid/'link-check.json').exists()
    client.delete('/api/articles/'+aid)
    assert aid not in (exporter.EXPORT/'sitemap.xml').read_text('utf-8')


def test_base_url_change_refreshes_entire_upload(client):
    aid,a=create(client)
    client.put('/api/settings',json={'base_url':'https://old.example/site','back_url':'https://old.example/return'})
    a['metadata']['status']='published'
    a['metadata']['seo'].update(slug='category/note',canonical='https://old.example/custom/')
    a=client.put('/api/articles/'+aid,json=a).json()
    assert client.post(f'/api/articles/{aid}/export/html',json={'version':a['version']}).status_code==200
    assert client.post('/api/catalog/export/html',json={'ids':[aid]}).status_code==200
    client.put('/api/settings',json={'base_url':'https://new.example/journal/'})
    plan=publisher.prepare(dict(target='github',mode='public',ids=[aid],include_catalog=True,config={'github':{'owner':'owner','repo':'journal'}}))
    files=publisher.PLANS[plan['id']]['files']
    for name in ('index.html','catalog/index.html','category/note/index.html','category/note/article.json','category/note/public-metadata.json','category/note/citation.bib','sitemap.xml','rss.xml','atom.xml'):
        assert b'old.example' not in files[name],name
    soup=BeautifulSoup(files['category/note/index.html'],'html.parser')
    assert soup.select_one('.brand-home')['href']=='https://new.example/journal/'
    assert soup.select_one('link[rel=canonical]')['href']=='https://new.example/journal/category/note/'
    assert soup.select_one('footer a:last-child')['href']=='https://new.example/journal/'
    assert storage.read(aid)['version']==a['version']
    snapshot=exporter.EXPORT/aid/'public-metadata.json'
    legacy=json.loads(snapshot.read_text('utf-8'));legacy.pop('url_policy')
    snapshot.write_text(json.dumps(legacy),encoding='utf-8')
    (exporter.EXPORT/aid/'index.html').write_text('old.example stale HTML',encoding='utf-8')
    plan=publisher.prepare(dict(target='github',mode='public',ids=[aid],include_catalog=True,config={'github':{'owner':'owner','repo':'journal'}}))
    assert b'old.example' not in publisher.PLANS[plan['id']]['files']['category/note/index.html']
    client.put('/api/settings',json={'base_url':'https://third.example'})
    import pytest
    from fastapi import HTTPException
    with pytest.raises(HTTPException,match='再確認'):
        publisher.start(plan['id'],{},True)
