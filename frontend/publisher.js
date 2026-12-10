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
  const sshFields=(kind,title)=>`<fieldset id="publish-${kind}"><legend>${title}</legend>${field(kind,'host','ホスト名')}${field(kind,'port','ポート','number')}${field(kind,'username','ユーザー名')}${field(kind,'remote_dir','送信先フォルダー（絶対パス）')}${field(kind,'key_file','秘密鍵のファイルパス（空欄でSSH Agent・既定鍵）')}<p class="muted">秘密鍵そのものはコピー・保存しません。</p>${field(kind,'fingerprint','ホスト鍵の指紋（SHA256:…）')}<button id="publish-${kind}-probe">接続先のホスト鍵を取得</button><p class="muted">初回は指紋をサーバー管理者の情報と照合してください。</p>${kind==='ssh_source'?'<p class="danger">原稿には非公開情報が含まれます。Webから閲覧できない専用フォルダーを指定してください。公開用フォルダーの中には置かないでください。</p>':''}</fieldset>`;
  dialog('送信・バックアップ設定',`<div class="publish-form">
   <label>送信する内容<select id="publish-mode"><option value="public">生成物：HTML・PDF・記事一覧</option><option value="source">記事データ：選択した原稿・画像・添付</option><option value="backup">復元用バックアップ：全記事・画像・履歴・設定・ロゴ</option><option value="both">生成物＋選択した記事データ（GitHubのみ）</option></select></label>
   <label>送信方法<select id="publish-target"><option value="ssh">SSH / SFTPサーバー</option><option value="github">GitHub（非公開リポジトリ）</option></select></label>
   <p class="muted">生成物用と記事データ用の接続設定を別々に保存できます。復元用バックアップは記事データ用の接続先を使用します。</p>
   ${sshFields('ssh','生成物用 SSH接続設定')}${sshFields('ssh_source','記事データ・バックアップ用 SSH接続設定')}
   <fieldset id="publish-github"><legend>生成物用 GitHub（非公開リポジトリ）</legend>${field('github','owner','所有者（ユーザー名・組織名）')}${field('github','repo','リポジトリ名')}${field('github','branch','送信先ブランチ（未作成なら自動作成）')}${field('github','directory','保存先（通常 docs、空欄でルート）')}<p class="muted">非公開リポジトリを指定してください。空のリポジトリも自動で初期化します。Web公開はSSHなどで別途行います。</p></fieldset>
   <fieldset id="publish-github-source"><legend>記事データ・バックアップ用 GitHub（別の非公開リポジトリ）</legend>${field('github_source','owner','所有者（ユーザー名・組織名）')}${field('github_source','repo','原本用リポジトリ名')}${field('github_source','branch','送信先ブランチ（未作成なら自動作成）')}<input id="publish-github_source-directory" type="hidden" value=""><p class="muted">記事データは source/articles/、復元用バックアップは journal-backup/snapshot.zip に保存します。生成物用とは別の非公開リポジトリを指定してください。</p></fieldset>
   <button id="publish-save-config">接続設定を保存</button>
   <p id="publish-source-note" class="danger" hidden></p>
   <div id="publish-selection"><div class="publish-select-actions"><button id="publish-select-all">全記事を選択</button><button id="publish-select-none">選択を解除</button></div><div class="catalog-selection">${articles.map(a=>`<label class="check"><input name="publish-article" type="checkbox" value="${esc(a.id)}" ${(active?a.id===active:a.html_exists)?'checked':''}><span>${esc(a.title)} <small>（${a.status==='published'?'公開':'下書き'}${a.html_exists?'':'／HTML未出力'}）</small></span></label>`).join('')||'<p>記事がありません。</p>'}</div></div>
   <div id="publish-catalog-section"><label class="check"><input id="publish-catalog" type="checkbox">記事一覧をTOPページ（index.html）として送信する</label><p class="muted">一覧に掲載した記事をすべて選択してください。生成物は事前にHTML・PDF出力した内容を送信します。</p></div>
   <p class="muted">パスワード・トークンは送信時に入力します。接続設定やバックアップには保存しません。</p>
   <button id="publish-prepare" class="primary">送信ファイルを確認</button><button id="publish-last">前回の送信状況を見る</button></div>`);
  function values(){return Object.fromEntries(['ssh','ssh_source','github','github_source'].map(kind=>[kind,Object.fromEntries(Object.keys(cfg[kind]).map(key=>[key,key==='port'?Number($('publish-'+kind+'-'+key).value):$('publish-'+kind+'-'+key).value.trim()]))]));}
  const change=()=>{
   const ssh=$('publish-target').value==='ssh';
   $('publish-mode').querySelector('option[value="both"]').disabled=ssh;
   if(ssh&&$('publish-mode').value==='both')$('publish-mode').value='public';
   const mode=$('publish-mode').value,personal=mode==='source'||mode==='backup';
   $('publish-ssh').hidden=!ssh||personal;$('publish-ssh_source').hidden=!ssh||!personal;
   $('publish-github').hidden=ssh||personal;$('publish-github-source').hidden=ssh||mode==='public';
   $('publish-catalog').disabled=personal;$('publish-catalog-section').hidden=personal;
   $('publish-selection').hidden=mode==='backup';
   $('publish-source-note').hidden=mode==='public';
   $('publish-source-note').textContent=(mode==='backup'?'全記事・画像・添付・履歴・設定・使用中のロゴを復元用ZIPにまとめます。記事選択は不要です。認証情報は含みません。':'選択した記事の原稿・画像・添付を送信します。非公開添付やAIプロンプトも含まれます。設定・履歴の復元には「復元用バックアップ」を使用してください。')+(ssh?' Web公開領域の外に保存してください。':' 送信先が非公開リポジトリであることを検査します。');
  };
  $('publish-target').onchange=change;$('publish-mode').onchange=change;change();
  on('publish-save-config',async()=>{await api('/publisher/config',{method:'PUT',body:values()});toast('接続設定を保存しました。認証情報は保存していません。');});
  for(const kind of ['ssh','ssh_source'])on('publish-'+kind+'-probe',async()=>{const button=$('publish-'+kind+'-probe');button.disabled=true;try{const data=await api('/publisher/ssh-fingerprint',{method:'POST',body:{host:$('publish-'+kind+'-host').value,port:Number($('publish-'+kind+'-port').value)}});if(confirm(`接続先のホスト鍵\n${data.algorithm}\n${data.fingerprint}\n\nサーバー管理者の情報と一致することを確認しましたか？\n一致する場合だけ登録してください。`))$('publish-'+kind+'-fingerprint').value=data.fingerprint;}finally{button.disabled=false;}});
  on('publish-select-all',()=>document.querySelectorAll('input[name="publish-article"]').forEach(i=>i.checked=true));
  on('publish-select-none',()=>document.querySelectorAll('input[name="publish-article"]').forEach(i=>i.checked=false));
  on('publish-prepare',async()=>{const button=$('publish-prepare');button.disabled=true;button.textContent='送信対象を準備しています…';try{const plan=await api('/publisher/plan',{method:'POST',body:{target:$('publish-target').value,mode:$('publish-mode').value,config:values(),ids:$('publish-mode').value==='backup'?[]:[...document.querySelectorAll('input[name="publish-article"]:checked')].map(x=>x.value),include_catalog:$('publish-catalog').checked&&!$('publish-catalog').disabled}});review(plan);}finally{if(button.isConnected){button.disabled=false;button.textContent='送信ファイルを確認';}}});
  on('publish-last',()=>{const id=sessionStorage.getItem('journal-upload-id');if(!id)throw new Error('この画面からの送信履歴はありません。');return progress(id);});
 }
 function review(plan){
  dialog('送信先とファイルを確認',`<p><strong>${esc(plan.destination)}</strong></p><p>${plan.manifest.length}ファイル・${(plan.total/1024/1024).toFixed(2)} MB</p>${plan.mode!=='public'?`<p class="danger">${plan.mode==='backup'?'全記事・履歴・設定・ロゴの復元用バックアップです。':'原本には非公開添付・AIプロンプトが含まれます。'}${plan.target==='ssh'?'Webから閲覧できない専用フォルダーに送信してください。':'専用の非公開リポジトリに送信します。'}</p>`:''}<div class="export-files">${plan.manifest.map(f=>`${f.repository?'['+esc(f.repository)+'] ':''}${esc(f.remote_path)} (${Math.ceil(f.size/1024)} KB)`).join('\n')}</div><p>同名ファイルは上書きします。送信先の余分なファイルは削除しません。空のGitHubリポジトリはREADMEで初期化し、未作成のブランチも作成します。以前公開したファイルを取り下げる場合は送信先で削除してください。</p><p class="muted">「両方」はHTML用→原本用の順で送信し、途中失敗時は完了したリポジトリの変更を取り消しません。この確認時点の内容を送ります。有効期限は30分です。認証情報は今回の送信にだけ使用します。</p>${plan.target==='github'?'<label>GitHubトークン（対象リポジトリのContents: Read and write／両方の場合は2リポジトリへの権限が必要）<input id="publish-token" type="password" autocomplete="off"></label>':'<label>SSHパスワード（鍵認証の場合は空欄）<input id="publish-password" type="password" autocomplete="off"></label><label>秘密鍵のパスフレーズ（必要な場合）<input id="publish-passphrase" type="password" autocomplete="off"></label>'}<label class="check"><input id="publish-ack" type="checkbox">送信先・対象を確認し、アップロードを実行します</label><button id="publish-run" class="primary" disabled>アップロードする</button>`);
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
