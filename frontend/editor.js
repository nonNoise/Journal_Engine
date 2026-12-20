import {initPublisher} from './publisher.js';
import {initSEO} from './seo.js';
import {EditorView,keymap} from '@codemirror/view';
import {EditorState,StateEffect,StateField} from '@codemirror/state';
import {basicSetup} from 'codemirror';
import {markdown} from '@codemirror/lang-markdown';
import {indentWithTab} from '@codemirror/commands';
import Split from 'split.js';

const $=id=>document.getElementById(id);
const assetPath=s=>s.split('/').map(encodeURIComponent).join('/');
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const buildDate=value=>value&&!Number.isNaN(Date.parse(value))?new Intl.DateTimeFormat('ja-JP',{timeZone:'Asia/Tokyo',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(value))+' JST':'未記録（再ビルドで表示）';
let appInfo={},token,config,current,editor,dirty=false,change=0,session=0,previewTimer,saveTimer,saving=null,previewRunning=false,previewAgain=false,allArticles=[],visibleArticles=[],searchSerial=0;
const addBookmark=StateEffect.define(), removeBookmark=StateEffect.define();
const bookmarks=StateField.define({create:()=>new Map(),update(value,tr){const next=new Map([...value].map(([k,p])=>[k,tr.changes.mapPos(p)]));for(const e of tr.effects){if(e.is(addBookmark))next.set(e.value.id,e.value.pos);if(e.is(removeBookmark))next.delete(e.value);}return next;}});
function toast(message,error=false){$('toast').textContent=message;$('toast').style.background=error?'#9b3341':'#17334a';$('toast').hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('toast').hidden=true,error?12000:6000);}
async function api(path,options={}){const headers={'x-journal-token':token,...options.headers};if(options.body && !(options.body instanceof FormData)){headers['Content-Type']='application/json';options.body=JSON.stringify(options.body);}const r=await fetch('/api'+path,{...options,headers});if(!r.ok){let data=await r.json().catch(()=>({detail:r.statusText}));throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));}return r.json();}
function action(id,fn){$(id).onclick=()=>Promise.resolve().then(fn).catch(e=>toast(e.message,true));}
function dialog(title,html){$('modal-title').textContent=title;$('modal-body').innerHTML=html;$('modal').scrollTop=0;if(!$('modal').open)$('modal').showModal();}
action('modal-close',()=>$('modal').close());
function metadata(){return {...current.metadata,title:$('title').value,emoji:$('emoji').value,category:$('category').value,tags:$('tags').value.split(',').map(x=>x.trim()).filter(Boolean),status:$('status').value};}
function draft(){if(current&&editor)localStorage.setItem('an-draft-'+current.metadata.id,JSON.stringify({markdown:editor.state.doc.toString(),metadata:metadata(),version:current.version}));}
function changed(){dirty=true;change++;$('save-state').textContent='未保存';draft();clearTimeout(previewTimer);previewTimer=setTimeout(preview,400);clearTimeout(saveTimer);saveTimer=setTimeout(()=>save().catch(e=>toast(e.message,true)),config.autosave_seconds*1000);}
async function save(){
 if(saving){await saving;if(dirty)return save();return;}
 if(!current||!dirty)return;
 const captured=session,n=change,aid=current.metadata.id;
 const payload={markdown:editor.state.doc.toString(),metadata:metadata(),version:current.version};
 $('save-state').textContent='保存中…';
 saving=api('/articles/'+aid,{method:'PUT',body:payload}).then(result=>{if(captured!==session)return;const pendingMeta=metadata();current=result;if(change!==n)current.metadata=pendingMeta;if(change===n){dirty=false;localStorage.removeItem('an-draft-'+aid);$('save-state').textContent='保存済み';}else{draft();$('save-state').textContent='未保存';}}).catch(e=>{$('save-state').textContent='保存失敗（本文はブラウザ内に退避）';throw e;}).finally(()=>saving=null);
 return saving;
}
async function leave(){clearTimeout(saveTimer);if(dirty)await save();if(dirty)throw new Error('保存完了を待ってから切り替えてください');session++;current=null;editor?.destroy();editor=null;$('editor-screen').hidden=true;$('list-screen').hidden=false;await loadList();}
async function loadList(){allArticles=await api('/articles');await filterList();}
async function filterList(){
 const seq=++searchSerial,q=$('search').value.toLowerCase(),cat=$('category-filter').value,tag=$('tag-filter').value,date=$('date-filter').value;
 let rows=allArticles.filter(a=>(!cat||a.category.includes(cat))&&(!tag||a.tags.some(t=>t.includes(tag)))&&(!date||a.created_at.startsWith(date)));
 if(q){rows=(await Promise.all(rows.map(async a=>{if((a.title+' '+a.tags.join(' ')).toLowerCase().includes(q))return a;const full=await api('/articles/'+a.id);return full.markdown.toLowerCase().includes(q)?a:null;}))).filter(Boolean);}
 if(seq!==searchSerial)return;
 visibleArticles=rows;
 $('article-count').textContent=rows.length;
 $('article-list').innerHTML=rows.length?rows.map(a=>`<article class="article-card"><div class="card-top"><span class="card-emoji">${esc(a.emoji)}</span><span class="pill">${a.status==='published'?'公開':'下書き'}</span></div><h3 tabindex="0" data-open="${a.id}">${esc(a.title)}</h3><div class="card-date">更新 ${esc(a.updated_at.slice(0,10))}　${esc(a.category)}</div><div class="muted">${a.tags.map(t=>'#'+esc(t)).join('　')}</div><div class="card-actions"><button data-open="${a.id}">編集</button><button data-share="${a.id}">SNS共有</button><button data-duplicate="${a.id}">複製</button><button data-folder="${a.id}">フォルダー</button><button data-delete="${a.id}">削除</button><span class="spacer"></span><span class="card-date">${a.html_exists?'HTML ':''}${a.pdf_exists?'PDF':''}</span></div></article>`).join(''):'<div class="empty"><div style="font-size:40px">📝</div><h2>ここから、開発の記録を。</h2><p>「新規記事」から最初の技術日誌を作成してください。</p></div>';
}
$('article-list').addEventListener('click',e=>{const el=e.target.closest('[data-open],[data-duplicate],[data-folder],[data-delete],[data-share]');if(!el)return;(async()=>{if(el.dataset.share)await shareArticle(el.dataset.share);if(el.dataset.open)await open(el.dataset.open);if(el.dataset.duplicate){const a=await api('/articles/'+el.dataset.duplicate+'/duplicate',{method:'POST'});await open(a.metadata.id);}if(el.dataset.folder)await api('/articles/'+el.dataset.folder+'/open-folder',{method:'POST'});if(el.dataset.delete&&confirm('記事をローカルのゴミ箱へ移動します。出力済みHTML/PDFは残ります。続けますか？')){await api('/articles/'+el.dataset.delete,{method:'DELETE'});await loadList();}})().catch(e=>toast(e.message,true));});
async function shareArticle(aid){
 const article=await api('/articles/'+aid);
 if(article.metadata.status!=='published')throw new Error('公開状態にしてHTMLを出力してから共有してください。');
 const response=await fetch('/export/'+encodeURIComponent(aid)+'/public-metadata.json');
 if(!response.ok)throw new Error('先に記事のHTMLを出力してください。');
 const snapshot=await response.json();
 if(snapshot.version!==article.version)throw new Error('記事が更新されています。HTMLを再出力・送信してから共有してください。');
 if((snapshot.seo?.base_url||'').replace(/\/$/,'')!==(config.base_url||'').replace(/\/$/,''))throw new Error('公開先ベースURLが変更されています。送信ファイルを確認して再送信してから共有してください。');
 const url=snapshot.seo?.canonical||'';
 if(!url.startsWith('https://'))throw new Error('設定の「公開先ベースURL」または記事のCanonical URLを設定し、HTMLを再出力してください。');
 const title=snapshot.seo?.title||article.metadata.title;
 const image='/export/'+encodeURIComponent(aid)+'/ogp.png';
 const x='https://x.com/intent/tweet?'+new URLSearchParams({text:title,url});
 const facebook='https://www.facebook.com/sharer/sharer.php?'+new URLSearchParams({u:url});
 dialog('SNS共有',`<p>${esc(title)}</p><img src="${image}" alt="投稿用画像のプレビュー" style="width:100%;max-width:600px;border-radius:8px"><p><a href="${esc(x)}" target="_blank" rel="noopener noreferrer">Xに投稿</a>　<a href="${esc(facebook)}" target="_blank" rel="noopener noreferrer">Facebookでシェア</a></p><p><a href="${image}" download="${esc(aid)}-ogp.png">投稿用画像を保存</a></p><p class="muted">HTMLと画像をサーバーへ送信してから共有してください。リンクの画像表示はSNS側の取得状況により変わります。画像を直接添付する場合は、保存して投稿画面で選択してください。</p><label>共有URL<input readonly value="${esc(url)}"></label><p class="muted">画像は記事の「SEO設定」→「独自OGP画像」で変更できます。未指定の場合はタイトルから生成します。</p>`);
}
$('article-list').addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.dataset.open)e.target.click();});
for(const id of ['search','category-filter','tag-filter','date-filter'])$(id).oninput=()=>filterList().catch(e=>toast(e.message,true));
let templates=[];
function templateOptions(items){
 return items.map(t=>`<option value="${esc(t.id)}" ${t.id==='journal'?'selected':''}>${esc(t.label)}</option>`).join('')||'<option value="journal">白紙</option>';
}
action('new-article',async()=>{
 dialog('新しい記事',`<label>タイトル<input id="new-title" value="無題の記事"></label>
  <label>テンプレート<select id="new-template" disabled>${templateOptions(templates)}</select></label>
  <p class="muted">個人用テンプレートは次のフォルダーに UTF-8 の .md ファイルを追加してください。<br><code style="overflow-wrap:anywhere">${esc((appInfo.data||'workspace').replaceAll('\\','/'))}/templates/</code></p>
  <button class="primary" id="create-confirm" disabled>記事を作成</button>`);
 const select=$('new-template'),create=$('create-confirm');
 templates=await api('/templates?options=true');
 if(!select.isConnected||!$('modal').open)return;
 select.innerHTML=templateOptions(templates);
 select.disabled=create.disabled=false;
 action('create-confirm',async()=>{
  const a=await api('/articles',{method:'POST',body:{title:$('new-title').value,template:select.value}});
  $('modal').close();await open(a.metadata.id);
 });
});
async function open(aid){
 if(current)await leave();
 current=await api('/articles/'+aid);session++;dirty=false;change=0;
 const recovery=localStorage.getItem('an-draft-'+aid);
 if(recovery&&confirm('未保存の本文がブラウザ内にあります。復元しますか？')){const d=JSON.parse(recovery);current.markdown=d.markdown;current.metadata={...current.metadata,...d.metadata};if(d.version!==current.version)toast('保存先が更新されています。復元内容を確認してから保存してください。');dirty=true;}
 for(const key of ['title','emoji','category','status'])$(key).value=current.metadata[key];$('tags').value=current.metadata.tags.join(', ');
 $('list-screen').hidden=true;$('editor-screen').hidden=false;$('save-state').textContent=dirty?'未保存（復元）':'保存済み';
 const commands=[{key:'Mod-s',run:()=>{save().catch(e=>toast(e.message,true));return true;}},{key:config.ai_shortcut,run:()=>{pasteAI().catch(e=>toast(e.message,true));return true;}},{key:config.preview_shortcut,run:()=>{setMode($('workbench').classList.contains('preview')?'split':'preview');return true;}},indentWithTab];
 editor=new EditorView({state:EditorState.create({doc:current.markdown,extensions:[basicSetup,markdown(),bookmarks,keymap.of(commands),EditorView.lineWrapping,EditorView.updateListener.of(update=>{if(update.docChanged)changed();}),EditorView.domEventHandlers({paste(event){const files=[...event.clipboardData.items].filter(i=>i.kind==='file').map(i=>i.getAsFile()).filter(Boolean);if(files.length){event.preventDefault();upload(files).catch(e=>toast(e.message,true));return true;}return false;},drop(event,view){if(event.dataTransfer.files.length){event.preventDefault();const pos=view.posAtCoords({x:event.clientX,y:event.clientY});if(pos!==null)view.dispatch({selection:{anchor:pos}});upload([...event.dataTransfer.files]).catch(e=>toast(e.message,true));return true;}return false;}})]}),parent:$('editor')});
 syncScroll();await preview();editor.focus();
}
// Keep external widgets away from the editor's DOM and local session.
function previewPosts(root){
 for(const quote of root.querySelectorAll('blockquote.twitter-tweet')){
  const id=quote.querySelector('a')?.href.match(/\/status\/(\d{1,20})$/)?.[1];
  if(!id)continue;
  const frame=document.createElement('iframe');
  frame.className='x-preview';
  frame.title='Xのポスト';
  frame.referrerPolicy='no-referrer';
  const params=new URLSearchParams({id,lang:'ja',dnt:'true',theme:quote.dataset.theme,conversation:quote.dataset.conversation});
  frame.src='https://platform.twitter.com/embed/Tweet.html?'+params;
  frame.style.cssText='display:block;width:100%;max-width:550px;height:0;margin:auto;border:0';
  quote.before(frame);
 }
}
window.addEventListener('message',event=>{
 if(event.origin!=='https://platform.twitter.com')return;
 const message=event.data?.['twttr.embed'];
 if(message?.method!=='twttr.private.resize')return;
 const height=message.params?.[0]?.height;
 if(!Number.isInteger(height)||height<1||height>6000)return;
 for(const frame of document.querySelectorAll('#preview iframe.x-preview')){
  if(frame.contentWindow!==event.source)continue;
  frame.style.height=height+'px';
  frame.nextElementSibling.hidden=true;
 }
});
async function preview(){
 if(!current||!editor)return;
 if(previewRunning){previewAgain=true;return;}
 previewRunning=true;const stamp=session,n=change,aid=current.metadata.id;
 try{
  $('preview-status').textContent='更新中…';const result=await api('/articles/'+aid+'/preview',{method:'POST',body:{markdown:editor.state.doc.toString()}});
  if(stamp!==session||n!==change){previewAgain=true;return;}
  $('preview').innerHTML=result.html;
  for(const img of $('preview').querySelectorAll('img')) img.src='/api/articles/'+aid+'/assets/'+img.getAttribute('src');
  for(const a of $('preview').querySelectorAll('a')){const href=a.getAttribute('href')||'';if(href.startsWith('attachments/'))a.href='/api/articles/'+aid+'/assets/'+href;else if(href.startsWith('http')){a.target='_blank';a.rel='noopener noreferrer';}}
  $('preview-toc').innerHTML=result.toc.map(t=>`<a href="#${t.id}">${esc(t.text)}</a>`).join('');
  if(result.hasXPosts)previewPosts($('preview'));
  await window.renderArticle($('preview'));$('preview-status').textContent='最新';
 }catch(e){$('preview-status').textContent='プレビューエラー';toast(e.message,true);}finally{previewRunning=false;if(previewAgain){previewAgain=false;setTimeout(preview,0);}}
}
let scrollGuard=false;
function syncScroll(){for(const [from,to] of [[editor.scrollDOM,$('preview-scroll')],[$('preview-scroll'),editor.scrollDOM]])from.onscroll=()=>{if(scrollGuard)return;scrollGuard=true;const denominator=from.scrollHeight-from.clientHeight;if(denominator>0)to.scrollTop=from.scrollTop/denominator*(to.scrollHeight-to.clientHeight);requestAnimationFrame(()=>scrollGuard=false);};}
function insert(text){const range=editor.state.selection.main;editor.dispatch({changes:{from:range.from,to:range.to,insert:text},selection:{anchor:range.from+text.length}});editor.focus();}
function aiBlock(text){const marks=':'.repeat(Math.max(3,...[...text.matchAll(/^(:{3,})/gm)].map(m=>m[1].length+1)));return '\n'+marks+'ai ChatGPT {"status":"未検証"}\n'+text+'\n'+marks+'\n';}
async function pasteAI(){const stamp=session;const text=await navigator.clipboard.readText();if(stamp!==session||!editor)return;insert(aiBlock(text));}
action('ai-paste',pasteAI);action('ai-wrap',()=>insert(aiBlock(editor.state.sliceDoc(editor.state.selection.main.from,editor.state.selection.main.to))));
action('insert-code',()=>insert('\n```python:example.py\n\n```\n'));
$('classification').onchange=e=>{if(e.target.value)insert('\n:::'+e.target.value+'\n\n:::\n');e.target.value='';};
action('ai-attributes',()=>{
 const pos=editor.state.selection.main.from,line=editor.state.doc.lineAt(pos);let heading=line;
 for(let n=line.number;n>=1;n--){const l=editor.state.doc.line(n);if(/^:{3,}ai(?:\s|$)/.test(l.text)){heading=l;break;}}
 if(!/^:{3,}ai(?:\s|$)/.test(heading.text))throw new Error('AIコンテナ内にカーソルを置いてください');
 const match=heading.text.match(/^(:{3,})ai\s*(.*)$/);let service=match[2],attrs={};const j=service.indexOf('{');if(j>=0){try{attrs=JSON.parse(service.slice(j));service=service.slice(0,j).trim();}catch{}}
 dialog('AIの出所・検証情報',`<label>サービス名<input id="ai-service" value="${esc(service)}"></label><label>検証状態<select id="ai-status">${['未検証','一部検証済み','検証済み','誤り確認済み'].map(x=>`<option ${x===attrs.status?'selected':''}>${x}</option>`).join('')}</select></label>${[['model','モデル名'],['obtained_at','回答取得日時'],['prompt','質問・プロンプト'],['url','参照URL'],['verified_at','検証日'],['verification','検証内容']].map(([key,name])=>`<label>${name}<input id="ai-${key}" value="${esc(attrs[key]||'')}"></label>`).join('')}<p class="muted">AI由来の表示は、検証済みに変更しても残ります。</p><button id="ai-apply" class="primary">適用</button>`);
 action('ai-apply',()=>{for(const key of ['status','model','obtained_at','prompt','url','verified_at','verification'])attrs[key]=$('ai-'+key).value;editor.dispatch({changes:{from:heading.from,to:heading.to,insert:match[1]+'ai '+$('ai-service').value+' '+JSON.stringify(attrs)}});$('modal').close();});
});
async function upload(files){
 const stamp=session,aid=current.metadata.id,view=editor;const id=crypto.randomUUID();view.dispatch({effects:addBookmark.of({id,pos:view.state.selection.main.from})});let links=[];
 try{for(const file of files){const form=new FormData();form.append('file',file);const image=file.type.startsWith('image/');const result=await api('/articles/'+aid+(image?'/images':'/attachments'),{method:'POST',body:form});links.push(image?'![]('+assetPath(result.path)+')':'['+file.name.replace(/[\[\]]/g,'')+']('+assetPath(result.path)+')');}if(stamp!==session||view!==editor){toast('ファイルは元の記事に保存しました。記事切替のため本文挿入は行いません。');return;}const pos=view.state.field(bookmarks).get(id);view.dispatch({changes:{from:pos,insert:'\n'+links.join('\n')+'\n'},effects:removeBookmark.of(id)});toast('ファイルを保存しました');}finally{if(editor===view)view.dispatch({effects:removeBookmark.of(id)});}
}
$('upload-input').onchange=()=>upload([...$('upload-input').files]).then(()=>{$('upload-input').value='';return showMedia();}).catch(e=>toast(e.message,true));
async function showMedia(){
 const [images,attachments]=await Promise.all([api('/articles/'+current.metadata.id+'/images'),api('/articles/'+current.metadata.id+'/attachments')]);
 dialog('画像・添付ファイル',`<button id="add-files" class="primary">ファイルを追加</button><p class="muted">画像は縦横比を保って自動調整します。幅を固定する例 <code>![](img/photo.png =320x)</code>。未使用画像は自動削除されません。</p><div id="media-list">${[...images,...attachments].map(f=>`<div class="media-item">${f.width?`<a href="/api/articles/${current.metadata.id}/assets/${esc(f.path)}" target="_blank"><img src="/api/articles/${current.metadata.id}/assets/${esc(f.path)}"></a>`:'📎'}<div class="info"><strong>${esc(f.name)}</strong><p>${f.width?f.width+' × '+f.height+' px · ':''}${Math.ceil(f.size/1024)} KB · ${f.used?'使用中':'未使用'}</p><button data-insert="${esc(f.path)}" data-image="${!!f.width}">本文に挿入</button><button data-copy="${esc(f.path)}">リンクをコピー</button>${f.width?`<button data-size="${esc(f.path)}">表示幅・説明</button><button data-replace="${esc(f.path)}">差し替え</button>`:`<label class="check"><input type="checkbox" data-public="${esc(f.path)}" ${metadata().public_attachments.includes(f.path)?'checked':''}>公開対象</label>`}<button class="danger" data-remove="${esc(f.path)}" data-used="${f.used}">削除</button></div></div>`).join('')||'<p>まだファイルがありません。</p>'}</div>`);
 action('add-files',()=>$('upload-input').click());
 $('media-list').onclick=e=>{const el=e.target;(async()=>{if(el.dataset.insert){insert(el.dataset.image==='true'?'\n![]('+el.dataset.insert+')\n':'\n[添付ファイル]('+assetPath(el.dataset.insert)+')\n');$('modal').close();}if(el.dataset.copy){await navigator.clipboard.writeText(el.dataset.copy);toast('コピーしました');}if(el.dataset.replace){const old=el.dataset.replace;const input=document.createElement('input');input.type='file';input.accept='image/png,image/jpeg,image/webp';const stamp=session;input.onchange=async()=>{try{if(!input.files.length)return;const f=new FormData();f.append('file',input.files[0]);const result=await api('/articles/'+current.metadata.id+'/images',{method:'POST',body:f});if(stamp!==session)return;const text=editor.state.doc.toString().replaceAll(old,result.path);editor.dispatch({changes:{from:0,to:editor.state.doc.length,insert:text}});await save();await showMedia();toast('画像を差し替えました。元画像は未使用画像として残ります。');}catch(e){toast(e.message,true);}};input.click();}if(el.dataset.size){const width=prompt('表示幅（px）。原本は変更しません。','500');if(width===null)return;if(!/^\d{1,4}$/.test(width))throw new Error('1～9999の整数を指定してください');const caption=prompt('キャプション','')||'';insert('\n!['+caption.replace(/[\[\]]/g,'')+']('+el.dataset.size+' ='+width+'x)\n*'+caption+'*\n');$('modal').close();}if(el.dataset.public){const list=new Set(current.metadata.public_attachments);el.checked?list.add(el.dataset.public):list.delete(el.dataset.public);current.metadata.public_attachments=[...list];changed();}if(el.dataset.remove&&confirm((el.dataset.used==='true'?'使用中です。本文の画像やリンクが表示できなくなります。':'')+'削除しますか？')){await api('/articles/'+current.metadata.id+'/assets/'+el.dataset.remove+'?force=true',{method:'DELETE'});await showMedia();}})().catch(e=>toast(e.message,true));};
}
action('media',showMedia);
action('history',async()=>{await save();const list=await api('/articles/'+current.metadata.id+'/backups');dialog('保存履歴から復元',list.map(name=>`<button data-restore="${esc(name)}">${esc(name)}</button>`).join('')||'<p>まだ履歴がありません。</p>');$('modal-body').onclick=e=>{if(!e.target.dataset.restore)return;(async()=>{if(!confirm('現在の記事をバックアップして、この履歴を復元しますか？'))return;const aid=current.metadata.id;await api('/articles/'+aid+'/restore/'+e.target.dataset.restore,{method:'POST',body:{version:current.version}});$('modal').close();$('modal-body').onclick=null;dirty=false;await open(aid);})().catch(e=>toast(e.message,true));};});
action('document-settings',()=>{const m=metadata();dialog('文書情報・出力設定',`${[['author','著者'],['document_number','文書番号'],['revision','Revision'],['affiliation','所属'],['abstract','概要']].map(([k,l])=>`<label>${l}<input id="doc-${k}" value="${esc(m[k])}"></label>`).join('')}<label>PDFテンプレート<select id="doc-template">${[['journal','技術日誌'],['technical-report','技術報告書'],['research','論文・研究資料風']].map(([v,l])=>`<option value="${v}" ${m.pdf_template===v?'selected':''}>${l}</option>`).join('')}</select></label>${[['cover','表紙を付ける'],['landscape','A4横向き'],['publish_ai_details','AIプロンプト・参照URLを公開する']].map(([k,l])=>`<label class="check"><input type="checkbox" id="doc-${k}" ${m[k]?'checked':''}>${l}</label>`).join('')}<button id="doc-apply" class="primary">適用</button>`);action('doc-apply',()=>{for(const k of ['author','document_number','revision','affiliation','abstract'])current.metadata[k]=$('doc-'+k).value;for(const k of ['cover','landscape','publish_ai_details'])current.metadata[k]=$('doc-'+k).checked;current.metadata.pdf_template=$('doc-template').value;changed();$('modal').close();});});
action('copy-link',async()=>{const base=(config.base_url||'').replace(/\/$/,'');const url=base?base+'/'+(current.metadata.seo?.slug||current.metadata.id)+'/':(current.metadata.seo?.canonical||location.origin+'/export/'+current.metadata.id+'/index.html');await navigator.clipboard.writeText(url);toast('公開リンクをコピーしました');});
action('settings',()=>{
 dialog('設定',`<section class="app-info"><strong>Journal Engine v${esc(appInfo.version||'不明')} <small>${esc(appInfo.build||'')}</small></strong><p>更新日時（画面ビルド）：${esc(buildDate(appInfo.updated_at))}</p><p>実行フォルダー：<code>${esc(appInfo.root||'旧版サーバーのため取得できません')}</code></p><p>記事データ：<code>${esc(appInfo.data||'不明')}</code></p></section><details id="profile-settings"><summary>プロフィールを編集</summary><div class="profile-form"><label class="check"><input id="profile-enabled" type="checkbox" ${config.profile_enabled?'checked':''}>記事一覧にプロフィールを表示する</label><div id="profile-avatar-preview"></div><div><button id="profile-browse">画像を参照して取り込む…</button> <button id="profile-clear">画像を解除</button></div><input id="profile-file" type="file" accept="image/png,image/jpeg,image/webp" hidden><input id="profile-avatar-value" type="hidden" value="${esc(config.profile_avatar)}"><p id="profile-upload-status" role="status" class="muted">画像はアプリ内にコピーします。PNG・JPEG・WebP／10MB以下。</p><label>名前<input id="profile-name" maxlength="120" value="${esc(config.profile_name)}" placeholder="${esc(config.author)}"></label><label>自己紹介<textarea id="profile-bio" maxlength="2000">${esc(config.profile_bio)}</textarea></label>${[['github','GitHub'],['x','X'],['website','Webサイト'],['rss','RSS']].map(([k,l])=>`<label>${l}のURL<input id="profile-${k}" type="url" placeholder="https://…" value="${esc(config['profile_'+k])}"></label>`).join('')}<p class="muted">名前・自己紹介・リンクは一覧HTML・PDFにも掲載します。空欄のリンクは表示しません。</p></div></details><label>Google Analytics / タグマネージャー：ID・設置コード<textarea id="setting-google_analytics_id" placeholder="G-XXXXXXXXXX / GTM-XXXXXXX またはGoogleの設置コード">${esc(config.google_analytics_id||'')}</textarea></label><p class="muted">コードを丸ごと貼り付けできます。G- / GTM-のIDを取り込み、種類に合ったタグを生成します。空欄で無効。公開ページに反映し、ローカル確認・PDFでは計測しません。</p><hr><h3>公開ページのフッター</h3><div id="footer-banner-preview"></div><button id="footer-banner-browse">バナー画像を参照…</button> <button id="footer-banner-clear">画像を解除</button><input type="file" id="footer-banner-file" accept="image/png,image/jpeg,image/webp" hidden><input type="hidden" id="setting-footer_banner" value="${esc(config.footer_banner||'')}"><p class="muted">PNG・JPEG・WebP／10MB以下。原本を保存し、公開時に縦横比を保って最大234×60pxのWebPへ縮小・圧縮します。</p><label>バナーのリンク先<input id="setting-footer_banner_url" type="url" value="${esc(config.footer_banner_url||'')}" placeholder="https://…"></label><label>バナーの説明（代替テキスト）<input id="setting-footer_banner_alt" value="${esc(config.footer_banner_alt||'')}"></label><label class="check"><input id="setting-footer_license_enabled" type="checkbox" ${config.footer_license_enabled!==false?'checked':''}>ライセンスリンクを表示</label><label>ライセンスリンクの表示名<input id="setting-footer_license_label" value="${esc(config.footer_license_label||'ライセンス')}"></label><p class="muted">ライセンス一覧は専用ページを自動生成します。TOP・記事のフッターに反映します。</p><hr><label>ロゴ画像</label><div class="logo-settings"><div id="logo-preview" class="logo-preview"></div><div><button id="logo-browse">参照して取り込む…</button> <button id="logo-reset">AN表示に戻す</button><p class="muted">PNG・JPEG・WebP／10MB以下。画像をアプリ内にコピーします。</p><p id="logo-status" role="status"></p></div></div><input id="logo-file" type="file" accept="image/png,image/jpeg,image/webp" hidden><input id="setting-logo" type="hidden" value="${esc(config.logo)}">${[['company','法人名'],['subtitle','サブタイトル（空欄で非表示）'],['intro_eyebrow','記事一覧：英字見出し（空欄で非表示）'],['intro_title','記事一覧：メイン見出し（空欄で非表示）'],['intro_description','記事一覧：説明文（空欄で非表示）'],['author','既定の著者'],['accent','アクセントカラー'],['base_url','公開先ベースURL'],['back_url','戻りURL（公開先ベースURLが未設定の場合のみ使用）'],['port','ポート（再起動後に反映）'],['autosave_seconds','自動保存（秒）'],['max_upload_mb','ファイル上限（MB）'],['ai_shortcut','AI貼付ショートカット'],['preview_shortcut','プレビュー切替ショートカット']].map(([k,l])=>`<label>${l}<input id="setting-${k}" value="${esc(config[k])}"></label>`).join('')}<button id="settings-save" class="primary">設定を保存</button>`);
 const previewBanner=()=>{const name=$('setting-footer_banner').value;$('footer-banner-preview').innerHTML=name?`<img src="/static/branding/${encodeURIComponent(name)}" alt="バナーのプレビュー" style="max-width:100%;max-height:120px">`:'';};previewBanner();
 action('footer-banner-browse',()=>$('footer-banner-file').click());
 action('footer-banner-clear',()=>{$('setting-footer_banner').value='';previewBanner();});
 const settingsSave=$('settings-save');
 let pendingImages=0;
 function bindImage(inputId,fieldId,buttons,preview,statusId,message){
  const input=$(inputId),field=$(fieldId),controls=buttons.map($),status=statusId?$(statusId):null;
  input.onchange=async()=>{
   const file=input.files[0];if(!file)return;
   pendingImages++;settingsSave.disabled=true;
   for(const control of controls)control.disabled=true;
   if(status)status.textContent='画像をコピーしています…';
   try{
    const body=new FormData();body.append('file',file);
    const result=await api('/settings/logo',{method:'POST',body});
    if(!input.isConnected||!$('modal').open)return;
    field.value=result.logo;preview();
    if(status)status.textContent=message;else toast(message);
   }catch(e){
    if(input.isConnected&&$('modal').open){
     if(status)status.textContent=e.message;
     toast(e.message,true);
    }
   }finally{
    input.value='';pendingImages--;settingsSave.disabled=pendingImages>0;
    for(const control of controls)control.disabled=false;
   }
  };
 }
 bindImage('footer-banner-file','setting-footer_banner',['footer-banner-browse','footer-banner-clear'],previewBanner,null,'バナー画像をコピーしました。「設定を保存」で反映します。');
 const previewLogo=()=>{$('logo-preview').innerHTML=$('setting-logo').value?`<img src="/static/branding/${encodeURIComponent($('setting-logo').value)}" alt="選択したロゴ">`:'<span class="brand-icon">JE</span>';};
 previewLogo();
 action('logo-browse',()=>$('logo-file').click());
 action('logo-reset',()=>{$('setting-logo').value='';previewLogo();$('logo-status').textContent='保存するとAN表示に戻ります。';});
 bindImage('logo-file','setting-logo',['logo-browse','logo-reset'],previewLogo,'logo-status','コピーしました。「設定を保存」で反映します。');
 initProfileSettings(bindImage);
 action('settings-save',async()=>{const c={...config,...profileValues()};for(const input of $('modal-body').querySelectorAll('input[id^="setting-"],textarea[id^="setting-"]')){const k=input.id.replace('setting-','');c[k]=input.type==='checkbox'?input.checked:(['port','autosave_seconds','max_upload_mb'].includes(k)?Number(input.value):input.value);}config=await api('/settings',{method:'PUT',body:c});applyConfig();$('modal').close();toast('設定を保存しました。公開先ベースURL・Google Analytics・フッターの変更は、送信ファイルの確認時に送信対象のHTML・PDFへ反映します。その他の変更は再出力してください。');});
});
function applyConfig(){
 renderProfile();
 for(const key of ['intro_eyebrow','intro_title','intro_description']){const el=$(key.replace('_','-'));const text=config[key]??'';el.textContent=text;el.hidden=!text.trim();}
 document.querySelector('.wordmark>span:last-child').innerHTML=esc(config.company)+(config.subtitle?'<small>'+esc(config.subtitle)+'</small>':'');
 const icon=document.querySelector('.wordmark>.brand-icon');icon.classList.toggle('custom-logo',Boolean(config.logo));icon.replaceChildren();
 if(config.logo){const img=document.createElement('img');img.src='/static/branding/'+encodeURIComponent(config.logo);img.alt=config.company+' ロゴ';img.onerror=()=>{icon.classList.remove('custom-logo');icon.textContent='JE';};icon.append(img);}else icon.textContent='JE';
 document.documentElement.style.setProperty('--accent',config.accent);document.title=[config.company,config.subtitle].filter(Boolean).join(' ');
}
function setMode(mode){$('workbench').className='workbench '+mode;document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('active',b.dataset.mode===mode));editor?.requestMeasure();}
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>setMode(b.dataset.mode));
for(const id of ['title','emoji','category','tags','status'])$(id).oninput=changed;
action('save',save);action('back',leave);action('home',async()=>{if(current)await leave();});action('fullscreen',()=>{document.body.classList.toggle('fullscreen');editor?.requestMeasure();});
action('theme',()=>{document.body.classList.toggle('dark');localStorage.setItem('an-theme',document.body.classList.contains('dark')?'dark':'light');});
window.addEventListener('beforeunload',e=>{if(dirty){draft();e.preventDefault();e.returnValue='';}});
window.addEventListener('keydown',e=>{if(current&&(e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();save().catch(e=>toast(e.message,true));}});
Split(['#source-pane','#preview-pane'],{sizes:[50,50],minSize:230,gutterSize:5});
(async()=>{const init=await api('/session');token=init.token;templates=init.templates||[];config=init.settings;appInfo=init.app_info||{};$('app-version').textContent=appInfo.version?'v'+appInfo.version+' · '+appInfo.build+'\n更新 '+buildDate(appInfo.updated_at):'旧版サーバー';$('app-version').title=appInfo.root||'アプリを更新して再起動してください';applyConfig();document.body.classList.toggle('dark',localStorage.getItem('an-theme')==='dark');await loadList();})().catch(e=>toast(e.message,true));

action('trash',async()=>{const list=await api('/trash');dialog('ゴミ箱',list.map(x=>'<button data-trash-restore="'+esc(x.name)+'">'+esc(x.title)+' を復元</button>').join('')||'<p>ゴミ箱は空です。</p>');$('modal-body').onclick=e=>{if(!e.target.dataset.trashRestore)return;api('/trash/'+e.target.dataset.trashRestore+'/restore',{method:'POST'}).then(()=>{$('modal').close();$('modal-body').onclick=null;return loadList();}).catch(e=>toast(e.message,true));};});

async function exportAll(){
 await save();
 const rows=await api('/articles'),published=rows.filter(a=>a.status==='published');
 dialog('全記事を一括出力',`<p>公開状態の全${published.length}記事と記事一覧を、HTML・PDFで毎回すべて生成します。</p><p class="muted">検索・絞り込みに関係なく全件を出力します。下書き${rows.length-published.length}件と非公開添付は公開対象に含めません。記事が多い場合は時間がかかります。</p><button id="batch-export-confirm" class="primary">すべて一括出力する</button>`);
 action('batch-export-confirm',async()=>{
  const preventClose=e=>e.preventDefault();
  $('modal').addEventListener('cancel',preventClose);$('modal-close').disabled=true;
  $('catalog-all').disabled=true;$('export-all').disabled=true;
  dialog('一括出力中',`<progress style="width:100%"></progress><p>全記事のHTML・PDFと記事一覧を生成しています。完了までアプリを停止しないでください。</p>`);
  try{
   const result=await api('/site/export',{method:'POST'});
   await loadList();
   dialog('一括出力が完了しました',`<p>公開状態の${result.count}記事と記事一覧を出力しました。</p><p><a href="${result.html}" target="_blank">一覧HTMLを開く</a> <a href="${result.pdf}" target="_blank">一覧PDFを開く</a></p><button id="batch-upload-next" class="primary">一括アップロードへ</button>`);
   action('batch-upload-next',()=>$('upload-manager').click());
  }catch(e){dialog('一括出力に失敗しました',`<p>${esc(e.message)}</p><p>原因を解消して一括出力を再実行してください。</p>`);throw e;}
  finally{$('modal').removeEventListener('cancel',preventClose);$('modal-close').disabled=false;$('catalog-all').disabled=false;$('export-all').disabled=false;}
 });
}
action('catalog-all',exportAll);action('export-all',exportAll);

function renderProfile(){
 const panel=$('profile-panel');panel.hidden=!config.profile_enabled;
 if(panel.hidden){panel.replaceChildren();return;}
 const name=config.profile_name||config.author||'';
 const links=[['profile_github','GitHub'],['profile_x','X'],['profile_website','Webサイト'],['profile_rss','RSS']].filter(([k])=>/^https?:\/\//i.test(config[k]||''));
 panel.innerHTML=`<div class="profile-avatar">${config.profile_avatar?`<img src="/static/branding/${encodeURIComponent(config.profile_avatar)}" alt="${esc(name)}のプロフィール画像">`:`<span>${esc([...name].slice(0,2).join('')||'JE')}</span>`}</div><div class="profile-content"><h2>${esc(name)}</h2>${config.profile_bio?`<p class="profile-bio">${esc(config.profile_bio)}</p>`:''}<nav class="profile-links" aria-label="プロフィールリンク">${links.map(([k,l])=>`<a href="${esc(config[k])}" target="_blank" rel="noopener noreferrer">${l}</a>`).join('')}</nav></div>`;

}
function initProfileSettings(bindImage){
 const fileInput=$('profile-file'),field=$('profile-avatar-value'),preview=$('profile-avatar-preview');
 const show=()=>{preview.innerHTML=field.value?`<img class="profile-form-preview" src="/static/branding/${encodeURIComponent(field.value)}" alt="プロフィール画像のプレビュー">`:'';};show();
 action('profile-browse',()=>fileInput.click());action('profile-clear',()=>{field.value='';show();});
 bindImage('profile-file','profile-avatar-value',['profile-browse','profile-clear'],show,'profile-upload-status','コピーしました。「設定を保存」で反映します。');
}
function profileValues(){
 const values={profile_enabled:$('profile-enabled').checked,profile_avatar:$('profile-avatar-value').value,profile_name:$('profile-name').value,profile_bio:$('profile-bio').value};for(const key of ['github','x','website','rss'])values['profile_'+key]=$('profile-'+key).value.trim();
 return values;
}


initPublisher({api,esc,dialog,toast,saveCurrent:save});
initSEO({api,esc,dialog,toast,getArticle:()=>current,saveCurrent:save,applyMetadata:values=>{current.metadata={...current.metadata,...values};for(const key of ['title','category'])$(key).value=current.metadata[key];$('tags').value=current.metadata.tags.join(', ');changed();}});

action('import-manager',async()=>{
 const cfg=(await api('/publisher/config')).github_source;
 const url=cfg.owner&&cfg.repo?'git@github.com:'+cfg.owner+'/'+cfg.repo+'.git':'';
 dialog('GitHubからインポート',`<label>非公開リポジトリのSSH URL<input id="import-url" value="${esc(url)}" placeholder="git@github.com:OWNER/REPO.git"></label>
 <label>ブランチ<input id="import-branch" value="${esc(cfg.branch||'main')}"></label>
 <label>取り込む内容<select id="import-kind"><option value="source">記事データ（source/articles）</option><option value="backup">記事のみ（復元用ZIP）</option><option value="migration">記事＋サイト設定（復元用ZIP）</option><option value="site">サイト設定のみ（復元用ZIP）</option></select></label>
 <p>記事には下書き・画像・添付を含みます。ロゴ・プロフィール・バナーなどの移行には、移行元の「一括アップロード」で「復元用バックアップ」を送信してください。編集履歴は取り込みません。</p>
 <p id="import-error" role="alert" class="danger"></p><button id="import-preview" class="primary">GitHubから読み込む</button>`);
 action('import-preview',async()=>{
  const button=$('import-preview'),error=$('import-error');
  const body={url:$('import-url').value.trim(),branch:$('import-branch').value.trim(),kind:$('import-kind').value};
  button.disabled=true;button.textContent='読み込み中…';
  try{
   const plan=await api('/import/preview',{method:'POST',body});
   if(!button.isConnected||!$('modal').open)return;
   const count=state=>plan.rows.filter(row=>row.state===state).length;
   const labels={new:'新規',update:'更新',same:'変更なし'};
   dialog('インポート内容の確認',`<p>${esc(body.url)} · ${esc(body.branch)} · ${esc(plan.commit.slice(0,8))}</p>
    <p ${body.kind==="site"?"hidden":""}>新規 ${count('new')}件 ／ 更新 ${count('update')}件 ／ 変更なし ${count('same')}件</p>
    <div class="export-files">${plan.rows.map(row=>esc(labels[row.state]+'　'+row.title)).join('\n')}</div>
    ${plan.site?`<fieldset><legend>サイト設定（変更 ${plan.site.changes} 項目）</legend>
    <p>サイト名　${esc(plan.site.company)}<br>プロフィール　${esc(plan.site.profile||'未設定')}</p>
    <p>ロゴ ${plan.site.logo?'あり':'なし'} ／ 顔画像 ${plan.site.avatar?'あり':'なし'} ／ バナー ${plan.site.banner?'あり':'なし'}</p>
    <p>見出し・著者・配色・プロフィール・リンク・フッターを含みます。空欄も反映します。公開先URL、解析ID、接続先、PC固有の設定は維持します。</p>
    <label class="check"><input type="checkbox" id="import-site">このPCのサイト設定を上書きする</label></fieldset>`:''}
    <p>ローカルにだけある記事やファイルは残ります。</p>
    ${count('update')?'<label class="check"><input id="import-overwrite" type="checkbox">更新対象の現在の内容を履歴に残し、GitHubの内容で上書きする</label>':''}
    <button id="import-apply" class="primary" disabled>${plan.site?'確認した内容を反映':'記事一覧に反映'}</button>`);
   const apply=$('import-apply'),overwrite=$('import-overwrite'),site=$('import-site');
   const refresh=()=>{apply.disabled=!!((site&&!site.checked)||(overwrite&&!overwrite.checked)||(!site&&!count('new')&&!overwrite));};
   if(overwrite)overwrite.onchange=refresh;
   if(site)site.onchange=refresh;
   refresh();
   action('import-apply',async()=>{
    apply.disabled=true;apply.textContent='反映中…';
    try{
     const result=await api('/import/apply',{method:'POST',body:{id:plan.id,confirmed:true,confirm_site:!!site?.checked,overwrite:!!overwrite?.checked}});
     if(plan.site){config=(await api('/session')).settings;applyConfig();}
     for(const id of ['search','category-filter','tag-filter','date-filter'])$(id).value='';
     await loadList();
     if(apply.isConnected)$('modal').close();
     toast((plan.site?'サイト設定を反映しました。':'')+(result.count?result.count+'件の記事を反映しました。':'')+'公開する場合は一括出力してください。');
    }catch(e){if(apply.isConnected)dialog('インポートできませんでした','<p>'+esc(e.message)+'</p>');}
   });
  }catch(e){if(button.isConnected&&$('modal').open){error.textContent=e.message;button.disabled=false;button.textContent='再度読み込む';}}
 });
});
