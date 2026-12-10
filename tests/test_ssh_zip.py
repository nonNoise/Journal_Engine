import hashlib
import io
import json
import shlex
import subprocess
import sys
import zipfile
from types import SimpleNamespace
import pytest
from app.services.ssh_zip_worker import deploy
from app.services.upload_transports import _upload_zip


def archive(tmp_path,files):
    path=tmp_path/'bundle.zip'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name,content in files.items():
            entry=zipfile.ZipInfo('placeholder');entry.filename=name
            z.writestr(entry,content)
    return path,hashlib.sha256(path.read_bytes()).hexdigest()


def test_deploy_preserves_other_articles_and_overwrites_unchanged(tmp_path,monkeypatch):
    import app.services.ssh_zip_worker as worker
    root=tmp_path/'public';root.mkdir()
    (root/'older.html').write_bytes(b'keep')
    files={'index.html':b'TOP','article/index.html':b'article','assets/font.woff2':b'font'}
    path,sha=archive(tmp_path,files)
    replaced=[];original=worker.os.replace
    def replace(src,dst):
        replaced.append(dst.relative_to(root).as_posix());original(src,dst)
    monkeypatch.setattr(worker.os,'replace',replace)
    assert deploy(path,root,sha)=={'uploaded':3,'skipped':0}
    assert replaced[-1]=='index.html'
    assert (root/'older.html').read_bytes()==b'keep'
    assert deploy(path,root,sha)=={'uploaded':3,'skipped':0}
    (root/'index.html').write_bytes(b'BAD')
    assert deploy(path,root,sha)=={'uploaded':3,'skipped':0}
    assert not list(root.glob('.an-stage-*'))


@pytest.mark.parametrize('name',['../escape','/absolute','a/../../escape','a\\b','a/./b'])
def test_invalid_zip_does_not_change_top(tmp_path,name):
    if sys.platform=='win32' and '\\' in name:
        pytest.skip('Windows zipfile normalizes backslashes while reading ZIP entries')
    root=tmp_path/'public';root.mkdir();(root/'index.html').write_bytes(b'old')
    path,sha=archive(tmp_path,{'index.html':b'new',name:b'bad'})
    with pytest.raises(ValueError): deploy(path,root,sha)
    assert (root/'index.html').read_bytes()==b'old'
    assert not list(root.glob('.an-stage-*'))


def test_checksum_mismatch(tmp_path):
    root=tmp_path/'public';root.mkdir()
    path,sha=archive(tmp_path,{'index.html':b'top'})
    with pytest.raises(ValueError,match='checksum'): deploy(path,root,'0'*64)
    assert not (root/'index.html').exists()


def test_zip_transport_executes_worker_and_cleans_archive(tmp_path):
    root=tmp_path/'public';root.mkdir()
    class Output(io.BytesIO):
        def __init__(self,data,code):
            super().__init__(data);self.channel=SimpleNamespace(recv_exit_status=lambda:code)
    class Client:
        def exec_command(self,command,timeout):
            args=shlex.split(command);args[0]=sys.executable
            result=subprocess.run(args,capture_output=True,timeout=timeout)
            return None,Output(result.stdout,result.returncode),io.BytesIO(result.stderr)
    class SFTP:
        def file(self,path,mode):
            handle=open(path,'xb');handle.set_pipelined=lambda enabled:None
            return handle
        def remove(self,path):
            from pathlib import Path
            Path(path).unlink()
    files={f'assets/{i}.txt':b'repeated content'*100 for i in range(928)}
    files['index.html']=b'TOP'
    progress=[]
    first=_upload_zip(Client(),SFTP(),{'remote_dir':str(root)},files,lambda n,p,t:progress.append((n,p,t)))
    assert first['uploaded']==929 and first['method']=='zip'
    assert progress[-1][0]==929
    transfer=[t for _,_,t in progress]
    assert transfer[0]['phase']=='packing'
    assert transfer[-2]['phase']=='extracting' and transfer[-1]['phase']=='complete'
    upload=[t for t in transfer if t['phase']=='uploading']
    assert upload[0]['sent_bytes']==0
    assert upload[-1]['sent_bytes']==first['archive_bytes']
    assert all(t['total_bytes']==first['archive_bytes'] for t in upload)
    assert [t['sent_bytes'] for t in upload]==sorted(t['sent_bytes'] for t in upload)
    assert not list(root.glob('.an-*'))
    again=_upload_zip(Client(),SFTP(),{'remote_dir':str(root)},files,lambda *args:None)
    assert again['uploaded']==929 and again['skipped']==0
