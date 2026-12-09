import io
from urllib.parse import urljoin,urlsplit,unquote
from bs4 import BeautifulSoup
from PIL import Image
from test_app import client,create
from app.services import exporter,publisher


def test_footer_page_banner_and_upload_links(client):
    image=io.BytesIO();Image.new('RGB',(420,100),'orange').save(image,format='PNG')
    banner=client.post('/api/settings/logo',files={'file':('banner.png',image.getvalue(),'image/png')}).json()['logo']
    saved=client.put('/api/settings',json={'footer_banner':banner,'footer_banner_url':'https://example.org/about','footer_banner_alt':'会社紹介','footer_license_label':'利用ライブラリ','base_url':'https://example.com/journal'})
    assert saved.status_code==200,saved.text
    aid,a=create(client);a['metadata']['status']='published'
    a=client.put('/api/articles/'+aid,json=a).json()
    assert client.post(f'/api/articles/{aid}/export/html',json={'version':a['version']}).status_code==200
    assert client.post('/api/catalog/export/html',json={'ids':[aid]}).status_code==200
    for folder in (exporter.EXPORT/aid,exporter.EXPORT/'catalog'):
        soup=BeautifulSoup((folder/'index.html').read_text('utf-8'),'html.parser')
        assert not soup.select('.license-table-wrap')
        stamp=soup.select_one('.site-updated time')
        assert stamp and stamp['datetime'].endswith('+09:00') and stamp.text.endswith('JST')
        assert soup.select_one('.footer-banner')['href']=='https://example.org/about'
        assert soup.select_one('.footer-banner img')['alt']=='会社紹介'
        assert soup.select_one('.footer-license').text=='利用ライブラリ'
        assert (folder/'licenses.html').is_file()
        with Image.open(folder/'assets/footer-banner.webp') as reduced:
            assert reduced.width<=234 and reduced.height<=60
            assert reduced.format=='WEBP'
    plan=publisher.prepare(dict(target='github',mode='public',ids=[aid],include_catalog=True,config={'github':{'owner':'owner','repo':'journal'}}))
    files=publisher.PLANS[plan['id']]['files']
    for page in ('index.html','licenses.html','catalog/index.html','catalog/licenses.html',aid+'/index.html',aid+'/licenses.html'):
        soup=BeautifulSoup(files[page],'html.parser')
        for node in soup.select('.site-footer a[href],.site-footer img[src],.license-section a[href]'):
            link=node.get('href',node.get('src'))
            resolved=urlsplit(urljoin('https://local.example/'+page,link))
            if resolved.hostname=='local.example': assert unquote(resolved.path.lstrip('/')) in files
    client.put('/api/settings',json={'footer_license_enabled':False,'footer_banner':''})
    plan=publisher.prepare(dict(target='github',mode='public',ids=[aid],include_catalog=True,config={'github':{'owner':'owner','repo':'journal'}}))
    assert not BeautifulSoup(publisher.PLANS[plan['id']]['files']['index.html'],'html.parser').select('.footer-banner,.footer-license')
    assert BeautifulSoup(publisher.PLANS[plan['id']]['files']['index.html'],'html.parser').select_one('.site-updated')


def test_footer_invalid_settings(client):
    for data in ({'footer_banner_url':'javascript:alert(1)'},{'footer_banner':'../outside.png'},{'footer_license_enabled':'yes'}):
        assert client.put('/api/settings',json=data).status_code==422
