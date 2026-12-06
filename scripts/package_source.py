"""Create a source-only release without articles, credentials or installed tools."""
import json
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FILES={'.gitignore','.gitattributes','LICENSE','README.md','config.example.toml',
       'package.json','package-lock.json','requirements.txt','requirements.lock.txt',
       'pytest.ini','journal.py'}
DIRECTORIES=('app','docs','frontend','scripts','tests')

def source_files():
    for name in sorted(FILES):
        path=ROOT/name
        if not path.is_file(): raise RuntimeError('Missing release file: '+name)
        yield path
    for directory in DIRECTORIES:
        base=ROOT/directory
        if not base.is_dir(): raise RuntimeError('Missing source directory: '+directory)
        for path in sorted(base.rglob('*')):
            relative=path.relative_to(ROOT)
            if any(p in ('node_modules','__pycache__') for p in relative.parts): continue
            if relative.as_posix().startswith('app/static/vendor/'): continue
            if relative.as_posix().startswith('app/static/branding/') and path.name!='.gitkeep': continue
            if path.suffix in ('.pyc','.pyo','.log','.pem','.key','.pfx','.p12') or path.name.startswith('.env'): continue
            if path.is_symlink() or (hasattr(path,'is_junction') and path.is_junction()): raise RuntimeError('Source links are not packaged: '+str(relative))
            if not path.resolve().is_relative_to(ROOT.resolve()): raise RuntimeError('Source path escapes project')
            if path.is_file(): yield path

def main():
    files=list(source_files())
    dest=ROOT/'dist';dest.mkdir(exist_ok=True)
    version=json.loads((ROOT/'package.json').read_text('utf-8'))['version']
    if not all(c.isdigit() or c=='.' for c in version): raise RuntimeError('Invalid release version')
    output=dest/f'ArtifactNoise_Engineering_Journal-{version}-source.zip'
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for file in files:
            archive.write(file,'ArtifactNoise_Engineering_Journal/'+file.relative_to(ROOT).as_posix())
    print(json.dumps(dict(archive=str(output),files=len(files),bytes=output.stat().st_size),ensure_ascii=False))

if __name__=='__main__': main()
