"""Build indexes from committed public snapshots, never unsaved article text."""
import json
from datetime import datetime,timezone
from email.utils import format_datetime
from urllib.parse import urljoin,urlparse
from xml.etree import ElementTree as ET
from app.services import storage as store

FILES=('sitemap.xml','sitemap-images.xml','rss.xml','atom.xml','llms.txt','articles.json','articles.jsonl')

def snapshots(export_root, replacement=None):
    records=[]
    for file in export_root.glob('*/public-metadata.json'):
        if file.parent.name.startswith('.'): continue
        row=json.loads(store.safe(file.parent,file.name).read_text('utf-8'))
        if replacement and row['id']==replacement['id']: continue
        records.append(row)
    if replacement: records.append(replacement)
    return records

def current_urls(records, config):
    base=config.get('base_url','').rstrip('/')
    if not base: return records
    return [r|{'seo':r.get('seo',{})|{'base_url':base,'canonical':base+'/'+r.get('seo',{}).get('public_path',r['id'])+'/'}} for r in records]


def eligible(records):
    selected=[]
    for row in records:
        try: current=store.read(row['id'])['metadata']
        except Exception: continue
        if row.get('status')!='published' or current['status']!='published': continue
        if not row.get('seo',{}).get('indexable',True) or not current.get('seo',{}).get('indexable',True): continue
        selected.append(row)
    return sorted(selected,key=lambda r:r.get('seo',{}).get('published_at',r['created_at']),reverse=True)

def build(records,config):
    rows=eligible(current_urls(records,config));base=config.get('base_url','').rstrip('/')
    sm=ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    images=ET.Element('urlset',{'xmlns':'http://www.sitemaps.org/schemas/sitemap/0.9','xmlns:image':'http://www.google.com/schemas/sitemap-image/1.1'})
    rss=ET.Element('rss',version='2.0');channel=ET.SubElement(rss,'channel')
    for k,v in [('title',config['company']),('link',base+'/'),('description',config.get('intro_description') or config['company'])]: ET.SubElement(channel,k).text=v
    atom=ET.Element('feed',xmlns='http://www.w3.org/2005/Atom')
    ET.SubElement(atom,'title').text=config['company'];ET.SubElement(atom,'id').text=base+'/' if base else 'urn:journal-engine:journal'
    if base: ET.SubElement(atom,'link',href=base+'/atom.xml',rel='self')
    def date(value):
        d=datetime.fromisoformat(value)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    latest=max((r.get('seo',{}).get('modified_at',r['created_at']) for r in rows),default='1970-01-01T00:00:00+00:00')
    ET.SubElement(atom,'updated').text=date(latest).isoformat()
    index=[];llms=['# '+config['company'],'',config.get('intro_description',''),'','## Articles']
    for r in rows:
        seo=r.get('seo',{});url=seo.get('canonical','');path=seo.get('public_path',r['id']);title=seo.get('title',r['title']);description=seo.get('description','')
        item={k:r[k] for k in ('id','title','emoji','category','tags')}
        item.update(date=r['created_at'][:10],html=path+'/index.html',pdf=path+'/article.pdf' if r.get('has_pdf') else None,url=url,markdown=path+'/index.md',json=path+'/article.json',description=description,version=r.get('version'))
        index.append(item)
        if not url: continue
        node=ET.SubElement(sm,'url');ET.SubElement(node,'loc').text=url;ET.SubElement(node,'lastmod').text=seo['modified_at']
        image_node=ET.SubElement(images,'url');ET.SubElement(image_node,'loc').text=url
        for img in [{'src':'ogp.png'}]+r.get('images',[]):
            child=ET.SubElement(image_node,'image:image');ET.SubElement(child,'image:loc').text=urljoin(url,img['src'])
        post=ET.SubElement(channel,'item')
        for k,v in [('title',title),('link',url),('description',description),('pubDate',format_datetime(date(seo['published_at']))),('category',r['category'])]: ET.SubElement(post,k).text=v
        ET.SubElement(post,'guid',isPermaLink='false').text='urn:journal-engine:'+r['id']
        ET.SubElement(post,'{http://purl.org/dc/elements/1.1/}creator').text=seo.get('author','')
        entry=ET.SubElement(atom,'entry')
        for k,v in [('id','urn:journal-engine:'+r['id']),('title',title),('summary',description),('published',date(seo['published_at']).isoformat()),('updated',date(seo['modified_at']).isoformat())]: ET.SubElement(entry,k).text=v
        ET.SubElement(entry,'link',href=url)
        author=ET.SubElement(entry,'author');ET.SubElement(author,'name').text=seo.get('author','')
        if seo.get('ai_search')!='disallow': llms.append('- ['+title.replace('\n',' ')+']('+urljoin(url,'index.md')+'): '+description.replace('\n',' '))
    xml=lambda el:ET.tostring(el,encoding='utf-8',xml_declaration=True).decode()
    return {'sitemap.xml':xml(sm),'sitemap-images.xml':xml(images),'rss.xml':xml(rss),'atom.xml':xml(atom),
            'articles.json':json.dumps(index,ensure_ascii=False,indent=2),'articles.jsonl':'\n'.join(json.dumps(r,ensure_ascii=False) for r in index)+'\n','llms.txt':'\n'.join(llms)+'\n'}

def refresh():
    from app.services import exporter
    from app.config import settings
    if not exporter.EXPORT.exists(): return
    for name,body in build(snapshots(exporter.EXPORT),settings()).items(): store.atomic(exporter.EXPORT/name,body)

def server_examples(records,config):
    base=config.get('base_url','').rstrip('/')
    robots=['# Candidate only. Merge into the existing robots.txt at the origin root.','User-agent: *','Allow: /','']
    for agent,field in [('OAI-SearchBot','ai_search'),('GPTBot','ai_training')]:
        rules=[]
        for row in records:
            seo=row.get('seo',{})
            if seo.get(field)=='disallow' and seo.get('canonical'):
                rules.append('Disallow: '+urlparse(seo['canonical']).path.rstrip('/')+'/')
        if rules: robots.extend(['User-agent: '+agent,*rules,''])
    if base: robots.append('Sitemap: '+base+'/sitemap.xml')
    return '\n'.join(robots)+'\n'
