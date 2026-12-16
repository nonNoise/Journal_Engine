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
