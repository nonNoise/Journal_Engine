export function initPublisher({api,esc,dialog,toast,getCurrentId,saveCurrent}){
 const $=id=>document.getElementById(id);
 const on=(id,fn)=>{$(id).onclick=()=>Promise.resolve().then(fn).catch(e=>toast(e.message,true));};
 let timer;
 async function open(){
  clearTimeout(timer);
  await saveCurrent();
  const [cfg,articles]=await Promise.all([api('/publisher/config'),api('/articles')]);
  const active=getCurrentId();
  const field=(kind,key,label,type='text')=>`<label>${label}<input id="publish-${kind}-${key}" type="${type}" value="${esc(cfg[kind][key])}" autocomplete="off"></label>`;
  dialog('アップロード',`<div class="publish-form"><label>送信先<select id="publish-target"><option value="ssh">SSH / SFTPサーバー</option><option value="github">GitHub</option></select></label><fieldset id="publish-ssh"><legend>SSH接続設定</legend>${field('ssh','host','ホスト名')}${field('ssh','port','ポート','number')}${field('ssh','username','ユーザー名')}${field('ssh','remote_dir','送信先フォルダー（絶対パス）')}${field('ssh','key_file','秘密鍵のファイルパス（空欄でSSH Agent・既定鍵）')}<p class="muted">秘密鍵そのものはアプリへコピーしません。</p>${field('ssh','fingerprint','ホスト鍵の指紋（SHA256:…）')}<button id="publish-probe">接続先のホスト鍵を取得</button><p class="muted">初回は表示された指紋をサーバー管理者の情報と照合して登録してください。</p></fieldset><fieldset id="publish-github" hidden><legend>公開HTML用 GitHub（非公開リポジトリ）</legend>${field('github','owner','所有者（ユーザー名・組織名）')}${field('github','repo','リポジトリ名')}${field('github','branch','既存ブランチ')}${field('github','directory','公開ファイルの保存先（通常 docs、空欄でルート）')}<p class="muted">README付きの非公開リポジトリを作成してください。この設定はHTML・PDF用です。Webサイトの公開は別途行います。</p></fieldset><fieldset id="publish-github-source" hidden><legend>記事原本用 GitHub（別の非公開リポジトリ）</legend>${field('github_source','owner','所有者（ユーザー名・組織名）')}${field('github_source','repo','原本用リポジトリ名')}${field('github_source','branch','既存ブランチ')}<input id="publish-github_source-directory" type="hidden" value=""><p class="muted">原本は source/articles/ に保存します。プログラム本体の公開リポジトリには送信しません。</p></fieldset><button id="publish-save-config">接続設定を保存</button><label>送信する内容<select id="publish-mode"><option value="public">公開HTML・PDF</option><option value="source">Markdown原本・画像・添付</option><option value="both">両方（別々の非公開リポジトリへ）</option></select></label><p id="publish-source-note" class="danger" hidden>原本には非公開添付・AIプロンプトも含まれます。原本はリポジトリの source/articles/ に保存します。HTML用とは別の非公開リポジトリを指定してください。送信時に非公開であることを検査します。</p><div class="publish-select-actions"><button id="publish-select-all">全記事を選択</button><button id="publish-select-none">選択を解除</button></div><div class="catalog-selection">${articles.map(a=>`<label class="check"><input name="publish-article" type="checkbox" value="${esc(a.id)}" ${(active?a.id===active:a.html_exists)?'checked':''}><span>${esc(a.title)} <small>（${a.status==='published'?'公開':'下書き'}${a.html_exists?'':'／HTML未出力'}）</small></span></label>`).join('')||'<p>記事がありません。</p>'}</div><label class="check"><input id="publish-catalog" type="checkbox">記事一覧をTOPページ（index.html）として送信する</label><p class="muted">一覧を含める場合、一覧に掲載した記事をすべて選択してください。TOPページの実体を送信先直下に配置します。公開ファイルは事前にHTML・PDF出力した内容を送信します。</p><button id="publish-prepare" class="primary">送信ファイルを確認</button><button id="publish-last">前回の送信状況を見る</button></div>`);
  function values(){return Object.fromEntries(['ssh','github','github_source'].map(kind=>[kind,Object.fromEntries(Object.keys(cfg[kind]).map(key=>[key,key==='port'?Number($('publish-'+kind+'-'+key).value):$('publish-'+kind+'-'+key).value.trim()]))]));}
  const change=()=>{const ssh=$('publish-target').value==='ssh';$('publish-ssh').hidden=!ssh;$('publish-github').hidden=ssh;if(ssh)$('publish-mode').value='public';$('publish-mode').disabled=ssh;const mode=$('publish-mode').value;$('publish-source-note').hidden=mode==='public';$('publish-catalog').disabled=mode==='source';$('publish-github').hidden=ssh||mode==='source';$('publish-github-source').hidden=ssh||mode==='public';};
  $('publish-target').onchange=change;$('publish-mode').onchange=change;change();
  on('publish-save-config',async()=>{await api('/publisher/config',{method:'PUT',body:values()});toast('接続設定を保存しました。認証情報は保存していません。');});
  on('publish-probe',async()=>{const button=$('publish-probe');button.disabled=true;try{const data=await api('/publisher/ssh-fingerprint',{method:'POST',body:{host:$('publish-ssh-host').value,port:Number($('publish-ssh-port').value)}});if(confirm(`接続先のホスト鍵\n${data.algorithm}\n${data.fingerprint}\n\nサーバー管理者の情報と一致することを確認しましたか？\n一致する場合だけ登録してください。`))$('publish-ssh-fingerprint').value=data.fingerprint;}finally{button.disabled=false;}});
  on('publish-select-all',()=>document.querySelectorAll('input[name="publish-article"]').forEach(i=>i.checked=true));
  on('publish-select-none',()=>document.querySelectorAll('input[name="publish-article"]').forEach(i=>i.checked=false));
  on('publish-prepare',async()=>{const button=$('publish-prepare');button.disabled=true;button.textContent='送信対象を準備しています…';try{const plan=await api('/publisher/plan',{method:'POST',body:{target:$('publish-target').value,mode:$('publish-mode').value,config:values(),ids:[...document.querySelectorAll('input[name="publish-article"]:checked')].map(x=>x.value),include_catalog:$('publish-catalog').checked&&!$('publish-catalog').disabled}});review(plan);}finally{if(button.isConnected){button.disabled=false;button.textContent='送信ファイルを確認';}}});
  on('publish-last',()=>{const id=sessionStorage.getItem('journal-upload-id');if(!id)throw new Error('この画面からの送信履歴はありません。');return progress(id);});
 }
 function review(plan){
  dialog('送信先とファイルを確認',`<p><strong>${esc(plan.destination)}</strong></p><p>${plan.manifest.length}ファイル・${(plan.total/1024/1024).toFixed(2)} MB</p>${plan.mode!=='public'?'<p class="danger">原本には非公開添付・AIプロンプトが含まれます。専用の非公開リポジトリに送信します。</p>':''}<div class="export-files">${plan.manifest.map(f=>`${f.repository?'['+esc(f.repository)+'] ':''}${esc(f.remote_path)} (${Math.ceil(f.size/1024)} KB)`).join('\n')}</div><p>同名ファイルは上書きします。送信先の余分なファイルは削除しません。以前公開したファイルを取り下げる場合は送信先で削除してください。</p><p class="muted">「両方」はHTML用→原本用の順で送信し、途中失敗時は完了したリポジトリの変更を取り消しません。この確認時点の内容を送ります。有効期限は30分です。認証情報は今回の送信にだけ使用します。</p>${plan.target==='github'?'<label>GitHubトークン（対象リポジトリのContents: Read and write／両方の場合は2リポジトリへの権限が必要）<input id="publish-token" type="password" autocomplete="off"></label>':'<label>SSHパスワード（鍵認証の場合は空欄）<input id="publish-password" type="password" autocomplete="off"></label><label>秘密鍵のパスフレーズ（必要な場合）<input id="publish-passphrase" type="password" autocomplete="off"></label>'}<label class="check"><input id="publish-ack" type="checkbox">送信先・対象を確認し、アップロードを実行します</label><button id="publish-run" class="primary" disabled>アップロードする</button>`);
  $('publish-ack').onchange=()=>$('publish-run').disabled=!$('publish-ack').checked;
  on('publish-run',async()=>{const button=$('publish-run');button.disabled=true;const credentials=plan.target==='github'?{token:$('publish-token').value}:{password:$('publish-password').value,passphrase:$('publish-passphrase').value};for(const input of $('modal-body').querySelectorAll('input[type=password]'))input.value='';try{await api('/publisher/run/'+plan.id,{method:'POST',body:{confirmed:true,credentials}});sessionStorage.setItem('journal-upload-id',plan.id);await progress(plan.id);}catch(e){button.disabled=false;throw e;}finally{for(const key of Object.keys(credentials))credentials[key]='';}});
 }
 async function progress(id){
  const job=await api('/publisher/jobs/'+id);
  dialog('アップロード状況',`<p>${esc(job.destination)}</p><progress id="publish-progress" max="${job.manifest.length}" value="${job.done}" style="width:100%"></progress><p id="publish-state"></p><p id="publish-current" class="muted"></p><div id="publish-result"></div>`);
  const draw=item=>{
   if(!$('publish-state'))return;
   const bar=$('publish-progress');
   if(item.target==='ssh'){
    const t=item.transfer||{},total=t.total_bytes||0,sent=t.sent_bytes||0;
    if(total){bar.max=total;bar.value=sent;}else{bar.removeAttribute('value');}
    const amount=total?`ZIP ${(sent/1048576).toFixed(2)} / ${(total/1048576).toFixed(2)} MB（${Math.floor(sent/total*100)}%）`:'ZIPを準備中';
    const phase={preparing:'接続準備中',packing:'ZIP作成中',uploading:'送信中',extracting:'展開・上書き中（完了までお待ちください）',complete:'完了'}[t.phase]||'準備中';
    $('publish-state').textContent=amount+' — '+(item.state==='failed'?'失敗':item.state==='complete'?'展開・上書き完了':phase);
   }else{
    bar.max=item.manifest.length;bar.value=item.done;
    $('publish-state').textContent=`${item.done} / ${item.manifest.length} ファイル — `+({prepared:'未送信',running:'送信中（アプリを停止しないでください）',complete:'完了',failed:'失敗'}[item.state]);
   }
   $('publish-current').textContent=item.current;
   $('publish-result').textContent=item.error||item.result?.message||'';
   if(item.result?.source_url&&/^https:\/\/github\.com\//.test(item.result.source_url)){const link=document.createElement('a');link.href=item.result.source_url;link.textContent='原本のコミットを開く';link.target='_blank';link.rel='noopener noreferrer';$('publish-result').append(document.createElement('br'),link);}
   if(item.result?.url&&/^https:\/\/github\.com\//.test(item.result.url)){const link=document.createElement('a');link.href=item.result.url;link.textContent='GitHubのコミットを開く';link.target='_blank';link.rel='noopener noreferrer';$('publish-result').append(document.createElement('br'),link);}
  };
  draw(job);
  async function poll(){try{const next=await api('/publisher/jobs/'+id);draw(next);if(next.state==='running'&&$('publish-state')&&$('modal').open)timer=setTimeout(poll,1200);else if(next.state==='complete')toast('アップロードが完了しました');else if(next.state==='failed')toast(next.error,true);}catch(e){toast(e.message,true);}}
  if(job.state==='running')timer=setTimeout(poll,1200);
 }
 on('upload-manager',open);on('upload-editor',open);
}
