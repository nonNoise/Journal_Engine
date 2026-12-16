import importlib.util
from pathlib import Path
from types import SimpleNamespace
import subprocess
import pytest

spec=importlib.util.spec_from_file_location('journal_cli',Path(__file__).resolve().parents[1]/'journal.py')
cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)

def test_start_uses_managed_python_without_shell(tmp_path,monkeypatch):
    python=tmp_path/'venv with spaces/python.exe';python.parent.mkdir();python.touch()
    (tmp_path/'app/static/vendor').mkdir(parents=True);(tmp_path/'app/static/vendor/editor.js').touch()
    monkeypatch.setattr(cli,'ROOT',tmp_path);monkeypatch.setattr(cli,'PYTHON',python)
    monkeypatch.setattr(cli,'node_tools',lambda **kw:('node',None))
    calls=[]
    monkeypatch.setattr(cli.subprocess,'run',lambda args,**kw:calls.append((args,kw)))
    assert cli.main(['start','--no-browser'])==0
    assert calls[0][0]==['node',str(tmp_path/'scripts/build.mjs'),'--if-needed']
    args,kw=calls[1]
    assert args==[str(python),str(tmp_path/'scripts/launcher.py'),'--no-browser']
    assert kw['cwd']==tmp_path and kw['check'] and not kw.get('shell')

def test_setup_stops_after_install_failure(tmp_path,monkeypatch):
    python=tmp_path/'python';python.touch()
    monkeypatch.setattr(cli,'ROOT',tmp_path);monkeypatch.setattr(cli,'PYTHON',python)
    monkeypatch.setattr(cli,'node_tools',lambda **kw:('node','npm-cli.js'))
    calls=[]
    def failed(args,**kw):
        calls.append(args);raise subprocess.CalledProcessError(1,args)
    monkeypatch.setattr(cli,'run',failed)
    assert cli.main(['setup'])==1
    assert len(calls)==1 and calls[0][1:4]==['-m','pip','install']

def test_npm_is_invoked_as_javascript_not_batch(tmp_path,monkeypatch):
    node=tmp_path/'node.exe';node.touch()
    npm=tmp_path/'node_modules/npm/bin/npm-cli.js';npm.parent.mkdir(parents=True);npm.touch()
    monkeypatch.setattr(cli.shutil,'which',lambda name:str(node) if name=='node' else str(tmp_path/'npm.cmd'))
    monkeypatch.setattr(cli,'run',lambda *a,**kw:SimpleNamespace(stdout='[24,15,0]'))
    assert cli.node_tools(True)==(node,npm)
    monkeypatch.setattr(cli,'run',lambda *a,**kw:SimpleNamespace(stdout='[22,11,0]'))
    with pytest.raises(RuntimeError,match='22.12'):cli.node_tools(True)

def test_missing_environment_fails_without_starting(tmp_path,monkeypatch):
    monkeypatch.setattr(cli,'PYTHON',tmp_path/'missing-python')
    monkeypatch.setattr(cli,'run',lambda *args,**kw:pytest.fail('Should not start a process'))
    assert cli.main(['start'])==1

def test_backup_command_uses_managed_python_and_passes_repository(tmp_path,monkeypatch):
    python=tmp_path/'python';python.touch()
    monkeypatch.setattr(cli,'ROOT',tmp_path);monkeypatch.setattr(cli,'PYTHON',python)
    calls=[]
    monkeypatch.setattr(cli,'run',lambda args,**kw:calls.append(args))
    assert cli.main(['backup','--repo','owner/private','--branch','backup'])==0
    assert calls==[[python,tmp_path/'scripts/personal_backup.py','backup','--repo','owner/private','--branch','backup']]

def test_other_checkout_uses_free_port(tmp_path, monkeypatch):
    import json
    from scripts import launcher
    state=tmp_path/'.runtime/server.json'
    (tmp_path/'package.json').write_text('{"version":"test"}')
    monkeypatch.setattr(launcher,'ROOT',tmp_path)
    monkeypatch.setattr(launcher,'STATE',state)
    monkeypatch.setattr(launcher,'settings',lambda:dict(port=8765))
    monkeypatch.setattr(launcher.sys,'argv',['launcher.py','--no-browser'])
    monkeypatch.setattr(launcher.time,'sleep',lambda _:None)
    monkeypatch.setattr(launcher.secrets,'token_hex',lambda _: 'new')
    def session(url):
        if ':8765/' in url:
            return dict(instance='old',app_info=dict(root=str(tmp_path/'other')))
        return dict(instance='new')
    monkeypatch.setattr(launcher,'get',session)
    def start(args,**kwargs):
        assert int(args[-1])>8765
        return SimpleNamespace(pid=1,poll=lambda:None)
    monkeypatch.setattr(launcher.subprocess,'Popen',start)
    launcher.main()
    current=json.loads(state.read_text())
    assert current['version']=='test' and current['url']!='http://127.0.0.1:8765'
