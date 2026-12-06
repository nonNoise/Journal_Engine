import markdownToHtml from 'zenn-markdown-html';
import {load} from 'cheerio';
import {randomUUID} from 'node:crypto';
const labels = {ai:'✦ 生成AIによる回答',verified:'✓ 実測・検証済み',hypothesis:'◇ 仮説・考察',todo:'⚗ 検証予定',failure:'⊗ 不具合・失敗',reference:'▤ 一次情報・参考資料'};
const statuses = ['未検証','一部検証済み','検証済み','誤り確認済み'];
export const escape = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

// Fence-aware extraction keeps code literal. Longer colon delimiters wrap nested blocks.
async function convert(source, options, depth=0) {
  if(depth>30) throw new Error('コンテナの入れ子が深すぎます');
  const lines=source.split('\n'), chunks=[], replacements=[];
  const add=html=>{const token='ANBLOCK'+randomUUID().replaceAll('-',''); replacements.push([token,html]);chunks.push('',token,'');};
  for(let i=0;i<lines.length;i++) {
    const fence=lines[i].match(/^ {0,3}(`{3,}|~{3,})(.*)$/);
    if(fence) {
      const block=[lines[i]], content=[]; let closed=false;
      while(++i<lines.length){block.push(lines[i]); if(new RegExp('^ {0,3}'+fence[1][0]+'{'+fence[1].length+',}\\s*$').test(lines[i])){closed=true;break;} content.push(lines[i]);}
      const info=fence[2].trim();
      if(info==='mermaid') add(`<pre class="mermaid">${escape(content.join('\n'))}</pre>`);
      else if(info==='ai'||info.endsWith(':ai')) {
        const lang=info==='ai'?'text':info.slice(0,-3);
        const html=await markdownToHtml(fence[1]+lang+'\n'+content.join('\n')+'\n'+fence[1]);
        add(`<section class="classification ai"><div class="classification-label">${labels.ai} · 未検証</div>${html}</section>`);
      } else chunks.push(...block);
      continue;
    }
    const start=lines[i].match(/^(:{3,})(ai|verified|hypothesis|todo|failure|reference)(?:\s+(.*))?$/);
    if(!start){chunks.push(lines[i]);continue;}
    const inner=[]; let f=null, j=i+1;
    for(;j<lines.length;j++) {
      const line=lines[j], fm=line.match(/^ {0,3}(`{3,}|~{3,})/);
      if(f){if(new RegExp('^ {0,3}'+f[0]+'{'+f.length+',}\\s*$').test(line)) f=null;}
      else if(fm) f=fm[1];
      else if(line.trim()===start[1]) break;
      inner.push(line);
    }
    if(j===lines.length){chunks.push(lines[i]);continue;}
    i=j;
    let attrs={}, service=start[3]||'';
    const idx=service.indexOf('{');
    if(idx>=0) {try{attrs=JSON.parse(service.slice(idx));service=service.slice(0,idx).trim();}catch{ /* preserve label on malformed metadata */ }}
    const status=statuses.includes(attrs.status)?attrs.status:'未検証';
    const caption=labels[start[2]]+(start[2]==='ai'?' · '+escape(service||'AI')+' · '+status:'');
    const publicKeys=['model','obtained_at','verified_at','verification'];
    if(!options.publish||options.details) publicKeys.push('prompt','url');
    const attrsHtml=publicKeys.filter(k=>attrs[k]).map(k=>`<div><strong>${escape(k)}</strong>: ${escape(attrs[k])}</div>`).join('');
    add(`<section class="classification ${start[2]}"><div class="classification-label">${caption}</div>${attrsHtml?'<details><summary>出所・検証情報</summary>'+attrsHtml+'</details>':''}${await convert(inner.join('\n'),options,depth+1)}</section>`);
  }
  let html=await markdownToHtml(chunks.join('\n'),{htmlEmbed:false});
  for(const [token,content] of replacements) html=html.replace(new RegExp('<p[^>]*>'+token+'</p>'),()=>content);
  return html;
}

export async function render(markdown, options={}) {
  const $=load(await convert(markdown, options),null,false);
  $('iframe,script,object,embed,audio,video').remove();
  $('img').each((_,el)=>{const src=$(el).attr('src')||'';if(!/^img\/[a-zA-Z0-9_.-]+$/.test(src)) $(el).replaceWith('<span class="blocked-image">[外部・不正画像は表示しません]</span>');});
  $('p').each((_,el)=>{const p=$(el);if(p.children('img').length===1&&p.children('em').length===1){const image=p.children('img').first(),caption=p.children('em').first();p.replaceWith('<figure>'+$.html(image)+'<figcaption>'+caption.html()+'</figcaption></figure>');}});
  const toc=[];
  $('h1,h2,h3,h4,h5,h6').each((i,el)=>{const id='section-'+(i+1);$(el).attr('id',id);toc.push({id,text:$(el).text(),level:Number(el.tagName[1])});});
  return {html:$.html(),toc};
}
