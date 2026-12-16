import subprocess
from pathlib import Path
import httpx
import pytest
from app.services import github_ssh as ssh
from app.services.upload_transports import PublishError


def test_real_git_initial_update_and_new_branch(tmp_path,monkeypatch):
    remote=tmp_path/'remote.git'
    real_run=subprocess.run
    real_run(['git','init','--bare',str(remote)],check=True,capture_output=True)
    monkeypatch.setattr(ssh,'check_private',lambda config:None)
    calls=[]
    def run(args,**kwargs):
        calls.append(list(args))
        assert '--force' not in args
        assert kwargs.get('env',{}).get('GIT_TERMINAL_PROMPT')=='0'
        assert 'BatchMode=yes' in kwargs['env']['GIT_SSH_COMMAND']
        if 'remote' in args and 'add' in args:
            args=list(args);args[-1]=str(remote)
        return real_run(args,**kwargs)
    monkeypatch.setattr(ssh.subprocess,'run',run)
    cfg={'owner':'owner','repo':'private','branch':'main','directory':''}
    ssh.upload(cfg,{'keep.txt':b'keep','article.md':b'first'},{},lambda *args:None)
    ssh.upload(cfg,{'article.md':b'second','img/test.bin':b'\x00\xff'},{},lambda *args:None)
    def show(ref):return real_run(['git','--git-dir',str(remote),'show',ref],check=True,capture_output=True).stdout
    assert show('main:keep.txt')==b'keep'
    assert show('main:article.md')==b'second'
    assert show('main:img/test.bin')==b'\x00\xff'
    # Set the bare remote's default branch, as GitHub does after its first push.
    real_run(['git','--git-dir',str(remote),'symbolic-ref','HEAD','refs/heads/main'],check=True)
    ssh.upload(cfg|{'branch':'backup'}, {'backup.txt':b'new branch'},{},lambda *args:None)
    assert show('backup:keep.txt')==b'keep'
    assert show('backup:backup.txt')==b'new branch'
    assert not (tmp_path/'.runtime').exists()
    assert all('checkout' not in args for args in calls)


@pytest.mark.parametrize('status,allowed',[(404,True),(200,False),(403,False),(301,False),(500,False)])
def test_visibility_check_fails_closed(monkeypatch,status,allowed):
    monkeypatch.setattr(ssh.httpx,'get',lambda *a,**kw:httpx.Response(status))
    config={'owner':'owner','repo':'private'}
    if allowed:ssh.check_private(config)
    else:
        with pytest.raises(PublishError):ssh.check_private(config)


def test_public_repository_stops_before_git(tmp_path,monkeypatch):
    monkeypatch.setattr(ssh.httpx,'get',lambda *a,**kw:httpx.Response(200))
    monkeypatch.setattr(ssh.subprocess,'run',lambda *a,**kw:pytest.fail('Must not send to public repo'))
    with pytest.raises(PublishError,match='公開リポジトリ'):
        ssh.upload({'owner':'o','repo':'r','branch':'main','directory':''},{'private.txt':b'secret'},{},lambda *a:None)


@pytest.mark.parametrize('failures',[1,7])
def test_git_cleanup_lock_keeps_result(monkeypatch, failures, caplog):
    from app.services import file_operations
    monkeypatch.setattr(file_operations.time,'sleep',lambda _:None)
    attempts=[]
    class LockedDirectory:
        name='test-directory'
        def cleanup(self):
            attempts.append(1)
            if len(attempts)<=failures:
                exc=PermissionError('file in use')
                exc.winerror=32
                raise exc
    monkeypatch.setattr(ssh.tempfile,'TemporaryDirectory',lambda **kw:LockedDirectory())
    def fetch():
        with ssh.temporary_repository():
            return b'valid snapshot'
    assert fetch()==b'valid snapshot'
    assert len(attempts)==min(failures+1,7)
    assert ('cleanup failed' in caplog.text)==(failures==7)
