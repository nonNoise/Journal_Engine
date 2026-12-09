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
