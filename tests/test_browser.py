"""Playwright acceptance test against an isolated local workspace.

Run with pytest tests/test_browser.py. No user article is changed.
"""
import base64
import io
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
import httpx
from PIL import Image
from playwright.sync_api import sync_playwright, expect
from app.config import ROOT

def test_browser_create_edit_paste_save_export(tmp_path):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env=os.environ.copy()
    env['AN_JOURNAL_DATA']=str(tmp_path/'workspace')
    env['AN_JOURNAL_EXPORT']=str(tmp_path/'export')
    url=f'http://127.0.0.1:{port}'
    flags=subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0
    templates=tmp_path/'workspace/templates'
    templates.mkdir(parents=True)
    (templates/'起動時.md').write_text('## 初回', encoding='utf-8-sig')
    (templates/'壊れた.md').write_bytes(bytes([255]))
    log=(tmp_path/'server.log').open('w',encoding='utf-8')
    server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log,creationflags=flags)
    try:
        for _ in range(100):
            try:
                if httpx.get(url+'/api/session',timeout=1).status_code==200: break
            except httpx.HTTPError: pass
            if server.poll() is not None: raise AssertionError((tmp_path/'server.log').read_text('utf-8'))
            time.sleep(.1)
        with sync_playwright() as p:
            browser=p.chromium.launch()
            try:
                context=browser.new_context(viewport={'width':1440,'height':1000},permissions=['clipboard-read','clipboard-write'])
                blocked=[]
                def network(route):
                    if route.request.url.startswith('https://www.google.com/maps/embed?pb='):
                        return route.fulfill(content_type='text/html',body='<p>Map loaded</p>')
                    if route.request.url.startswith('https://platform.twitter.com/embed/Tweet.html?id=123456789&'):
                        return route.fulfill(content_type='text/html',body="""
                            <div id="post">Widget 123456789</div><script>
                            parent.postMessage({'twttr.embed':{method:'twttr.private.resize',params:[{height:165}]}},'*');
                            </script>""")
                    if not route.request.url.startswith(url+'/'):
                        blocked.append(route.request.url)
                        route.abort()
                    else: route.continue_()
                context.route('**/*',network)
                page=context.new_page()
                errors=[]
                page.on('pageerror',lambda exc:errors.append(str(exc)))
                assert any(t['label']=='起動時（個人用）' for t in httpx.get(url+'/api/session').json()['templates'])
                page.goto(url)
                # Logo selection copies the original and replaces only the AN badge.
                logo=io.BytesIO()
                Image.new('RGBA',(100,40),(30,130,200,180)).save(logo,format='PNG')
                page.get_by_role('button',name='設定',exact=True).click()
                # Release a delayed logo response after a different dialog replaces settings.
                page.evaluate("""() => {
                    const original = window.fetch;
                    window.fetch = (url, ...args) => {
                        if(url !== '/api/settings/logo') return original(url, ...args);
                        window.fetch = original;
                        return new Promise(resolve => window.finishLogo = () =>
                            resolve(new Response(JSON.stringify({logo:'late.png'}))));
                    };
                }""")
                page.locator('#logo-file').set_input_files({'name':'company-logo.png','mimeType':'image/png','buffer':logo.getvalue()})
                page.wait_for_function('typeof window.finishLogo === "function"')
                page.click('#modal-close')
                page.click('#new-article')
                expect(page.locator('#new-title')).to_be_visible()
                page.evaluate('window.finishLogo()')
                page.evaluate('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve())))')
                assert not errors,errors
                page.click('#modal-close')
                page.click('#settings')
                page.locator('#logo-file').set_input_files({'name':'company-logo.png','mimeType':'image/png','buffer':logo.getvalue()})
                expect(page.locator('#logo-status')).to_contain_text('コピーしました',timeout=10000)
                expect(page.locator('#logo-preview img')).to_be_visible()
                page.locator('#setting-subtitle').fill('技術開発ノート & 実験記録')
                page.get_by_role('button',name='設定を保存',exact=True).click()
                expect(page.locator('.wordmark .custom-logo img')).to_be_visible()
                expect(page.locator('.wordmark')).to_contain_text('ArtifactNoise')
                expect(page.locator('.wordmark small')).to_have_text('技術開発ノート & 実験記録')
                expect(page.locator('#import-manager + #upload-manager')).to_be_visible()
                expect(page.locator('#list-screen button').filter(has_text='プロフィール')).to_have_count(0)
                page.locator('#settings').click()
                page.locator('#profile-settings summary').click()
                page.locator('#profile-name').fill('開発者プロフィール')
                page.locator('#profile-bio').fill('電子回路とソフトウェアの開発。\n実験の記録を公開しています。')
                page.locator('#profile-website').fill('https://example.com')
                page.locator('#profile-file').set_input_files({'name':'avatar.png','mimeType':'image/png','buffer':logo.getvalue()})
                expect(page.locator('#profile-upload-status')).to_contain_text('コピーしました',timeout=10000)
                page.get_by_role('button',name='設定を保存',exact=True).click()
                expect(page.locator('#profile-panel')).to_contain_text('開発者プロフィール')
                expect(page.locator('#profile-panel img')).to_be_visible()
                (templates/'追記.MD').write_text('## 追加した本文',encoding='utf-8-sig')
                page.get_by_role('button',name='＋ 新規記事').click()
                expect(page.locator('#new-template')).to_be_enabled()
                expect(page.locator('#new-template')).to_have_value('journal')
                expect(page.locator('#new-template')).not_to_contain_text('壊れた')
                page.select_option('#new-template',label='追記（個人用）')
                page.locator('#new-title').fill('Playwright 日本語受入試験')
                page.get_by_role('button',name='記事を作成',exact=True).click()
                editor=page.locator('.cm-content')
                expect(editor).to_be_visible()
                expect(editor).to_contain_text('追加した本文')
                post='<blockquote class="twitter-tweet"><p>テスト投稿</p>— Demo <a href="https://x.com/demo/status/123456789">Date</a></blockquote> <script async src="https://platform.twitter.com/widgets.js" charset="utf-8"></script>'
                map_code='<iframe src="https://www.google.com/maps/embed?pb=!2d139.76!3d35.68" width="600" height="380" style="border:0;" allowfullscreen="" loading="lazy"></iframe>'
                editor.fill(map_code+'\n\n'+post+'\n\n## 実験概要\n\n日本語Markdownを保存します。\n\n:::verified\n実測結果のサンプル\n:::\n\n')
                editor.press('Control+End')
                image=Image.new('RGB',(180,60),'#2585dc');stream=io.BytesIO();image.save(stream,format='PNG')
                b64=base64.b64encode(stream.getvalue()).decode()
                page.evaluate('async data => {const bytes=Uint8Array.from(atob(data),c=>c.charCodeAt(0));await navigator.clipboard.write([new ClipboardItem({"image/png":new Blob([bytes],{type:"image/png"})})]);}',b64)
                editor.press('Control+v')
                expect(editor).to_contain_text('![](img/',timeout=10000)
                page.evaluate('async () => navigator.clipboard.writeText("AIの回答サンプルです。")')
                page.get_by_role('button',name='✦ AI回答貼付',exact=True).click()
                expect(editor).to_contain_text(':::ai ChatGPT')
                expect(page.locator('#preview .classification.ai')).to_contain_text('生成AIによる回答',timeout=15000)
                expect(page.locator('#preview img.md-img')).to_have_css('width','225px')
                expect(page.locator('#preview img.md-img')).to_have_css('height','75px')
                expect(page.frame_locator('#preview .journal-map iframe').locator('p')).to_have_text('Map loaded',timeout=15000)
                expect(page.frame_locator('#preview iframe.x-preview').locator('#post')).to_have_text('Widget 123456789',timeout=15000)
                expect(page.locator('#preview iframe.x-preview')).to_have_css('height','165px')
                expect(page.locator('#preview blockquote.twitter-tweet')).to_be_hidden()
                editor.press('Control+s')
                expect(page.locator('#save-state')).to_have_text('保存済み',timeout=10000)
                page.locator('#status').select_option('published')
                page.locator('#seo-settings').click()
                page.locator('#seo-title').fill('SEO 日本語実験ノート')
                page.locator('#seo-canonical').fill('https://example.com/journal/test/')
                page.locator('#seo-description').fill('日本語技術記事の概要と実験結果。')
                page.locator('#seo-english_title').fill('Engineering notebook')
                page.locator('#seo-english_abstract').fill('Experiment results and reproducible methods.')
                page.once('dialog',lambda d:d.accept())
                page.locator('#seo-save').click()
                expect(page.locator('#toast')).to_contain_text('SEO設定を保存しました')
                page.locator('#modal').evaluate('(d)=>d.scrollTop=0')
                page.screenshot(path=str(ROOT/'test-results/seo-settings.png'),full_page=True)
                page.locator('#modal-close').click()
                page.get_by_role('button',name='一括出力',exact=True).click()
                page.get_by_role('button',name='すべて一括出力する',exact=True).click()
                expect(page.locator('#modal-title')).to_have_text('一括出力が完了しました',timeout=60000)
                page.locator('#modal-close').click()
                page.screenshot(path=str(ROOT/'test-results/editor.png'),full_page=True)
                assert not errors,errors
                assert not blocked,blocked
                pdf=list((tmp_path/'export').glob('*/article.pdf'))
                assert len(pdf)==1 and pdf[0].stat().st_size>1000
                html=(pdf[0].parent/'index.html').read_text('utf-8')
                assert html.count('https://platform.twitter.com/widgets.js')==1
                assert 'https://www.google.com/maps/embed?pb=!2d139.76!3d35.68' in html
                exported=context.new_page()
                exported.route('https://example.com/journal/test/',lambda route:route.fulfill(content_type='text/html',body=html))
                exported.route('https://example.com/journal/test/assets/**',lambda route:route.abort())
                exported.route('https://platform.twitter.com/widgets.js',lambda route:route.fulfill(content_type='application/javascript',body="document.body.dataset.widget='ok'"))
                exported.route('https://example.com/journal/test/assets/article.css*',lambda route:route.fulfill(path=str(pdf[0].parent/'assets/article.css')))
                exported.route('https://example.com/journal/test/img/**',lambda route:route.fulfill(content_type='image/png',body=stream.getvalue()))
                exported.goto('https://example.com/journal/test/')
                expect(exported.locator('img.md-img')).to_have_css('width','225px')
                expect(exported.locator('body')).to_have_attribute('data-widget','ok')
                expect(exported.frame_locator('.journal-map iframe').locator('p')).to_have_text('Map loaded')
                exported.close()
                assert 'https://twitter.com/demo/status/123456789' in html and 'テスト投稿' in html
                article=next((tmp_path/'workspace/articles').glob('*/article.md'))
                source=article.read_text('utf-8')
                assert '日本語Markdown' in source and 'img/' in source and ':::ai' in source
                page.get_by_role('button',name='記事一覧',exact=True).click()
                expect(page.locator('#article-list')).to_contain_text('Playwright 日本語受入試験')
                page.get_by_role('button',name='SNS共有',exact=True).click()
                expect(page.locator('#modal-title')).to_have_text('SNS共有')
                expect(page.get_by_role('link',name='Xに投稿',exact=True)).to_have_attribute('href',__import__('re').compile(r'^https://x.com/intent/tweet\?'))
                expect(page.locator('#modal-body img')).to_be_visible()
                page.screenshot(path=str(ROOT/'test-results/social-share.png'),full_page=True)
                page.locator('#modal-close').click()
                page.get_by_role('button',name='一括出力',exact=True).click()
                expect(page.locator('#modal-body')).to_contain_text('公開状態の全1記事')
                assert page.locator('input[name=catalog-article]').count()==0
                page.get_by_role('button',name='すべて一括出力する',exact=True).click()
                expect(page.locator('#modal-title')).to_have_text('一括出力が完了しました',timeout=60000)
                assert (tmp_path/'export/catalog/catalog.pdf').is_file()
                page.locator('#modal-close').click()
                page.locator('#upload-manager').click()
                page.locator('#publish-target').select_option('github')
                page.locator('#publish-github-url').fill('git@github.com:example-owner/example-journal.git')
                page.locator('#publish-mode').select_option('public')
                expect(page.locator('#publish-scope')).to_contain_text('公開状態の全1記事')
                assert page.locator('input[name=publish-article]').count()==0
                page.locator('#publish-prepare').click()
                expect(page.locator('#modal-title')).to_have_text('送信先とファイルを確認')
                expect(page.locator('.export-files')).to_contain_text('docs/catalog/index.html')
                expect(page.locator('.export-files')).not_to_contain_text('source/articles/')
                expect(page.locator('#publish-run')).to_be_disabled()
                page.locator('#publish-ack').check()
                expect(page.locator('#publish-run')).to_be_enabled()
                page.screenshot(path=str(ROOT/'test-results/upload-review.png'),full_page=True)
                # Do not transmit test content to an external account.
                page.locator('#modal-close').click()
                page.get_by_role('button',name='編集',exact=True).click()
                expect(page.locator('.cm-content')).to_contain_text(':::ai ChatGPT')
                # Verify standalone HTML can be viewed without either application server.
                exported=tmp_path/'export'/article.parent.name/'index.html'
                saved_settings=httpx.get(url+'/api/settings').json()
                assert (exported.parent/'assets'/saved_settings['logo']).read_bytes()==logo.getvalue()
                static_context=browser.new_context()
                static=static_context.new_page()
                static.goto(exported.as_uri())
                expect(static).to_have_title('SEO 日本語実験ノート | ArtifactNoise')
                expect(static.locator('section[lang=en]')).to_contain_text('Engineering notebook')
                assert len(static.locator('script[type="application/ld+json"]').all()) == 1
                expect(static.locator('.brand span')).to_have_text('技術開発ノート & 実験記録')
                expect(static.locator('.classification.ai')).to_contain_text('生成AIによる回答')
                assert static.locator('img').evaluate_all('(images)=>images.every(i=>i.complete && i.naturalWidth>0)')
                static.goto((tmp_path/'export/catalog/index.html').as_uri())
                expect(static.locator('.cards')).to_contain_text('Playwright 日本語受入試験')
                expect(static.locator('.profile-panel')).to_contain_text('開発者プロフィール')
                expect(static.locator('.profile-avatar img')).to_be_visible()
                static.screenshot(path=str(ROOT/'test-results/catalog.png'),full_page=True)
                import shutil
                shutil.copy2(tmp_path/'export/catalog/catalog.pdf',ROOT/'test-results/catalog.pdf')
            finally: browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
        log.close()


def test_image_fit_in_narrow_columns_and_print(tmp_path,monkeypatch):
    from app.services import media,storage
    monkeypatch.setattr(storage,'DATA',tmp_path)
    folder=tmp_path/'articles/demo/img'
    folder.mkdir(parents=True)
    for name,size in [('wide',(1800,900)),('portrait',(400,1600)),('icon',(48,48))]:
        Image.new('RGB',size).save(folder/(name+'.png'))
    markup=''.join(f'<img class="md-img" src="img/{name}.png">' for name in ['wide','portrait','icon'])
    markup+='<img class="md-img" src="img/wide.png" width="160">'
    html=media.size_preview_images('demo',markup)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(viewport={'width':900,'height':800})
        fixture=folder.parent/'test.html'
        fixture.write_text(f'<article class="znc" style="width:500px">{html}</article>',encoding='utf8')
        page.goto(fixture.as_uri())
        assert page.locator('img').evaluate_all('(imgs)=>imgs.every(i=>i.naturalWidth>0)')
        page.add_style_tag(path=str(ROOT/'app/static/css/article.css'))
        images=page.locator('img')
        expect(images.nth(0)).to_have_css('width','500px')
        expect(images.nth(0)).to_have_css('height','250px')
        expect(images.nth(1)).to_have_css('width','160px')
        expect(images.nth(1)).to_have_css('height','640px')
        expect(images.nth(2)).to_have_css('width','48px')
        expect(images.nth(3)).to_have_css('width','160px')
        page.emulate_media(media='print')
        assert abs(images.nth(1).bounding_box()['height']-210*96/25.4)<1
        browser.close()
