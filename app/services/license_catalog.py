"""Read build-generated dependency reports without executing package metadata."""
from urllib.parse import quote


def load(root):
    notices=root/'app/static/vendor/licenses'
    available=sorted(p.name for p in notices.iterdir() if p.is_file()) if notices.is_dir() else []
    groups=[]
    for title,filename,prefix in (
        ('JavaScript・表示関連','THIRD_PARTY_LICENSES.md','node_modules_'),
        ('Python・生成処理関連','PYTHON_THIRD_PARTY_LICENSES.md','python_'),
    ):
        rows=[]
        for line in (root/'docs/licenses'/filename).read_text('utf-8').splitlines():
            if not line.startswith('| '): continue
            cells=[c.strip() for c in line.strip().strip('|').split('|')]
            if len(cells)!=3 or cells[0]=='Package': continue
            name,version,license=cells
            start=prefix+name.replace('/','_')+'_'
            links=[dict(name=n[len(start):],url='assets/licenses/'+quote(n,safe='')) for n in available if n.startswith(start)]
            if license in ('See distributed notice','See distributed license'):
                license='同梱のライセンス原文を参照'
            rows.append(dict(name=name,version=version,license=license,notices=links))
        groups.append(dict(title=title,rows=rows))
    return groups


def footer_settings(config):
    defaults=dict(footer_banner='',footer_banner_url='',footer_banner_alt='',footer_license_enabled=True,footer_license_label='ライセンス')
    return {key:config.get(key,value) for key,value in defaults.items() if config.get(key,value)!=value}


def write_page(stage, config, article=False):
    from app.services import exporter as ex, storage as store
    rows=load(ex.ROOT)
    if article:
        for group in rows:
            for row in group['rows']:
                for notice in row['notices']:
                    notice['url']=notice['url'].replace('assets/licenses/','assets/vendor/licenses/',1)
    store.atomic(stage/'licenses.html',ex.ENV.get_template('licenses.html').render(config=config,license_groups=rows))
    if config.get('footer_banner'):
        source=store.safe(ex.ROOT/'app/static/branding',config['footer_banner'])
        import io
        from PIL import Image, ImageOps
        with Image.open(source) as original:
            image=ImageOps.exif_transpose(original).convert('RGBA')
            image.thumbnail((234,60),Image.Resampling.LANCZOS)
            output=io.BytesIO()
            image.save(output,format='WEBP',quality=82,method=6)
            store.atomic(stage/'assets/footer-banner.webp',output.getvalue())
