import re
from fastapi import HTTPException
from app.services import storage as store

def generate(service,token):
    if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,200}',token): raise HTTPException(422,'所有権確認の識別子が不正です')
    if service=='google':
        value=token if token.startswith('google') else 'google'+token
        name=value+'.html';content='google-site-verification: '+name
    elif service=='bing':
        name='BingSiteAuth.xml';content='<?xml version="1.0"?><users><user>'+token+'</user></users>'
    else: raise HTTPException(422,'GoogleまたはBingを指定してください')
    path=store.safe(store.DATA.parent/'reports/site',name);store.atomic(path,content)
    return dict(name=name,path=str(path),download='/api/seo/verification/'+name)
