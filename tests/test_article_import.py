import subprocess
import pytest
from fastapi import HTTPException
from app.services import article_import as imp, storage, github_ssh as ssh, personal_backup as backup


@pytest.mark.parametrize('kind',['source','backup','site','migration'])
def test_import_git(tmp_path,monkeypatch,kind):
    remote=tmp_path/'remote.git'
    real=subprocess.run
    real(['git','init','--bare',str(remote)],check=True,capture_output=True)
    monkeypatch.setattr(ssh,'check_private',lambda config:None)
    def local(args,**kwargs):
        if 'remote' in args and 'add' in args:
            args=[*args[:-1],str(remote)]
        return real(args,**kwargs)
    monkeypatch.setattr(ssh.subprocess,'run',local)
    monkeypatch.setattr(storage,'DATA',tmp_path/'original')
    aid=storage.create('From Git')['metadata']['id']
    base=storage.folder(aid)
    (base/'attachments/test.txt').write_bytes(b'attachment')
    if kind=='source':
        files={'source/articles/'+aid+'/'+p.relative_to(base).as_posix():p.read_bytes() for p in base.rglob('*') if p.is_file()}
    else:
        from PIL import Image
        branding=tmp_path/'app/static/branding'
        branding.mkdir(parents=True)
        values=dict(profile_name='Engineer',profile_bio='Bio',footer_banner_url='https://example.org',
                    port=9999,base_url='https://other.example',google_analytics_id='G-AAAAA')
        for i,key in enumerate(('logo','profile_avatar','footer_banner')):
            values[key]=key+'.png'
            Image.new('RGB',(4,4),(i,10,10)).save(branding/values[key])
        files={backup.REMOTE_PATH:backup.make_snapshot(tmp_path,storage.DATA,values, {})[0]}
    ssh.upload(dict(owner='owner',repo='private',directory='',branch='main'),files,{},lambda *args:None)
    monkeypatch.setattr(storage,'DATA',tmp_path/'destination')
    from app import config
    monkeypatch.setattr(storage,'ROOT',tmp_path/'new')
    monkeypatch.setattr(config,'DATA',storage.DATA)
    monkeypatch.setattr(config,'ROOT',storage.ROOT)
    request=dict(url='git@github.com:owner/private.git',branch='main',kind=kind)
    plan=imp.preview(request)
    if kind in ('site','migration'):
        assert plan['site']['images']==3
        assert not (storage.DATA/'settings.json').exists()
        with pytest.raises(HTTPException,match='サイト設定'):
            imp.apply(dict(id=plan['id'],confirmed=True))
        plan=imp.preview(request)
        storage.dump(storage.DATA/'settings.json',dict(port=8800,base_url='https://local.example'))
        with pytest.raises(HTTPException,match='サイト設定'):
            imp.apply(dict(id=plan['id'],confirmed=True,confirm_site=True))
        plan=imp.preview(request)
        result=imp.apply(dict(id=plan['id'],confirmed=True,confirm_site=True))
        assert result['count']==int(kind=='migration')
        assert (storage.DATA/'articles'/aid).exists()==(kind=='migration')
        restored=config.settings()
        assert restored['profile_name']=='Engineer' and restored['profile_bio']=='Bio'
        assert restored['footer_banner_url']==values['footer_banner_url']
        assert restored['port']==8800 and restored['base_url']=='https://local.example'
        assert not restored['google_analytics_id'] and not (storage.DATA/'publisher.json').exists()
        for key in ('logo','profile_avatar','footer_banner'):
            assert (storage.ROOT/'app/static/branding'/restored[key]).read_bytes()==(branding/values[key]).read_bytes()
        return
    assert plan['rows'][0]['state']=='new'
    assert not (storage.DATA/'articles'/aid).exists()
    assert imp.apply(dict(id=plan['id'],confirmed=True))['count']==1
    assert (storage.folder(aid)/'attachments/test.txt').read_bytes()==b'attachment'
    assert (storage.folder(aid)/'img').is_dir()
    assert not (storage.DATA/'settings.json').exists()
    assert imp.preview(request)['rows'][0]['state']=='same'
    md=storage.folder(aid)/'article.md'
    md.write_bytes(b'local')
    plan=imp.preview(request)
    assert plan['rows'][0]['state']=='update'
    md.write_bytes(b'changed')
    with pytest.raises(HTTPException,match='確認後'):
        imp.apply(dict(id=plan['id'],confirmed=True,overwrite=True))
    assert md.read_bytes()==b'changed'
    plan=imp.preview(request)
    imp.apply(dict(id=plan['id'],confirmed=True,overwrite=True))
    assert md.read_bytes()==(base/'article.md').read_bytes()
    assert next((storage.DATA/'backups'/aid).glob('*/article.md')).read_bytes()==b'changed'


def test_import_browser():
    from playwright.sync_api import sync_playwright,expect
    from app.config import ROOT
    script=(ROOT/'frontend/editor.js').read_text('utf-8').split("action('import-manager',",1)[1]
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page()
        page.set_content('<button id="import-manager">Import</button><dialog id="modal"></dialog>')
        page.add_script_tag(content="""
        const $=id=>document.getElementById(id),action=(id,fn)=>$(id).onclick=fn,esc=String;
        const dialog=(title,html)=>{$('modal').innerHTML=html;$('modal').showModal()};
        const api=async path=>path==='/publisher/config'?{github_source:{owner:'org',repo:'articles',branch:'main'}}:window.demoSite?{rows:[],site:{company:'Demo',profile:'Name',changes:3},commit:'abcdef',id:'2'}:{rows:[{title:'Original',state:'update'}],commit:'abcdef',id:'1'};
        action('import-manager',"""+script)
        page.click('#import-manager')
        expect(page.locator('#import-url')).to_have_value('git@github.com:org/articles.git')
        page.click('#import-preview')
        expect(page.locator('#import-apply')).to_be_disabled()
        page.check('#import-overwrite')
        expect(page.locator('#import-apply')).to_be_enabled()
        page.evaluate("document.getElementById('modal').close()")
        page.click('#import-manager')
        page.select_option('#import-kind','site')
        page.evaluate("window.demoSite=true")
        page.click('#import-preview')
        expect(page.locator('#import-apply')).to_be_disabled()
        page.check('#import-site')
        expect(page.locator('#import-apply')).to_be_enabled()
        browser.close()
