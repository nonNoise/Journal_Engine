"""GitHub push over existing OpenSSH credentials, without checkout or hooks."""
from contextlib import contextmanager
import os
import logging
import re
import shutil
import shlex
import subprocess
import tempfile
from pathlib import Path
import httpx
from app.services.file_operations import retry_io
from app.services.storage import safe
from app.services.upload_transports import PublishError, github_path


def check_private(config):
    # SSH proves repository access; unauthenticated API visibility distinguishes public repos.
    try:
        response=httpx.get(f"https://api.github.com/repos/{config['owner']}/{config['repo']}",
                           headers={'Accept':'application/vnd.github+json','Cache-Control':'no-cache'},
                           timeout=30,follow_redirects=False)
    except httpx.HTTPError as exc:
        raise PublishError('GitHubの公開範囲を確認できません。ネットワークを確認してください。') from exc
    if response.status_code==200:
        raise PublishError('公開リポジトリには個人データを送信しません。非公開リポジトリを指定してください。')
    if response.status_code!=404:
        raise PublishError('GitHubの公開範囲を確認できません（API制限・リポジトリ名変更など）。時間をおいて再実行してください。')


@contextmanager
def temporary_repository():
    # Git object files should never be synced with the project (e.g. Dropbox).
    directory = tempfile.TemporaryDirectory(prefix='journal-github-ssh-')
    try:
        yield directory.name
    finally:
        try:
            retry_io(directory.cleanup)
        except OSError:
            # Do not discard an already downloaded snapshot or report a successful push as failed.
            logging.getLogger(__name__).warning('Git temporary directory cleanup failed: %s', directory.name, exc_info=True)


@contextmanager
def repository(config):
    git=shutil.which('git')
    if not git or not shutil.which('ssh'):raise PublishError('GitとOpenSSHをインストールし、アプリを再起動してください。')
    for key in ('owner','repo'):
        if not re.fullmatch(r'[A-Za-z0-9_.-]+',config[key]) or config[key] in ('.','..'):
            raise PublishError('GitHubリポジトリ名が不正です。')
    check_private(config)
    with temporary_repository() as temporary:
        work=Path(temporary);hooks=work/'empty-hooks';hooks.mkdir()
        # Keep SSH_AUTH_SOCK and ~/.ssh/config; disallow interactive prompts and unknown hosts.
        env=os.environ.copy()
        for key in list(env):
            if key.startswith('GIT_'):env.pop(key)
        env.update(GIT_TERMINAL_PROMPT='0',GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1',
                   GIT_SSH_COMMAND=shlex.quote(Path(shutil.which('ssh')).as_posix())+' -o BatchMode=yes -o StrictHostKeyChecking=yes',
                   GIT_AUTHOR_NAME='Journal Engine',GIT_AUTHOR_EMAIL='journal-engine@localhost',
                   GIT_COMMITTER_NAME='Journal Engine',GIT_COMMITTER_EMAIL='journal-engine@localhost')
        def run(*args,input=None):
            try:
                result=subprocess.run([git,'-c','core.hooksPath='+str(hooks),'-c','commit.gpgSign=false',
                                       '-c','core.sshCommand='+env['GIT_SSH_COMMAND'],*args],
                                      cwd=work,env=env,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                      timeout=300,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            except (OSError,subprocess.TimeoutExpired) as exc:
                raise PublishError('Git処理が失敗またはタイムアウトしました。SSH Agent・通信状態を確認してください。') from exc
            if result.returncode:
                raise PublishError('Git SSH操作に失敗しました。SSH鍵・Agent・known_hosts・リポジトリの権限とブランチ名を確認してください。')
            return result.stdout
        branch=config['branch']
        run('check-ref-format','refs/heads/'+branch)
        run('init','--bare','--template=',str(work/'repository.git'))
        work=work/'repository.git'
        remote=f"git@github.com:{config['owner']}/{config['repo']}.git"
        run('remote','add','origin',remote)
        yield run, work


def upload(config, files, credentials, progress):
    if not files:raise PublishError('送信対象がありません。')
    branch=config['branch']
    with repository(config) as (run, work):
        refs=run('ls-remote','--symref','origin','HEAD','refs/heads/'+branch).decode('utf-8')
        heads={};default=None
        for line in refs.splitlines():
            left,right=line.split('\t',1)
            if left.startswith('ref: '):default=left[5:]
            else:heads[right]=left
        wanted='refs/heads/'+branch
        parent=None;existing={}
        base=wanted if wanted in heads else default
        if base:
            run('fetch','--no-tags','origin',base)
            parent=run('rev-parse','FETCH_HEAD').decode().strip()
            run('read-tree',parent)
            for entry in run('ls-tree','-rz',parent).split(b'\0'):
                if not entry:continue
                info,name=entry.split(b'\t',1);mode,kind,sha=info.decode().split()
                existing[name.decode('utf-8')]=(mode,kind,sha)
        else:run('read-tree','--empty')
        index=[]
        for i,(name,payload) in enumerate(sorted(files.items()),1):
            dest=github_path(config,name)
            safe(work/'checked-paths',dest)
            if any(p.lower() in ('.git','.github') for p in dest.split('/')):raise PublishError('Git管理用パスには送信できません。')
            if len(payload)>95*1024*1024:raise PublishError('GitHub送信は1ファイル95MBまでです。')
            parts=dest.split('/')
            if any('/'.join(parts[:n]) in existing for n in range(1,len(parts))) or any(p.startswith(dest+'/') for p in existing):
                raise PublishError('送信先のファイルとフォルダーが競合しています。')
            old=existing.get(dest)
            if old and (old[0] not in ('100644','100755') or old[1]!='blob'):
                raise PublishError('送信先にリンクまたはサブモジュールがあります。')
            sha=run('hash-object','-w','--stdin',input=payload).decode().strip()
            index.append(b'100644 '+sha.encode()+b'\t'+dest.encode('utf-8')+b'\0')
            progress(0,'Gitコミットを準備: '+name)
        run('update-index','-z','--index-info',input=b''.join(index))
        tree=run('write-tree').decode().strip()
        if parent and tree==run('rev-parse',parent+'^{tree}').decode().strip():
            commit=parent
        else:
            commit=run('commit-tree',tree,*(['-p',parent] if parent else []),input=b'Update Journal Engine data\n').decode().strip()
        check_private(config)
        # Ordinary push: remote history and unrelated paths are preserved, no force option.
        progress(0,'GitHubへSSHでpushしています…')
        run('push','--porcelain','origin',commit+':'+wanted)
        progress(len(files),'SSH送信完了')
        return dict(message=f'GitHubへSSHで{len(files)}ファイルを反映しました。',commit=commit,
                    url=f"https://github.com/{config['owner']}/{config['repo']}/commit/{commit}")
