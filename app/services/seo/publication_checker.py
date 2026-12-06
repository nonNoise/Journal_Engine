"""Explicit, bounded online checks. A successful fetch is not search indexing."""
import ipaddress
import socket
import time
import json
from urllib.parse import urlparse,urljoin
import httpx
from bs4 import BeautifulSoup
from fastapi import HTTPException
from app.services import storage as store,exporter
from app.services.seo.metadata_generator import valid_url
from app.services.seo.publication import reports

def fetch(url):
    if not valid_url(url): raise HTTPException(400,'確認対象はHTTPSの公開URLにしてください')
    host=urlparse(url).hostname
    addresses=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(row[4][0]).is_global for row in addresses):
        raise HTTPException(400,'ローカル・プライベートネットワークのURLは公開確認の対象外です')
    with httpx.Client(timeout=15,follow_redirects=False,trust_env=False) as client:
        with client.stream('GET',url) as response:
            if response.headers.get('content-type','').split(';')[0] in ('application/pdf','image/png','image/jpeg','image/webp'):
                return response.status_code,dict(response.headers),b''
            data=bytearray()
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data)>4*1024*1024: raise HTTPException(400,'HTML・テキストの確認対象が4MBを超えています')
            return response.status_code,dict(response.headers),bytes(data)

def check(aid):
    file=store.safe(exporter.EXPORT,aid+'/public-metadata.json')
    if not file.exists(): raise HTTPException(400,'先にHTMLを出力してください')
    snapshot=json.loads(file.read_text('utf-8'));url=snapshot.get('seo',{}).get('canonical','')
    from app.config import settings
    if snapshot.get('seo',{}).get('base_url','').rstrip('/')!=settings().get('base_url','').rstrip('/'):
        raise HTTPException(400,'公開先ベースURLが変更されています。再出力・再送信してから確認してください。')
    started=time.monotonic()
    try:
        status,headers,body=fetch(url)
        soup=BeautifulSoup(body,'html.parser');canonical=soup.select_one('link[rel=canonical]');robots=soup.select_one('meta[name=robots]')
        checks=[dict(name='HTTP',ok=status==200,value=status),dict(name='HTTPS',ok=True,value=url),dict(name='Canonical',ok=bool(canonical and canonical.get('href')==url),value=canonical.get('href','') if canonical else ''),
                dict(name='robots',ok=bool(robots and robots.get('content')==snapshot['seo']['robots']),value=robots.get('content','') if robots else ''),
                dict(name='X-Robots-Tag',ok='noindex' not in headers.get('x-robots-tag','').lower(),value=headers.get('x-robots-tag','未設定')),
                dict(name='本文',ok=bool(soup.select_one('article')),value=len(body))]
        try: graphs=[json.loads(s.get_text()) for s in soup.select('script[type="application/ld+json"]')];good=bool(graphs)
        except ValueError: good=False
        checks.append(dict(name='JSON-LD',ok=good,value='構文確認'))
        targets=list(dict.fromkeys([urljoin(url,p) for p in ('index.md','article.json')]+([urljoin(url,'article.pdf')] if snapshot.get('has_pdf') else [])+[urljoin(url,i.get('src','')) for i in soup.select('img')]))[:30]
        for target in targets:
            if urlparse(target).netloc!=urlparse(url).netloc: continue
            code,_,_=fetch(target);checks.append(dict(name='リンク',ok=code==200,value=target+' — '+str(code)))
        base=snapshot['seo'].get('base_url')
        if base:
            code,_,xml=fetch(base+'/sitemap.xml')
            from xml.etree import ElementTree as ET
            try: listed=any(n.text==url for n in ET.fromstring(xml).iter() if n.tag.endswith('}loc'))
            except ET.ParseError: listed=False
            checks.append(dict(name='サイトマップ',ok=code==200 and listed,value=base+'/sitemap.xml'))
        result=dict(url=url,version=snapshot.get('version'),checked_at=store.now(),response_ms=round((time.monotonic()-started)*1000),checks=checks,indexing='未確認（検索登録とは別です）')
        directory=reports(aid);directory.mkdir(parents=True,exist_ok=True);store.dump(directory/'link-check.json',result)
        return result
    except HTTPException: raise
    except Exception as exc: raise HTTPException(400,'公開URLの確認に失敗しました。DNS・HTTPS・接続状態を確認してください') from exc
