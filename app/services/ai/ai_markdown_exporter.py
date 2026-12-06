import re
from bs4 import NavigableString

def markdown(node):
    """Readable Markdown, retaining tables/math/figures as portable inline HTML."""
    if isinstance(node,NavigableString): return str(node)
    tag=node.name
    if tag in ('table','figure','math','svg'): return '\n\n'+str(node)+'\n\n'
    if tag=='pre':
        if node.find('svg'): return '\n\n'+str(node.find('svg'))+'\n\n'
        text=node.get_text(); fence='`'*max(3,1+max((len(m[0]) for m in re.finditer(r'`+',text)),default=0))
        return '\n\n'+fence+'\n'+text+'\n'+fence+'\n\n'
    content=''.join(markdown(c) for c in node.children)
    if tag and re.fullmatch(r'h[1-6]',tag): return '\n\n'+'#'*int(tag[1])+' '+content.strip()+'\n\n'
    if tag=='a': return '['+content+']('+node['href']+')' if node.get('href') else content
    if tag=='img': return '!['+node.get('alt','')+']('+node.get('src','')+')'
    if tag=='li': return '\n- '+content.strip()
    if tag=='code': return '`'+content+'`'
    if tag in ('strong','b'): return '**'+content+'**'
    if tag in ('em','i'): return '*'+content+'*'
    if tag=='br': return '\n'
    if tag in ('p','section','div','details','summary','ul','ol','blockquote'): return '\n\n'+content+'\n\n'
    return content

def export(soup,title):
    return '# '+title+'\n\n'+re.sub(r'\n{3,}','\n\n',markdown(soup)).strip()+'\n'
