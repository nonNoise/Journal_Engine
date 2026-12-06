import mimetypes
from urllib.parse import urljoin

def generate(meta,seo,images):
    url=seo['canonical']; absolute=lambda p:urljoin(url,p) if url else p
    author={'@type':'Person','name':meta['author']}
    if seo['author_url']: author['url']=seo['author_url']
    publisher={'@type':'Organization','name':seo['company']}
    article={'@type':['Article',seo['schema_type']] if seo['schema_type']!='Article' else 'Article',
        'headline':seo['title'],'description':seo['description'],'author':author,'publisher':publisher,
        'datePublished':seo['published_at'],'dateModified':seo['modified_at'],'inLanguage':seo['language'],
        'keywords':seo['keywords'],'image':absolute('ogp.png')}
    if url: article.update({'@id':url+'#article','mainEntityOfPage':url,'url':url})
    if seo['base_url']: article['isPartOf']={'@type':'WebSite','url':seo['base_url']+'/','name':seo['company']}
    if seo['license']: article['license']=seo['license']
    if seo['citations']: article['citation']=seo['citations']
    if seo['technical']: article['about']=[{'@type':'Thing','name':v} for v in seo['technical'].values() if v]
    graph=[article]
    if seo['base_url'] and url:
        graph.append({'@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':1,'name':seo['company'],'item':seo['base_url']+'/catalog/index.html'},{'@type':'ListItem','position':2,'name':meta['title'],'item':url}]})
    for d in seo['datasets']:
        item={'@type':'Dataset','name':d['name'],'description':d['description'],'creator':{'@type':'Person','name':d.get('creator') or meta['author']},
              'datePublished':d.get('date') or seo['published_at'],
              'distribution':[{'@type':'DataDownload','contentUrl':absolute(d['path']),'encodingFormat':d.get('format') or mimetypes.guess_type(d['path'])[0] or 'application/octet-stream'}]}
        for key in ('license','variableMeasured','measurementTechnique','temporalCoverage'):
            if d.get(key): item[key]=d[key]
        if d.get('unit'): item['variableMeasured']={'@type':'PropertyValue','name':d.get('variableMeasured',''),'unitText':d['unit']}
        if url: item['isPartOf']={'@id':url+'#article'}
        graph.append(item)
    for i in images:
        item={'@type':'ImageObject','contentUrl':absolute(i['src']),'caption':i.get('caption',''),'width':i['width'],'height':i['height']}
        for key in ('license','copyrightNotice'):
            if i.get(key): item[key]=i[key]
        graph.append(item)
    if seo['software_url']: graph.append({'@type':'SoftwareSourceCode','codeRepository':seo['software_url'],'name':meta['title']})
    return {'@context':'https://schema.org','@graph':graph}
