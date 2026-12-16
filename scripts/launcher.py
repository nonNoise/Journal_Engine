"""Local-only launcher. Shutdown uses a per-run secret, never a broad process kill."""
import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.config import settings

STATE=ROOT/'.runtime/server.json'

def get(url):
    with urllib.request.urlopen(url,timeout=1) as response:
        return json.load(response)

def main():
    open_browser='--no-browser' not in sys.argv[1:]
    if len(sys.argv)>1 and sys.argv[1]=='stop':
        if not STATE.exists():
            print('No managed server is recorded.')
            return
        state=json.loads(STATE.read_text('utf-8'))
        request=urllib.request.Request(state['url']+'/api/shutdown',data=b'',headers={'x-shutdown-token':state['secret']},method='POST')
        try:
            with urllib.request.urlopen(request,timeout=5) as response: response.read()
            for _ in range(30):
                try:
                    if get(state['url']+'/api/session').get('instance')!=state.get('instance'): break
                except OSError: break
                time.sleep(.1)
            else: raise RuntimeError('Shutdown did not finish; retry stop.')
            STATE.unlink(missing_ok=True)
            print('Journal server stopped.')
        except Exception as exc:
            raise SystemExit('Could not stop the recorded Journal server: '+str(exc))
        return
    version=json.loads((ROOT/'package.json').read_text('utf-8'))['version']
    print(f'Journal Engine v{version}  {ROOT}',flush=True)
    port=settings()['port']
    url=f'http://127.0.0.1:{port}'
    if STATE.exists():
        try:
            state=json.loads(STATE.read_text('utf-8'))
            session=get(state['url']+'/api/session')
            if session.get('instance')==state.get('instance') and session.get('app_info',{}).get('root')==str(ROOT):
                if state.get('version')!=version:
                    raise SystemExit('Save your work, then run python journal.py stop and python journal.py to apply this update.')
                print('Running: '+state['url'])
                if open_browser: webbrowser.open(state['url'])
                return
        except Exception: pass
    try:
        other=get(url+'/api/session').get('app_info',{}).get('root')
    except (OSError,ValueError,AttributeError):
        other=None
    if other:
        if Path(other)==ROOT:
            raise SystemExit(f'{url} already serves this folder. Check the existing server before restarting.')
        print(f'{url} is running Journal from {other}. Looking for a free local port.')
        for candidate in range(port+1,min(port+21,65536)):
            with socket.socket() as probe:
                try:
                    probe.bind(('127.0.0.1',candidate))
                except OSError:
                    continue
            port=candidate
            url=f'http://127.0.0.1:{port}'
            break
        else:
            raise SystemExit('No free local port found. Change the configured port.')
    STATE.parent.mkdir(exist_ok=True)
    secret=secrets.token_urlsafe(32)
    instance=secrets.token_hex(16)
    env=os.environ.copy()
    env['AN_SHUTDOWN_TOKEN']=secret
    env['AN_INSTANCE_ID']=instance
    log=(STATE.parent/'server.log').open('ab')
    flags=subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0
    child=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log,creationflags=flags)
    for _ in range(80):
        if child.poll() is not None: raise SystemExit('Server startup failed. See .runtime/server.log (port may be in use).')
        try:
            if get(url+'/api/session').get('instance') != instance:
                time.sleep(.25)
                continue
            # Confirm this child is still running before recording ownership.
            time.sleep(.2)
            if child.poll() is not None: raise SystemExit('Server startup failed: port in use.')
            STATE.write_text(json.dumps(dict(pid=child.pid,url=url,secret=secret,instance=instance,version=version)),encoding='utf-8')
            if open_browser: webbrowser.open(url)
            print('Started '+url)
            return
        except OSError: time.sleep(.25)
    child.terminate()
    raise SystemExit('Server did not become ready. See .runtime/server.log.')

if __name__=='__main__': main()
