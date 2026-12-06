"""Collect notices for the exact Python lockfile, excluding optional QA-only tools."""
import importlib.metadata
import re
import shutil
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
dest=ROOT/'app/static/vendor/licenses'
dest.mkdir(parents=True,exist_ok=True)
lines=['# Python third-party dependencies','','Locked in requirements.lock.txt. Full available notices are in app/static/vendor/licenses/.','','| Package | Version | License |','|---|---|---|']
for spec in (ROOT/'requirements.lock.txt').read_text('utf-8-sig').splitlines():
    if '==' not in spec: continue
    name=spec.split('==')[0]
    dist=importlib.metadata.distribution(name)
    license=dist.metadata.get('License-Expression') or dist.metadata.get('License') or 'See distributed notice'
    license=license.splitlines()[0].replace('|','/')[:120]
    lines.append(f'| {name} | {dist.version} | {license} |')
    for file in dist.files or []:
        if re.match(r'(?i)(license|copying|notice|authors)',file.name):
            source=Path(dist.locate_file(file))
            if source.is_file(): shutil.copy2(source,dest/('python_'+name+'_'+file.name))
(ROOT/'docs/licenses').mkdir(parents=True,exist_ok=True)
(ROOT/'docs/licenses/PYTHON_THIRD_PARTY_LICENSES.md').write_text('\n'.join(lines)+'\n','utf-8')
