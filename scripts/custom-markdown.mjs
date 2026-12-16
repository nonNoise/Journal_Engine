import markdownToHtml from 'zenn-markdown-html';
import {load} from 'cheerio';
import {randomUUID} from 'node:crypto';
const labels = {ai:'✦ 生成AIによる回答',verified:'✓ 実測・検証済み',hypothesis:'◇ 仮説・考察',todo:'⚗ 検証予定',failure:'⊗ 不具合・失敗',reference:'▤ 一次情報・参考資料'};
const statuses = ['未検証','一部検証済み','検証済み','誤り確認済み'];
export const escape = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

// Reconstruct an official post from text and a validated permalink only.
function xPost(lines, first) {
  if(!/^ {0,3}<blockquote\b[^>]*\btwitter-tweet\b/i.test(lines[first])) return;
  let last=first;
  while(last<lines.length && last-first<100 && !/<\/blockquote>/i.test(lines[last])) {
    if(/^ {0,3}(```|~~~|:::)/.test(lines[last+1]||'')) return;
    last++;
  }
  if(!/<\/blockquote>/i.test(lines[last]||'')) return;
  const source=lines.slice(first,last+1).join('\n');
  const end=source.search(/<\/blockquote>/i)+'</blockquote>'.length;
  const $=load(source.slice(0,end),null,false);
  const quote=$('blockquote.twitter-tweet').first();
  quote.find('script,style,iframe,object').remove();
  const link=quote.find('a[href]').last();
  const match=(link.attr('href')||'').match(/^https:\/\/(?:www\.)?(?:twitter|x)\.com\/([a-z\d_]{1,15}|i\/web)\/status\/(\d{1,20})\/?(?:[?#].*)?$/i);
  if(!match) return;
  const [,user,id]=match;
  const href='https://twitter.com/'+user+'/status/'+id;
  const theme=quote.attr('data-theme')==='dark'?'dark':'light';
  const conversation=quote.attr('data-conversation')==='none'?'none':'all';
  const date=link.text().trim();
  link.remove();
  quote.find('br').replaceWith('\n');
  quote.find('p').after('\n');
  const text=escape(quote.text().trim()).replaceAll('\n','<br>');
  let tail=source.slice(end);
  if(!tail.trim() && /^\s*<script\b/i.test(lines[last+1]||'')) tail=lines[++last];
  if(/^\s*<script\b/i.test(tail)) {
    while(!/<\/script>/i.test(tail) && last+1<lines.length && /^\s*(?:src=|charset=|<\/script>)/i.test(lines[last+1])) tail+='\n'+lines[++last];
    tail=tail.replace(/^\s*<script\b[\s\S]*?<\/script>/i,'');
  }
  return {last,tail,html:`<blockquote class="twitter-tweet" data-dnt="true" data-theme="${theme}" data-conversation="${conversation}"><p>${text}</p><a href="${href}">${escape(date||'Xで投稿を見る')}</a></blockquote>`};
}

// Only the Maps URL and height survive. Never copy iframe HTML from the source.
function mapBlock(lines,first){
  if(!/^ {0,3}<iframe\b/i.test(lines[first]))return;
  let last=first;
  while(last<lines.length && last-first<24 && !/<\/iframe\s*>/i.test(lines[last])){
    if(/^ {0,3}(```|~~~|:::)/.test(lines[last+1]||''))return;
    last++;
  }
  const end=lines[last]?.match(/<\/iframe\s*>/i);
  if(!end)return;
  const input=load(lines.slice(first,last+1).join('\n'),null,false)('iframe').first();
  const src=input.attr('src')||'';
  let url;
  try{url=new URL(src);}catch{return;}
  if(!['https://www.google.com','https://maps.google.com','https://www.google.co.jp','https://maps.google.co.jp'].includes(url.origin)
     ||url.username||url.password)return;
  const path=url.pathname, query=url.searchParams;
  const shared=/^\/maps\/embed\/?$/.test(path)&&query.get('pb');
  const api=/^\/maps\/embed\/v1\/(place|view|directions|streetview|search)$/.test(path);
  const legacy=/^\/maps\/?$/.test(path)&&query.get('output')==='embed';
  const custom=path==='/maps/d/embed'&&query.get('mid');
  if(!(shared||api||legacy||custom))return;
  const height=Math.max(200,Math.min(1000,parseInt(input.attr('height'),10)||450));
  const coords=query.get('pb')?.match(/!2d(-?[\d.]+)!3d(-?[\d.]+)/);
  const place=query.get('q')||query.get('center')||query.get('location')||query.get('destination')||
              (coords&&coords[2]+','+coords[1]);
  const link=custom?'https://www.google.com/maps/d/viewer?mid='+encodeURIComponent(query.get('mid')):
    place?'https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(place):'';
  const caption=link?`<a href="${escape(link)}" target="_blank" rel="noopener noreferrer">Google マップで開く</a>`:'Google マップ（地図はHTML版で表示）';
  return {last,tail:lines[last].slice(end.index+end[0].length),
    map:`<div class="journal-map"><iframe src="${escape(url.href)}" width="100%" height="${height}" title="Google マップ" style="border:0;display:block" loading="lazy" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>${caption}</div>`};
}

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
    const post=mapBlock(lines,i)||xPost(lines,i);
    if(post){
      if(post.map){
        const key='ANMAP'+randomUUID().replaceAll('-','');
        options.maps.set(key,post.map);
        add('<div data-map-key="'+key+'"></div>');
      }else add(post.html);
      if(post.tail.trim()) chunks.push(post.tail);
      i=post.last;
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
  const maps=new Map();
  const $=load(await convert(markdown, {...options,maps}),null,false);
  $('iframe,script,object,embed,audio,video').remove();
  $('img').each((_,el)=>{const src=$(el).attr('src')||'';if(!/^img\/[a-zA-Z0-9_.-]+$/.test(src)) $(el).replaceWith('<span class="blocked-image">[外部・不正画像は表示しません]</span>');});
  $('p').each((_,el)=>{const p=$(el);if(p.children('img').length===1&&p.children('em').length===1){const image=p.children('img').first(),caption=p.children('em').first();p.replaceWith('<figure>'+$.html(image)+'<figcaption>'+caption.html()+'</figcaption></figure>');}});
  $('div[data-map-key]').each((_,el)=>{
    const html=maps.get($(el).attr('data-map-key'));
    if(html)$(el).replaceWith(html);
  });
  const toc=[];
  $('h1,h2,h3,h4,h5,h6').each((i,el)=>{const id='section-'+(i+1);$(el).attr('id',id);toc.push({id,text:$(el).text(),level:Number(el.tagName[1])});});
  return {html:$.html(),toc,hasMaps:maps.size>0,hasXPosts:$('blockquote.twitter-tweet').length>0};
}
