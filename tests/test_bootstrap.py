import hashlib
from pathlib import Path
import zipfile
import pytest
from scripts import bootstrap


@pytest.mark.parametrize('system,machine,expected',[
    ('Windows','AMD64',('win','x64')),
    ('Darwin','arm64',('darwin','arm64')),
    ('Darwin','x86_64',('darwin','x64')),
    ('Linux','aarch64',('linux','arm64')),
    ('Linux','x86_64',('linux','x64')),
])
def test_platform_selection(system,machine,expected):
    assert bootstrap.target(system,machine)==expected


def test_unsupported_platform():
    with pytest.raises(RuntimeError,match='Unsupported'):
        bootstrap.target('iOS','arm64')


def test_archive_cannot_escape(tmp_path):
    archive=tmp_path/'test.zip'
    with zipfile.ZipFile(archive,'w') as bundle:
        bundle.writestr('../escaped','bad')
    with pytest.raises(RuntimeError,match='Unsafe'):
        bootstrap.unpack(archive,tmp_path/'extract')
    assert not (tmp_path/'escaped').exists()


def test_download_verified_and_install_is_atomic(tmp_path,monkeypatch):
    monkeypatch.setattr(bootstrap,'target',lambda:('win','x64'))
    name='node-v22.99.0-win-x64'
    archive=tmp_path/'fixture.zip'
    with zipfile.ZipFile(archive,'w') as bundle:
        bundle.writestr(name+'/node.exe','node')
        bundle.writestr(name+'/node_modules/npm/bin/npm-cli.js','npm')
    content=archive.read_bytes()
    digest=hashlib.sha256(content).hexdigest()
    calls=[]
    def download(url,destination):
        calls.append(url)
        destination.write_bytes((digest+'  '+name+'.zip\n').encode() if url.endswith('.txt') else content)
    monkeypatch.setattr(bootstrap,'download',download)
    monkeypatch.setattr(bootstrap,'activate',lambda root:None)
    bootstrap.install(tmp_path)
    assert (tmp_path/'.runtime/node/node.exe').read_text()=='node'
    assert calls[1]=='https://nodejs.org/dist/v22.99.0/'+name+'.zip'
    assert not list((tmp_path/'.runtime').glob('node-setup-*'))


def test_bad_checksum_never_installs(tmp_path,monkeypatch):
    monkeypatch.setattr(bootstrap,'target',lambda:('win','x64'))
    def download(url,destination):
        destination.write_bytes(('0'*64+'  node-v22.99.0-win-x64.zip\n').encode() if url.endswith('.txt') else b'bad')
    monkeypatch.setattr(bootstrap,'download',download)
    with pytest.raises(RuntimeError,match='checksum'):
        bootstrap.install(tmp_path)
    assert not (tmp_path/'.runtime/node').exists()

def test_local_node_path_is_inherited(tmp_path,monkeypatch):
    import os
    binary=tmp_path/'.runtime/node'/('node.exe' if os.name=='nt' else 'bin/node')
    binary.parent.mkdir(parents=True);binary.touch()
    monkeypatch.setenv('PATH','original-path')
    assert bootstrap.activate(tmp_path)==binary
    assert os.environ['PATH'].split(os.pathsep)[0]==str(binary.parent)


def test_tar_link_cannot_escape(tmp_path):
    import tarfile
    archive=tmp_path/'test.tar.gz'
    with tarfile.open(archive,'w:gz') as bundle:
        item=tarfile.TarInfo('escape');item.type=tarfile.SYMTYPE;item.linkname='../../outside'
        bundle.addfile(item)
    with pytest.raises(tarfile.FilterError):
        bootstrap.unpack(archive,tmp_path/'extract')
