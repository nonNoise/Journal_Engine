"""Network adapters. Credentials stay in memory and are never logged."""
import io
import json
import shlex
import zipfile
from pathlib import Path
import base64
import hashlib
import posixpath
import socket
import stat
import time
import uuid
from urllib.parse import quote
import httpx
import paramiko

class PublishError(Exception):
    pass

def fingerprint(key):
    return 'SHA256:' + base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip('=')

def probe_ssh(host, port):
    with socket.create_connection((host,port),timeout=15) as sock:
        with paramiko.Transport(sock) as transport:
            transport.start_client(timeout=15)
            key=transport.get_remote_server_key()
            return dict(fingerprint=fingerprint(key),algorithm=key.get_name())

class PinnedHostKey(paramiko.MissingHostKeyPolicy):
    def __init__(self, expected): self.expected=expected
    def missing_host_key(self, client, hostname, key):
        if fingerprint(key)!=self.expected:
            raise PublishError('SSHホスト鍵が登録値と一致しません。接続先を確認してください。')

def _mkdir_checked(sftp, path, checked=None):
    current='/'
    for part in path.strip('/').split('/'):
        if not part: continue
        current=posixpath.join(current,part)
        if checked is not None and current in checked: continue
        try:
            info=sftp.lstat(current)
        except FileNotFoundError:
            sftp.mkdir(current)
            info=sftp.lstat(current)
        if not stat.S_ISDIR(info.st_mode):
            raise PublishError('送信先にディレクトリー以外（シンボリックリンク等）があります。')
        if checked is not None: checked.add(current)

def _upload_zip(client, sftp, config, files, progress):
    # Probe before uploading anything. SFTP-only accounts keep the existing path.
    try:
        _,out,err=client.exec_command("python3 -c "+shlex.quote("import sys,zipfile,hashlib; print('AN_ZIP_OK' if sys.version_info >= (3,8) else 'OLD')"),timeout=15)
        ready=out.read(128).strip()==b'AN_ZIP_OK'
        code=out.channel.recv_exit_status()
        out.close();err.close()
        if not ready or code: return None
    except (AttributeError,OSError,paramiko.SSHException): return None
    progress(0,'公開ファイルをZIPにまとめています')
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as archive:
        for name,content in files.items(): archive.writestr(name,content)
    packed=buffer.getvalue()
    remote=posixpath.join(config['remote_dir'],'.an-bundle-'+uuid.uuid4().hex+'.zip')
    try:
        with sftp.file(remote,'wx') as handle:
            handle.set_pipelined(True)
            for offset in range(0,len(packed),262144):
                handle.write(packed[offset:offset+262144])
                sent=min(offset+262144,len(packed))
                progress(0,f'ZIP送信中 {sent/1048576:.1f} / {len(packed)/1048576:.1f} MB')
        progress(0,'サーバーでZIPを検証・展開・差分反映中')
        worker=Path(__file__).with_name('ssh_zip_worker.py').read_text('utf-8')
        command='python3 -c '+shlex.quote(worker)+' '+shlex.quote(remote)+' '+shlex.quote(config['remote_dir'])+' '+hashlib.sha256(packed).hexdigest()
        _,out,err=client.exec_command(command,timeout=300)
        response=out.read(4096)
        code=out.channel.recv_exit_status()
        out.close();err.close()
        if code: raise PublishError('ZIP展開・反映に失敗しました。途中まで反映されている場合があります。送信先の権限・空き容量を確認して再送してください。')
        result=json.loads(response)
        progress(len(files),'ZIP送信・展開完了')
        return dict(message=f"ZIP送信完了: {result['uploaded']}ファイルを更新、変更のない{result['skipped']}ファイルを省略しました。",**result,archive_bytes=len(packed),method='zip')
    finally:
        try: sftp.remove(remote)
        except OSError: pass


def upload_sftp(config, files, credentials, progress):
    client=paramiko.SSHClient()
    # Check the exact pinned host key before any authentication attempt.
    client.set_missing_host_key_policy(PinnedHostKey(config['fingerprint']))
    count=0
    uploaded=0
    skipped=0
    try:
        client.connect(config['host'],port=config['port'],username=config['username'],
                       key_filename=config['key_file'] or None,
                       password=credentials.get('password') or None,
                       passphrase=credentials.get('passphrase') or None,
                       allow_agent=not bool(credentials.get('password')),look_for_keys=not bool(credentials.get('password')),
                       timeout=20,banner_timeout=20,auth_timeout=20)
        with client.open_sftp() as sftp:
            sftp.get_channel().settimeout(60)
            checked_dirs=set()
            _mkdir_checked(sftp,config['remote_dir'],checked_dirs)
            zipped=_upload_zip(client,sftp,config,files,progress)
            if zipped is not None: return zipped
            # Entry pages and indexes are replaced after their dependent assets.
            order=sorted(files,key=lambda p:(p.endswith(('.html','articles.json')),p))
            for path in order:
                target=posixpath.join(config['remote_dir'],path)
                _mkdir_checked(sftp,posixpath.dirname(target),checked_dirs)
                try:
                    existing=sftp.lstat(target)
                    if not stat.S_ISREG(existing.st_mode):
                        raise PublishError('送信先のファイルが通常ファイルではありません。')
                    exists=True
                except FileNotFoundError:
                    exists=False
                if exists and existing.st_size==len(files[path]):
                    # Compare actual bytes, not timestamps: detect edits by other upload tools too.
                    digest=hashlib.sha256()
                    readable=True
                    try:
                        with sftp.file(target,'rb') as handle:
                            remaining=len(files[path])+1
                            while remaining:
                                chunk=handle.read(min(256*1024,remaining))
                                if not chunk: break
                                remaining-=len(chunk)
                                digest.update(chunk)
                    except OSError:
                        # Write-only destinations retain the original upload behavior.
                        readable=False
                    if readable and digest.digest()==hashlib.sha256(files[path]).digest():
                        skipped+=1
                        count+=1
                        progress(count,path)
                        continue
                temporary=posixpath.join(posixpath.dirname(target),'.an-upload-'+uuid.uuid4().hex)
                try:
                    with sftp.file(temporary,'wx') as handle:
                        handle.write(files[path])
                    if sftp.stat(temporary).st_size!=len(files[path]):
                        raise PublishError('アップロード後のファイルサイズが一致しません。')
                    if exists:
                        try: sftp.posix_rename(temporary,target)
                        except OSError:
                            backup=posixpath.join(posixpath.dirname(target),'.an-backup-'+uuid.uuid4().hex)
                            sftp.rename(target,backup)
                            try:
                                sftp.rename(temporary,target)
                            except OSError as exc:
                                try:
                                    sftp.rename(backup,target)
                                except OSError as restore_exc:
                                    raise PublishError('上書きと復元に失敗しました。元ファイルの退避先: '+backup) from restore_exc
                                raise PublishError('上書きに失敗したため元ファイルを復元しました。') from exc
                            sftp.remove(backup)
                    else:
                        sftp.rename(temporary,target)
                finally:
                    try: sftp.remove(temporary)
                    except OSError: pass
                uploaded+=1
                count+=1
                progress(count,path)
        return dict(message=f'SFTP完了: {uploaded}ファイルを送信、変更のない{skipped}ファイルを省略しました。',uploaded=uploaded,skipped=skipped)
    except PublishError:
        raise
    except paramiko.AuthenticationException as exc:
        raise PublishError('SSH認証に失敗しました。ユーザー名・秘密鍵・パスワードを確認してください。') from exc
    except Exception as exc:
        raise PublishError(f'SFTP送信が中断されました（完了 {count} ファイル）。接続先・権限・鍵ファイルを確認してください。再実行で上書きできます。') from exc
    finally:
        client.close()

def git_blob_sha(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()

def github_path(config, path):
    # Keep private originals outside the normal docs/ GitHub Pages root.
    if path.startswith('source/articles/'):
        return path
    prefix=config['directory'].strip('/')
    return prefix+'/'+path if prefix else path

def upload_github(config, files, credentials, progress):
    token=credentials.get('token','')
    if not token: raise PublishError('GitHubトークンを入力してください。')
    root=f"/repos/{config['owner']}/{config['repo']}"
    branch=quote(config['branch'],safe='')
    with httpx.Client(base_url='https://api.github.com',timeout=60,follow_redirects=False,
                      headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json',
                               'X-GitHub-Api-Version':'2022-11-28'}) as client:
        last_write=None
        def request(method,path,**kwargs):
            nonlocal last_write
            if method not in ('GET','HEAD'):
                if last_write is not None:
                    time.sleep(max(0,1-(time.monotonic()-last_write)))
                last_write=time.monotonic()
            response=client.request(method,root+path,**kwargs)
            if not response.is_success:
                descriptions={401:'トークンが無効です。',403:'権限不足またはAPIの利用制限です。',404:'リポジトリ・ブランチが存在しないか、アクセス権がありません。',409:'README付きリポジトリと既存ブランチを先に作成してください。',422:'ブランチの競合・保護ルール・ファイルサイズ制限を確認してください。'}
                raise PublishError('GitHub: '+descriptions.get(response.status_code,f'APIエラー（HTTP {response.status_code}）。'))
            return response.json()
        repository=request('GET','')
        if repository.get('private') is not True or repository.get('visibility','private')!='private':
            raise PublishError('送信先が非公開リポジトリではありません。記事原本・HTMLはそれぞれ専用の非公開リポジトリを指定してください。')
        head=request('GET','/git/ref/heads/'+branch)['object']['sha']
        commit=request('GET','/git/commits/'+head)
        base_tree=commit['tree']['sha']
        tree=request('GET','/git/trees/'+base_tree,params={'recursive':'1'})
        if tree.get('truncated'):
            raise PublishError('リポジトリが大きすぎて内容を確認できません。専用リポジトリを使用してください。')
        existing={x['path']:x for x in tree['tree']}
        changes=[]
        blobs=set()
        for i,(path,data) in enumerate(sorted(files.items()),1):
            dest=github_path(config,path)
            if len(data)>95*1024*1024: raise PublishError('GitHubのファイル上限を超えています（95MB超）。')
            parts=dest.split('/')
            if any(existing.get('/'.join(parts[:n]),{}).get('type') not in (None,'tree') for n in range(1,len(parts))):
                raise PublishError('送信先の親パスにファイル・リンク・サブモジュールがあります。')
            old=existing.get(dest)
            if old and (old['type']!='blob' or old.get('mode') not in ('100644','100755')):
                raise PublishError('送信先にディレクトリー・リンクがあります。保存先を変更してください。')
            sha=git_blob_sha(data)
            if old and old['sha']==sha:
                progress(i,path);continue
            if sha not in blobs:
                result=request('POST','/git/blobs',json={'content':base64.b64encode(data).decode(),'encoding':'base64'})
                if result['sha']!=sha: raise PublishError('GitHubへ送信した内容のハッシュが一致しません。')
                blobs.add(sha)
            changes.append(dict(path=dest,mode='100644',type='blob',sha=sha))
            progress(i,path)
        if not changes:
            return dict(message='GitHubの内容は同じです。変更はありません。',commit=head,url=f"https://github.com/{config['owner']}/{config['repo']}/commit/{head}")
        new_tree=request('POST','/git/trees',json={'base_tree':base_tree,'tree':changes})['sha']
        new_commit=request('POST','/git/commits',json={'message':'Update ArtifactNoise Journal','tree':new_tree,'parents':[head]})['sha']
        if request('GET','/git/ref/heads/'+branch)['object']['sha']!=head:
            raise PublishError('送信中にGitHub側が更新されました。変更を上書きせず停止しました。対象を再確認して再実行してください。')
        request('PATCH','/git/refs/heads/'+branch,json={'sha':new_commit,'force':False})
        return dict(message=f'GitHubに{len(changes)}ファイルを1コミットで反映しました。',commit=new_commit,url=f"https://github.com/{config['owner']}/{config['repo']}/commit/{new_commit}")
