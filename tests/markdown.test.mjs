import test from 'node:test';
import assert from 'node:assert/strict';
import {render} from '../scripts/custom-markdown.mjs';
test('AI classification retains provenance and filters private attributes',async()=>{
 const source=':::ai ChatGPT {"status":"検証済み","prompt":"PRIVATE_PROMPT","verification":"measured"}\n**回答**\n:::';
 const result=await render(source,{publish:true});
 assert.match(result.html,/生成AIによる回答/);assert.match(result.html,/検証済み/);assert.match(result.html,/measured/);assert.doesNotMatch(result.html,/PRIVATE_PROMPT/);
 assert.match((await render(source,{publish:false})).html,/PRIVATE_PROMPT/);
});
test('nested containers, fenced literals, AI code, and unique heading ids',async()=>{
 const source='::::ai ChatGPT\n## heading\n:::verified\nconfirmed\n:::\n::::\n\n```text\n:::failure\nliteral\n:::\n```\n\n```python:ai\nprint(1)\n```\n## heading';
 const result=await render(source);
 assert.match(result.html,/classification verified/);assert.doesNotMatch(result.html,/classification failure/);assert.match(result.html,/生成AIによる回答/);assert.equal(new Set(result.toc.map(t=>t.id)).size,2);
});
test('XSS and external resources are inert, Mermaid and KaTeX remain local',async()=>{
 const result=await render('<script>alert(1)</script>\n![x](https://attacker.test/a.png)\n[x](javascript:alert(1))\n\n```mermaid\ngraph LR; A-->B\n```\n\n$$\nx^2\n$$');
 assert.doesNotMatch(result.html,/<script|src="https:|href="javascript:/);assert.match(result.html,/class="mermaid"/);assert.match(result.html,/embed-katex/);
});
test('Zenn messages, disclosure, footnotes and filename code',async()=>{
 const result=await render(':::message alert\n注意\n:::\n\n:::details 詳細\n中身\n:::\n\n```python:test.py\nprint(1)\n```\n\n本文[^1]\n\n[^1]: 脚注');
 assert.match(result.html,/details/);assert.match(result.html,/test.py/);assert.match(result.html,/脚注/);
});

test('official X embeds retain only safe text and validated permalinks',async()=>{
 const post='<blockquote class="twitter-tweet" onclick="bad()"><p>実測<br>結果 &amp; 考察</p>— Test <a href="https://x.com/Test/status/1234567890123456789?ref_src=twsrc">日付</a></blockquote>';
 for(const publish of [true,false]){
  const result=await render(post+'\n<script async src="https://example.org/bad.js"></script>\n\n次の本文\n\n'+post.replace('x.com','twitter.com'),{publish});
  assert.equal(result.hasXPosts,true);
  assert.equal(result.html.match(/class="twitter-tweet"/g).length,2);
  assert.ok(result.html.includes('https://twitter.com/Test/status/1234567890123456789"'));
  assert.match(result.html,/実測<br>結果 &amp; 考察/);
  assert.match(result.html,/次の本文/);
  assert.doesNotMatch(result.html,/<script|onclick|ref_src|bad.js/);
 }
 assert.equal((await render('```html\n'+post+'\n```')).hasXPosts,false);
 assert.equal((await render(post.replace('x.com','x.com.example.org'))).hasXPosts,false);
});

test('Google Maps embeds use a fixed frame and leave code samples inert',async()=>{
 const url='https://www.google.com/maps/embed?pb=!1m3!2d139.76!3d35.68!4m2';
 const source=`<iframe\n src="${url}" width="600" height="380" style="border:0;" allowfullscreen="" loading="lazy" referrerpolicy="no-referrer-when-downgrade" onload="bad()" srcdoc="bad"></iframe>`;
 for(const publish of [true,false]){
  const result=await render('前文\n'+source+'\n\n'+source.replace(url,'https://maps.google.com/maps?q=Tokyo&amp;output=embed')+'\n後文',{publish});
  assert.equal(result.hasMaps,true);
  assert.equal(result.html.match(/<iframe /g).length,2);
  assert.ok(result.html.includes(url));
  assert.match(result.html,/width="100%" height="380"/);
  assert.match(result.html,/query=35.68%2C139.76/);
  assert.match(result.html,/後文/);
  assert.doesNotMatch(result.html,/onload|bad\(|srcdoc/);
 }
 for(const other of ['https://www.google.com.example.org/maps/embed?pb=x','https://www.google.com/url?output=embed','javascript:alert(0)','https://www.google.com@evil.example/maps/embed?pb=x']){
  assert.doesNotMatch((await render(source.replace(url,other))).html,/<iframe\b/i);
 }
 assert.equal((await render('```html\n'+source+'\n```')).hasMaps,false);
});
