"""Export a selected article index; never publish article bodies implicitly."""
import uuid
from datetime import datetime
from fastapi import HTTPException
from app.config import settings
from app.services import exporter as ex
from app.services import storage as store

def export_catalog(kind, ids):
    if kind not in ('html','pdf','all'):
        raise HTTPException(400,'出力形式が不正です')
    if not isinstance(ids,list) or not all(isinstance(x,str) for x in ids) or len(ids)>10000:
        raise HTTPException(422,'掲載記事の指定が不正です')
    with store.LOCK:
        ex.recover_exports()
        config=settings()
        rows=[]
        for aid in dict.fromkeys(ids):
            meta=store.read(aid)['metadata']
            output=store.safe(ex.EXPORT,aid)
            base=config['base_url'].rstrip('/')
            from app.services.seo.metadata_generator import defaults,public_path
            canonical=(base+'/'+public_path(meta)+'/' if base else defaults(meta)['canonical'])
            rows.append({**{k:meta[k] for k in ('id','title','emoji','category','tags','status','created_at','updated_at')},
                         'html':f'../{aid}/index.html' if (output/'index.html').is_file() else None,
                         'pdf':f'../{aid}/article.pdf' if (output/'article.pdf').is_file() else None,
                         'public_url':canonical if canonical and (output/'index.html').is_file() else None})
        stage=store.safe(ex.EXPORT,'.stage-'+uuid.uuid4().hex)
        old=store.safe(ex.EXPORT,'.previous-'+uuid.uuid4().hex)
        target=store.safe(ex.EXPORT,'catalog')
        record=store.safe(ex.EXPORT,'.catalog-transaction.json')
        stage.mkdir(parents=True)
        try:
            vendor=ex.ROOT/'app/static/vendor'
            assets=stage/'assets'
            assets.mkdir()
            store.atomic(assets/'analytics.js',(ex.ROOT/'app/static/analytics.js').read_bytes())
            store.atomic(assets/'font.css',(vendor/'font.css').read_bytes())
            ex.copy_assets(vendor/'files', assets/'files',lambda directory,names:[n for n in names if not n.endswith('-400-normal.woff2')])
            store.atomic(assets/'catalog.css',(ex.ROOT/'app/static/css/catalog.css').read_bytes())
            store.atomic(assets/'profile.css',(ex.ROOT/'app/static/css/profile.css').read_bytes())
            ex.copy_assets(vendor/'licenses',assets/'licenses')
            if config['logo']:
                source=store.safe(ex.ROOT/'app/static/branding',config['logo'])
                store.atomic(assets/config['logo'],source.read_bytes())
            if config['profile_enabled'] and config['profile_avatar']:
                source=store.safe(ex.ROOT/'app/static/branding',config['profile_avatar'])
                store.atomic(assets/config['profile_avatar'],source.read_bytes())
            from app.services.license_catalog import load as load_licenses, write_page, footer_settings
            values=dict(license_groups=load_licenses(ex.ROOT),config=config,articles=rows,generated_at=datetime.now().astimezone().strftime('%Y-%m-%d %H:%M'),has_pdf=kind in ('pdf','all'))
            write_page(stage,config)
            template=ex.ENV.get_template('catalog.html')
            store.atomic(stage/'index.html',template.render(**values,printing=False))
            store.dump(stage/'manifest.json',dict(footer_settings=footer_settings(config),google_analytics_id=config.get('google_analytics_id',''),url_policy=2,ids=list(dict.fromkeys(ids)),all_published=all(r['status']=='published' for r in rows),base_url=config['base_url'].rstrip('/')))
            if kind in ('pdf','all'):
                store.atomic(stage/'print.html',template.render(**values,printing=True))
                ex.pdf(stage,dict(pdf_template='journal',landscape=False))
                ex.retry_io(lambda:(stage/'article.pdf').rename(stage/'catalog.pdf'))
                (stage/'print.html').unlink()
            store.dump(record,dict(target=target.name,stage=stage.name,old=old.name))
            ex.recover_transaction(record.name)
            return dict(html='/export/catalog/index.html',pdf='/export/catalog/catalog.pdf' if kind in ('pdf','all') else None,count=len(rows))
        finally:
            if stage.exists() and not record.exists():
                ex.cleanup_temporary(stage)
