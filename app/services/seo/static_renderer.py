"""Resolve mathematical expressions and diagrams locally before publication."""
import mimetypes
from urllib.parse import urlparse,unquote
from playwright.sync_api import sync_playwright
from app.services.storage import safe

def render(body,stage):
    if '<embed-katex' not in body and 'class="mermaid"' not in body: return body
    document='<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="assets/vendor/font.css"><link rel="stylesheet" href="assets/vendor/katex.css"><article>'+body+'</article><script src="assets/vendor/article.js"></script>'
    with sync_playwright() as p:
        browser=p.chromium.launch()
        try:
            page=browser.new_page()
            def route(request):
                parsed=urlparse(request.request.url)
                if parsed.netloc!='journal.local': return request.abort()
                if parsed.path=='/render.html': return request.fulfill(body=document,content_type='text/html')
                path=safe(stage,unquote(parsed.path.lstrip('/')))
                if not path.is_file(): return request.fulfill(status=404,body='Missing')
                request.fulfill(path=str(path),content_type=mimetypes.guess_type(path.name)[0] or 'application/octet-stream')
            page.route('**/*',route)
            page.goto('http://journal.local/render.html')
            page.evaluate('async()=>{await window.articleReady;await document.fonts.ready}')
            return page.locator('article').inner_html()
        finally: browser.close()
