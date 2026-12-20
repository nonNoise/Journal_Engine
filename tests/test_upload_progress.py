import json
from playwright.sync_api import sync_playwright,expect
from app.config import ROOT
from app.services.publisher import DEFAULTS


def test_zip_progress_uses_bytes_and_waits_for_extraction():
    script=(ROOT/'frontend/publisher.js').read_text('utf-8').replace('export function initPublisher','function initPublisher',1)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page()
        page.route('**/*',lambda r:r.fulfill(content_type='text/html',body='<button id="upload-manager">Upload</button><button id="upload-editor">Upload</button><dialog id="modal"><div id="modal-body"></div></dialog>'))
        page.goto('http://journal.test/')
        page.evaluate('(cfg)=>{window.cfg=cfg;window.job={id:"test",target:"ssh",destination:"test",manifest:[{}],done:0,state:"running",current:"",transfer:{phase:"uploading",sent_bytes:524288,total_bytes:1048576}};sessionStorage.setItem("journal-upload-id","test")}',DEFAULTS)
        page.add_script_tag(content=script+"""
initPublisher({api:async path=>path==='/publisher/config'?window.cfg:path==='/articles'?[]:structuredClone(window.job),esc:x=>String(x??''),dialog:(title,body)=>{document.querySelector('#modal-body').innerHTML=body;const d=document.querySelector('#modal');if(!d.open)d.showModal();},toast:()=>{},getCurrentId:()=>null,saveCurrent:async()=>{}});
""")
        page.click('#upload-manager');page.click('#publish-last')
        expect(page.locator('#publish-state')).to_contain_text('50%')
        assert page.locator('#publish-progress').evaluate('e=>e.value/e.max')==0.5
        page.evaluate("window.job.transfer={phase:'extracting',sent_bytes:1048576,total_bytes:1048576}")
        expect(page.locator('#publish-state')).to_contain_text('展開・上書き中',timeout=5000)
        assert page.locator('#publish-progress').evaluate('e=>e.value/e.max')==1
        page.evaluate("window.job.state='complete';window.job.transfer.phase='complete'")
        expect(page.locator('#publish-state')).to_contain_text('展開・上書き完了',timeout=5000)
        browser.close()

def test_destination_forms_and_backup_selection():
    script=(ROOT/'frontend/publisher.js').read_text('utf-8').replace('export function initPublisher','function initPublisher',1)
    with sync_playwright() as p:
        browser=p.chromium.launch();page=browser.new_page()
        page.route('**/*',lambda r:r.fulfill(content_type='text/html',body='<button id="upload-manager">Upload</button><button id="upload-editor">Upload</button><dialog id="modal"><div id="modal-body"></div></dialog>'))
        page.goto('http://journal.test/')
        page.evaluate('(cfg)=>{window.cfg=cfg;window.calls=[];}',DEFAULTS)
        page.add_script_tag(content=script+"""
initPublisher({api:async (path,options)=>{window.calls.push({path,options});if(path==='/publisher/config')return window.cfg;if(path==='/articles')return [{id:'a',title:'Article',status:'draft',html_exists:false}];return {id:'plan',target:options.body.target,mode:options.body.mode,github_auth:options.body.config.github_source.transport,destination:'private destination',total:1,manifest:[{remote_path:'journal-backup/snapshot.zip',size:1}]};},esc:x=>String(x??''),dialog:(title,body)=>{document.querySelector('#modal-body').innerHTML=body;const d=document.querySelector('#modal');if(!d.open)d.showModal();},toast:()=>{},getCurrentId:()=>null,saveCurrent:async()=>{}});
""")
        page.click('#upload-manager')
        expect(page.locator('#publish-ssh')).to_be_visible()
        expect(page.locator('#publish-ssh_source')).to_be_hidden()
        page.select_option('#publish-mode','source')
        expect(page.locator('#publish-ssh_source')).to_be_visible()
        expect(page.locator('#publish-ssh')).to_be_hidden()
        page.fill('#publish-ssh_source-host','private.example')
        page.click('#publish-save-config')
        saved=page.evaluate("window.calls.find(x=>x.options?.method==='PUT').options.body")
        assert saved['ssh_source']['host']=='private.example' and saved['ssh']['host']==''
        page.select_option('#publish-mode','backup')
        assert page.locator('input[name=publish-article]').count()==0
        expect(page.locator('#publish-scope')).to_contain_text('全1記事')
        page.select_option('#publish-target','github')
        expect(page.locator('#publish-github-source')).to_be_visible()
        expect(page.locator('#publish-github')).to_be_hidden()
        page.fill('#publish-github_source-url','git@github.com:example-user/example-journal.git')
        expect(page.locator('#publish-github_source-transport')).to_have_value('ssh')
        page.click('#publish-prepare')
        expect(page.locator('#publish-ack')).to_be_visible()
        payload=page.evaluate("window.calls.find(x=>x.path==='/publisher/plan-all').options.body")
        assert payload['mode']=='backup' and payload['target']=='github' and 'ids' not in payload and 'include_catalog' not in payload
        expect(page.locator('#modal-body')).to_contain_text('復元用バックアップ')
        expect(page.locator('#modal-body')).to_contain_text('既存のSSH鍵')
        assert page.locator('#publish-token').count()==0
        assert payload['config']['github_source']['transport']=='ssh'
        assert payload['config']['github_source']['url']=='git@github.com:example-user/example-journal.git'
        browser.close()
