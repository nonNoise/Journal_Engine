"""Python entry point for installation, development and local server control."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request
from scripts import bootstrap

ROOT=Path(__file__).resolve().parent
PYTHON=ROOT/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')

def run(args, **kwargs):
    return subprocess.run([str(a) for a in args],cwd=ROOT,check=True,**kwargs)

def node_tools(require_npm=False):
    bootstrap.activate(ROOT)
    executable=shutil.which('node')
    if not executable: raise RuntimeError('Install Node.js 22.12 or newer first.')
    node=Path(executable).resolve()
    version=json.loads(run([node,'-p','JSON.stringify(process.versions.node.split(".").map(Number))'],capture_output=True,text=True).stdout)
    if tuple(version[:2])<(22,12): raise RuntimeError('Node.js 22.12 or newer is required.')
    if not require_npm: return node,None
    npm=shutil.which('npm')
    candidates=[node.parent/'node_modules/npm/bin/npm-cli.js',node.parent.parent/'lib/node_modules/npm/bin/npm-cli.js']
    if npm:
        resolved=Path(npm).resolve()
        if resolved.name=='npm-cli.js': candidates.insert(0,resolved)
        candidates.append(Path(npm).parent/'node_modules/npm/bin/npm-cli.js')
    cli=next((path for path in candidates if path.is_file()),None)
    if not cli: raise RuntimeError('npm-cli.js was not found. Install Node.js with npm included.')
    # Call npm's JavaScript entry directly; no .bat/.cmd wrapper or shell needed.
    return node,cli

def require_environment():
    if not PYTHON.is_file(): raise RuntimeError('Run: python journal.py setup')

def setup(with_system_deps=False):
    bootstrap.target()
    if not (3,12) <= sys.version_info[:2] <= (3,13):
        raise RuntimeError('Setup currently requires Python 3.12 or 3.13 (dependency compatibility).')
    try:
        node,npm=node_tools(require_npm=True)
    except RuntimeError:
        bootstrap.install(ROOT)
        node,npm=node_tools(require_npm=True)
    print('[1/5] Preparing Python environment', flush=True)
    if not PYTHON.is_file(): run([sys.executable,'-m','venv',ROOT/'.venv'])
    print('[2/5] Installing Python dependencies', flush=True)
    run([PYTHON,'-m','pip','install','-r',ROOT/'requirements.lock.txt'])
    env=os.environ.copy();env['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.runtime/browsers')
    print('[3/5] Installing PDF browser', flush=True)
    browser_args=['--with-deps'] if with_system_deps and sys.platform=='linux' else []
    run([PYTHON,'-m','playwright','install',*browser_args,'chromium'],env=env)
    print('[4/5] Installing frontend dependencies', flush=True)
    command=['ci']
    run([node,npm,*command])
    print('[5/5] Building application', flush=True)
    run([node,ROOT/'scripts/build.mjs'])
    run([PYTHON,ROOT/'scripts/licenses.py'])
    run([PYTHON,'-c',"from playwright.sync_api import sync_playwright; p=sync_playwright().start(); b=p.chromium.launch(); b.close(); p.stop()"],env=env)
    print('Setup complete. Start with: python journal.py')

def status():
    state_file=ROOT/'.runtime/server.json'
    if not state_file.exists(): print('Journal is stopped.');return 1
    try:
        state=json.loads(state_file.read_text('utf-8'))
        with urllib.request.urlopen(state['url']+'/api/session',timeout=2) as response:
            current=json.load(response)
        if current.get('instance')!=state.get('instance'): raise RuntimeError('Instance mismatch')
    except (OSError,ValueError,KeyError,RuntimeError):
        print('No matching Journal server is running.');return 1
    print('Running: '+state['url'])
    print('Folder: '+str(ROOT))
    print('Started version: '+state.get('version','unknown'))
    return 0

def main(argv=None):
    parser=argparse.ArgumentParser(description='ArtifactNoise Engineering Journal - Python launcher')
    parser.add_argument('command',nargs='?',default='start',choices=('setup','start','stop','status','build','test','package','backup','restore'))
    parser.add_argument('--with-system-deps',action='store_true',help='Setup: install Linux browser system packages (may require sudo)')
    parser.add_argument('--repo',help='Backup/restore: OWNER/PRIVATE_REPOSITORY')
    parser.add_argument('--file',help='Restore: downloaded snapshot.zip instead of GitHub')
    parser.add_argument('--branch',help='Backup/restore: repository branch')
    parser.add_argument('--no-browser',action='store_true',help='Start without opening a browser')
    args=parser.parse_args(argv)
    if sys.version_info<(3,12): parser.exit(1,'Python 3.12 or newer is required.\n')
    try:
        if args.command=='setup': setup(args.with_system_deps)
        elif args.command in ('backup','restore'):
            require_environment()
            options=[]
            if args.repo: options += ['--repo',args.repo]
            if args.branch: options += ['--branch',args.branch]
            if args.file: options += ['--file',str(Path(args.file).resolve())]
            run([PYTHON,ROOT/'scripts/personal_backup.py',args.command,*options])
        elif args.command=='status': return status()
        elif args.command=='package': run([sys.executable,ROOT/'scripts/package_source.py'])
        elif args.command=='build':
            require_environment();node,_=node_tools()
            run([node,ROOT/'scripts/build.mjs']);run([PYTHON,ROOT/'scripts/licenses.py'])
        elif args.command=='test':
            require_environment();node,npm=node_tools(require_npm=True)
            run([node,npm,'test']);run([PYTHON,'-m','pytest'])
        elif args.command=='stop':
            run([sys.executable,ROOT/'scripts/launcher.py','stop'])
        else:
            require_environment();node,_=node_tools()
            run([node,ROOT/'scripts/build.mjs','--if-needed'])
            run([PYTHON,ROOT/'scripts/launcher.py',*(['--no-browser'] if args.no_browser else [])])
    except (RuntimeError,OSError,subprocess.CalledProcessError) as exc:
        print('Error: '+str(exc),file=sys.stderr)
        if args.command=='setup':
            print('Fix the error above and rerun setup. On Debian/Ubuntu install python3-venv first; for missing browser libraries use setup --with-system-deps.',file=sys.stderr)
        return 1
    return 0

if __name__=='__main__': raise SystemExit(main())
