'use strict'
const $=s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s)), page=$('#page'),dialog=$('#dialog')
const esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;')
const btn=(s,a,v='',cls='')=>'<button class="'+cls+'" data-a="'+a+'" data-v="'+esc(v)+'">'+esc(s)+'</button>',link=(s,h,p='')=>'<a class="btn '+p+'" href="#'+h+'">'+esc(s)+'</a>'
const opts=(items,sel)=>items.map(n=>'<option '+(n===sel?'selected':'')+'>'+esc(n)+'</option>').join('')
const choices=(id,items,values=[])=>'<div class="choices" id="'+id+'">'+items.map(n=>'<label><input type="checkbox" value="'+esc(n)+'" '+(values.includes(n)?'checked':'')+'>'+esc(n)+'</label>').join('')+'</div>'
const selected=id=>all('#'+id+' input:checked').map(x=>x.value)
const pages={home:'首頁',fridge:'我的冰箱',recommend:'食材推薦',ask:'食譜助手',create:'創意料理',browse:'食譜庫',saved:'我的收藏',shop:'購物清單',lab:'技術展示',about:'關於'}
let C,R,db,current,generated=[],timer,deadline,wake,at=0,key='',noticeId,route,seed=[],answerId='',mode='auto'
let S={fridge:[],saved:[],shop:[],avoid:[],ratings:[],theme:'跟隨系統'}
const write=()=>db.transaction('state','readwrite').objectStore('state').put(S,'guest')
const day=()=>{let t=new Date();return new Date(+t-t.getTimezoneOffset()*60000).toISOString().slice(0,10)}
const active=()=>S.fridge.filter(i=>(!i.date||i.date>=day())&&i.amount!==0&&!blocked(C.flags[i.name]))
const soon=i=>i.date&&Date.parse(i.date)-Date.parse(day())<=2*86400000
const blocked=flags=>flags?.some(n=>S.avoid.includes(n))
const allowed=r=>!blocked(r.avoid)
const names=r=>r.ingredients.map(x=>x.name)
const heading=(a,b)=>'<span class="meta">'+a+'</span><h1>'+b+'</h1>'
function toast(s){clearTimeout(noticeId);$('#toast').textContent=s;noticeId=setTimeout(()=>$('#toast').textContent='',4000)}
function theme(){document.documentElement.dataset.theme=S.theme==='深色'||S.theme==='跟隨系統'&&matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light'}
matchMedia('(prefers-color-scheme:dark)').onchange=theme
function popup(html){dialog.innerHTML='<div class="row spread"><b>AI 料理研究室</b>'+btn('關閉','close')+'</div>'+html;dialog.showModal()}
function settings(){popup('<h2>飲食偏好</h2><p>勾選要套用的素食類別或要避開的食材。採保守文字篩選，複合調味料仍須核對標示。</p>'+choices('prefs',C.avoid,S.avoid)+'<p>顯示模式 <select id="theme">'+opts(['跟隨系統','淺色','深色'],S.theme)+'</select></p>'+btn('套用設定','apply','','primary')+'<h2>訪客資料</h2><p>僅存於本裝置此瀏覽器。匯入時會取代目前資料，建議先匯出備份。</p>'+btn('匯出 JSON','export')+' <input type="file" id="import" accept=".json">')
 $('#import').onchange=async e=>{try{const data=JSON.parse(await e.target.files[0].text());if(!['fridge','saved','shop','ratings','avoid'].every(k=>Array.isArray(data[k]))||!data.fridge.every(i=>Object.hasOwn(C.units,i.name)&&typeof i.date==='string'&&(i.amount===''||Number(i.amount)>0))||!data.saved.every(i=>i&&typeof i.id==='string'&&(Object.hasOwn(C.recipes,i.id)||(/^(custom-[0-9]+|[a-f0-9]{64})$/.test(i.id)&&typeof i.body==='string')))||!data.shop.every(i=>typeof i.text==='string')||!data.avoid.every(n=>C.avoid.includes(n)))throw Error();if(confirm('以匯入檔取代本機個人資料？')){S=Object.fromEntries(Object.keys(S).map(k=>[k,data[k]]));write();theme();dialog.close();render()}}catch{alert('無法匯入，請使用本站匯出的 JSON。')}}}
$('#settings').onclick=()=>settings()
function engine(){return '<div class="panel"><label>生成方式 <select id="engine">'+Object.entries({auto:C.cloud?'Groq 共用額度':'本機 Qwen3 4B',...(!C.cloud?{groq:'Groq 共用額度'}:{}),personal:'我的 Groq 金鑰',rules:'僅使用規則'}).map(([v,t])=>'<option value="'+v+'" '+(mode===v?'selected':'')+'>'+t+'</option>').join('')+'</select></label> <span id="secret" '+(mode==='personal'?'':'hidden')+'><input id="key" type="password" autocomplete="off" placeholder="'+(key?'金鑰已暫存於記憶體':'貼上個人 Groq 金鑰')+'">'+btn('清除金鑰','forget')+'</span><p>選用 Groq 會將問題、料理候選及參考食譜片段送往雲端。個人金鑰由瀏覽器直接傳給 Groq，重新整理即清除。失敗時使用規則。</p></div>'}
async function post(task,d){
 d.avoid=S.avoid
 async function send(){const res=await fetch('/api/'+task,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});const j=await res.json();if(j.error)throw Error(j.error);return j}
 if(d.engine==='personal'){key=$('#key').value.trim()||key;$('#key').value='';$('#key').placeholder=key?'金鑰已暫存於記憶體':'請輸入金鑰';if(!key)throw Error('請先輸入個人金鑰，或改選其他模式。')}
 const r=await send()
 if(!r.payload||d.engine!=='personal')return r
 try{const res=await fetch('https://api.groq.com/openai/v1/chat/completions',{method:'POST',redirect:'error',credentials:'omit',headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},body:JSON.stringify(r.payload),signal:AbortSignal.timeout(35000)});if(!res.ok)throw Error();d.reply=JSON.parse((await res.json()).choices[0].message.content)}catch{d.reply=null}
 return send()
}
function card(r,x){
 return '<article class="card">'+art(r.title)+'<small>已審核食譜　/　'+esc(r.category)+'</small><h3>'+esc(r.title)+'</h3><p>'+esc(r.serving)+' · '+esc(names(r).slice(0,4).join('、'))+'</p>'+(x?'<div><b>品項符合 '+Math.round(x.coverage*100)+'%</b>　'+esc(x.reason)+'<p>已有 '+esc(x.owned.join('、'))+'<br>待補 '+esc(x.missing.concat(x.short||[]).join('、')||'無')+'<br>'+esc((x.checks||[]).join('、'))+'</p>'+(x.urgent?.length?'<p>優先用 '+esc(x.urgent.join('、'))+'</p>':'')+btn('補進購物清單','missing',r.recipe_id)+'</div>':'')+'<div class="row">'+link('看食譜','dish/'+r.recipe_id,'primary')+btn('問助手','ask',r.recipe_id)+btn('改編','adapt',r.recipe_id)+'</div></article>'
}
function home(){
 let list=R.filter(allowed),r=list[Math.floor(Date.parse(day())/86400000)%list.length]
 page.innerHTML='<section class="hero"><div><span class="meta">DAILY RECIPE　 /　 今日料理</span><h1>'+esc(r?.title||'今天想吃什麼？')+'</h1><p>'+esc(r?names(r).slice(0,5).join('、'):'請調整飲食偏好。')+'</p><div class="row">'+(r?link('閱讀食譜','dish/'+r.recipe_id,'primary'):'')+link('用冰箱食材找菜','recommend')+'</div></div>'+art(r?.title||'蛋')+'</section><h2>今天，從哪裡開始？</h2><div class="grid">'+[['fridge','整理冰箱',active().length+' 種可用食材，'+active().filter(soon).length+' 種即將到期'],['ask','問一道菜','查份量、步驟與食品安全提醒'],['create','換個做法','從風味、口感和手邊食材創作']].map(([h,a,b],i)=>'<a href="#'+h+'" class="card"><span class="meta">0'+(i+1)+'　↗</span><h3>'+a+'</h3>'+b+'</a>').join('')+'</div><div class="row spread"><h2>本期選菜</h2>'+link('全部食譜','browse')+'</div><div class="grid">'+list.filter(x=>x!==r).filter((x,i)=>i%12===0).slice(0,3).map(x=>card(x)).join('')+'</div>'
}
function browse(){
 page.innerHTML=heading('COLLECTION　/　100 道','食譜庫')+'<div class="row"><input class="grow" id="search" placeholder="輸入菜名或食材"><select id="cat">'+opts(['全部分類',...new Set(R.map(x=>x.category))])+'</select></div><p id="count"></p><div class="grid" id="results"></div>'
 function filter(){let list=R.filter(r=>allowed(r)&&[r.title,...names(r)].join(' ').includes($('#search').value.trim())&&(!$('#cat').selectedIndex||r.category===$('#cat').value));$('#count').textContent='符合條件 '+list.length+' 道';$('#results').innerHTML=list.map(r=>card(r)).join('')}
 $('#search').oninput=$('#cat').onchange=filter;filter()
}
function fridge(){
 page.innerHTML=heading('PANTRY','我的冰箱')+'<div class="panel"><form class="row" id="add"><input required list="foods" id="name" placeholder="食材名稱"><datalist id="foods">'+opts(Object.keys(C.units))+'</datalist><input type="number" id="amount" placeholder="數量（可留空）" min=".001" step="any"><select id="unit"><option>未指定</option></select><label>到期日 <input type="date" id="date"></label><button class="primary">新增或更新</button></form><small>同名食材以新輸入的總量取代舊資料。逾期及偏好排除的食材不列入推薦。</small></div>'+S.fridge.map((i,n)=>'<div class="row spread listrow"><b>'+esc(i.name)+'　'+esc(i.amount?i.amount+i.unit:'未定量')+'</b><small>'+esc(i.date||'無期限資料')+(i.date&&i.date<day()?' 已逾期':soon(i)?' 即將到期':'')+(blocked(C.flags[i.name])?' 已排除':'')+'</small><div>'+btn('編輯','edit',n)+btn('移除','remove',n)+'</div></div>').join('')+'<p>'+link('推薦料理','recommend','primary')+' '+btn('用冰箱創作','adapt')+'</p>'
 $('#name').oninput=()=>{let u=C.units[$('#name').value];$('#unit').innerHTML=opts(Array.isArray(u)&&u.length?u:['未指定'],u?.includes('g')?'g':undefined)}
 $('#add').onsubmit=e=>{e.preventDefault();let name=$('#name').value.trim();if(!Object.hasOwn(C.units,name))return toast('請從食材清單選取');S.fridge=S.fridge.filter(i=>i.name!==name);S.fridge.push({name,amount:+$('#amount').value||'',unit:$('#unit').value,date:$('#date').value});write();fridge()}
}
let results=[]
function recommend(){
 page.innerHTML=heading('FROM YOUR PANTRY','食材推薦')+'<p>'+esc(active().map(i=>i.name).join('、')||'冰箱還沒有可用食材。')+'</p><div class="row">'+link('編輯冰箱','fridge')+'<select id="model">'+opts(['混合推薦','食材比對','Softmax','Sigmoid'])+'</select>'+btn('更新推薦','rank','','primary')+'</div><p id="status"></p><div class="grid" id="results"></div>'
 if(active().length)rank()
}
async function rank(){
 let a=active(),have=a.map(i=>i.name),soonNames=a.filter(soon).map(i=>i.name),status=$('#status'),target=$('#results')
 status.textContent='正在比對…'
 try{results=(await post('recommend',{rows:a.map(i=>[i.name,i.amount,i.unit]),mode:$('#model').value,soon:soonNames})).items;status.textContent='優先顯示核心食材齊備的料理，同組內加權優先使用兩天內到期的食材。'}catch{
 results=R.map(r=>{let need=Object.keys(r.groups).filter(n=>r.groups[n]!=='可選'),owned=need.filter(n=>have.includes(n));return {id:r.recipe_id,coverage:owned.length/need.length,owned,missing:need.filter(n=>!have.includes(n)),reason:'離線比對，請核對份量',urgent:owned.filter(n=>soonNames.includes(n))}}).filter(x=>allowed(C.recipes[x.id])&&x.owned.length).sort((a,b)=>b.coverage-a.coverage).slice(0,12);status.textContent='離線模式，只比對食材名稱。'}
 target.innerHTML=results.map(x=>card(C.recipes[x.id],x)).join('')||'沒有符合條件的料理，請調整冰箱或偏好。'
}

function dish(id){
 let r=Object.hasOwn(C.recipes,id)&&C.recipes[id];if(!r)return browse()
 current=r
 page.innerHTML=heading('已審核食譜　 /　'+id,esc(r.title))+(allowed(r)?'':'<p class="warn">與目前的飲食限制衝突。</p>')+'<div class="row">'+btn('開始料理','cook','','primary')+btn('收藏','save',id)+btn('另存自訂做法','custom',id)+btn('加入購物清單','buy',id)+btn('問助手','ask',id)+btn('改編','adapt',id)+'</div><div class="split"><div><div class="panel">'+art(r.title)+'<h3>'+esc(r.serving)+'</h3>'+r.ingredients.map(i=>'<div class="listrow">'+(i.optional?'選用　':'')+esc(i.raw_line)+'</div>').join('')+'<p class="pre">'+esc(r.conditions)+'</p></div></div><div><div class="warn">'+esc(r.safety)+'<br>過敏原　'+esc(r.allergens.join('、'))+'</div><h2>料理步驟</h2><ol>'+r.steps.map(s=>'<li class="pre">'+esc(s)+'</li>').join('')+'</ol>'+(r.extra?'<details><summary>進階做法</summary><p class="pre">'+esc(r.extra)+'</p></details>':'')+'<details><summary>原作與食安來源</summary>'+r.sources.map(s=>'<p><a class="link" target="_blank" rel="noopener" href="'+esc(s.source_url)+'">'+esc(s.attribution||s.source_code)+'</a></p>').join('')+'</details></div></div>'
}
function cook(){
 if(!allowed(current))return toast('此道料理與偏好衝突。')
 at=0;popup('<h2>'+esc(current.title)+'</h2><small id="part"></small><p class="step pre" id="step"></p><div class="row">'+btn('上一步','prev')+btn('下一步','next','','primary')+btn('放大文字','zoom')+'</div><p class="warn">'+esc(current.safety)+'</p><div class="row"><input id="minutes" aria-label="分鐘" type="number" min="0.1" step="0.1" value="5" style="width:90px">分鐘'+btn('開始計時','timer')+btn('停止','stop')+'<output class="timer" id="clock"></output></div>');step()
 navigator.wakeLock?.request('screen').then(w=>{if(dialog.open)wake=w;else w.release()}).catch(()=>{})
}
function step(){at=Math.max(0,Math.min(at,current.steps.length-1));$('#part').textContent='步驟 '+(at+1)+' / '+current.steps.length;$('#step').textContent=current.steps[at]}
dialog.onclose=()=>{clearInterval(timer);wake?.release();wake=null}
function ask(){
 page.innerHTML=heading('RECIPE ASSISTANT','食譜助手')+'<p>可先選一道料理，再詢問份量或做法。回答節錄自審核版，完整條件請開啟食譜。</p><select id="focus"><option value="">依菜名搜尋</option>'+R.filter(allowed).map(r=>'<option value="'+r.recipe_id+'" '+(answerId===r.recipe_id?'selected':'')+'>'+esc(r.title)+'</option>').join('')+'</select>'+engine()+'<form class="row" id="question"><input id="q" required maxlength="100" class="grow" placeholder="例如，蒸水蛋要加多少水？"><button class="primary">送出問題</button></form><div id="response"></div>'
 $('#question').onsubmit=async e=>{e.preventDefault();let el=$('#response'),q=$('#q').value,id=$('#focus').value;el.textContent='正在查找食譜…'
 try{let a=await post('ask',{q,id,engine:mode})
 if(a.options){el.innerHTML='<p>請確認菜名和飲食偏好</p>'+a.options.filter(t=>allowed(R.find(r=>r.title===t))).map(t=>btn(t,'ask',R.find(r=>r.title===t).recipe_id)).join(' ');return}
 let r=C.recipes[a.id];answerId=a.id;if($('#focus'))$('#focus').value=a.id
 el.innerHTML='<article class="panel"><small>'+esc(a.label)+' · '+a.id+'</small><h2>'+esc(r.title)+'</h2><p class="pre">'+esc(a.text)+'</p><div class="warn">'+esc(r.safety+' '+r.allergens.join('、'))+'</div>'+link('完整食譜','dish/'+a.id)+'</article>'
 }catch(err){el.textContent=err.message+'　離線時可直接查詢食譜庫。'}}
}
function create(){
 const exclusions=C.foods.filter(n=>blocked(C.flags[n]))
 const pool=C.foods.filter(n=>!exclusions.includes(n))
 page.innerHTML=heading('FLAVOUR STUDIO','創意料理實驗室')+'<p>選擇至少兩種食材，僅自動添加水、油、鹽。已套用飲食偏好。'+(seed.length?'已帶入可辨識的食材，其餘請另行確認。':'')+'</p>'+btn('帶入冰箱','adapt')+'<h3>一定要用</h3>'+choices('must',pool)+'<h3>可以選用</h3>'+choices('opt',pool,seed)+'<details><summary>禁止使用</summary>'+choices('ban',pool)+'</details><div class="row"><select id="kind">'+opts(C.modes)+'</select><select id="style">'+opts(C.styles)+'</select><label>創意程度 <input type="range" min="1" max="5" value="3" id="level"><output id="val">3</output></label><label>道數 <select id="num">'+opts([1,3,5],3)+'</select></label></div>'+engine()+btn('生成料理','generate','','primary')+'<p id="status"></p><div id="out"></div>'
 $('#level').oninput=()=>$('#val').value=$('#level').value
 $('#out').innerHTML=generated.map(creativeCard).join('')
}
function flavor(a){
 const members=Object.entries(C.compounds).map(([code,v])=>[v,a.ns.filter(n=>C.evidence.some(z=>z[0]===n&&z[2].includes(code)))]).filter(x=>x[1].length)
 const xy=(i,n,r)=>[150+Math.sin(i*2*Math.PI/n)*r,130-Math.cos(i*2*Math.PI/n)*r]
 const svg='<svg viewBox="0 0 300 265" width="290" style="max-width:100%" fill="currentColor" text-anchor="middle" font-size="13">'
 let net='',rad='',points=[]
 a.ns.forEach((n,i)=>{let [x,y]=xy(i,a.ns.length,90);for(let j=0;j<i;j++){let [u,v]=xy(j,a.ns.length,90),count=members.filter(p=>p[1].includes(n)&&p[1].includes(a.ns[j])).length;if(count)net+='<path d="M'+x+' '+y+'L'+u+' '+v+'" stroke="#43947c" stroke-width="'+(3*count)+'"/>'}
 let [u,v]=xy(i,a.ns.length,113);net+='<text x="'+u+'" y="'+v+'">'+esc(n)+'</text>'})
 ;[...'鮮甜酸辛厚淡'].forEach((t,i)=>{let [u,v]=xy(i,6,117);rad+='<path d="M150 130L'+u+' '+v+'" stroke="#888"/><text x="'+u+'" y="'+v+'">'+t+'</text>';points.push(xy(i,6,100*a.ns.filter(n=>C.taste[n].includes(t)).length/a.ns.length).join(','))})
 return '<details><summary>風味網絡、味道雷達與研究來源</summary>'+svg+net+'</svg>'+svg+rad+'<polygon points="'+points.join(' ')+'" fill="#e0803088" stroke="#c66226"/></svg><p>線越粗，共同成分越多。雷達為味道標籤比例。研究樣品採聯集，不代表成品實測值。</p>'+members.map(([v,n])=>'<p>'+esc(n.join('、')+' · '+v[0]+'（'+v[3]+'） CAS '+v[1])+' <a class="link" href="https://pubchem.ncbi.nlm.nih.gov/compound/'+v[2]+'">CID '+v[2]+'</a></p>').join('')+C.evidence.filter(x=>a.ns.includes(x[0])).map(x=>'<div>'+esc(x[0]+' · '+x[1]+' '+(x[4]||''))+' <a class="link" href="'+esc(C.sources[x[3]].url)+'" target="_blank" rel="noopener">文獻 '+x[3]+'</a></div>').join('')+'</details>'
}
function creativeCard(a,i){return '<article class="panel"><small>AI 生成 · 尚未人工審核　/　參考 '+esc(a.origin)+'</small><p class="pre">'+esc(a.body)+'</p><div class="warn">'+esc(a.note+' '+a.allergy)+'</div><p>互補組合　'+esc(a.good.join('、')||'未命中')+'</p><details><summary>綜合分數 '+a.fit+' · 查看計算依據</summary>'+['成分交集占聯集','互補規則命中率','共現餘弦相似度','遮蔽預測相對均勻機率（封頂）','實作便利性','新穎度'].map((n,j)=>'<p>'+n+' <progress value="'+a.scores[j]+'" max="100"></progress> '+a.scores[j]+' 分 × '+a.weights[j]+'%</p>').join('')+'便利性按食材數、肉蝦與蒸煮扣分。新穎度依食材、用量、技法相似度反推，權重 65%、20%、15%，無用量時按其餘比例重算。</details>'+flavor(a)+btn('收藏','keep',i)+' '+btn('試做評分','rate',a.key)+'</article>'}
async function generate(b){
 const el=$('#out'),st=$('#status');b.disabled=true;el.innerHTML='';st.textContent='正在比對搭配與安全條件，首次載入本機模型可能需要一分鐘。'
 try{let r=await post('create',{must:selected('must'),opt:selected('opt'),ban:selected('ban'),level:+$('#level').value,k:+$('#num').value,mode:$('#kind').value,style:$('#style').value,engine:mode});if(!el.isConnected)return;generated=r.items;st.textContent=r.label+' · '+r.items.length+' 道';el.innerHTML=generated.map(creativeCard).join('')}catch(e){st.textContent=e.message}finally{b.disabled=false}
}
function saved(){page.innerHTML=heading('FAVOURITES','我的收藏')+'<div class="grid">'+S.saved.map((s,i)=>'<div class="panel">'+(C.recipes[s.id]?card(C.recipes[s.id]):'<small>'+(s.id.startsWith('custom-')?'自訂食譜':'AI 生成')+' · 尚未人工審核</small><p class="pre">'+esc(s.body)+'</p><p class="warn">'+esc(s.note)+' '+esc(s.allergy)+'</p>'+btn('試做評分','rate',s.id))+'<p>'+btn('移除收藏','unsave',i)+'</p></div>').join('')+'</div>'+(S.saved.length?'':'尚無收藏。')+'<h2>試做紀錄</h2>'+S.ratings.map(r=>'<p>'+esc(r.title)+' · 口味 '+esc(r.t)+' · 創意 '+esc(r.c)+' · 難度 '+esc(r.d)+'　'+esc(r.note)+'</p>').join('')}
function shop(){page.innerHTML=heading('SHOPPING','購物清單')+'<form class="row" id="shopping"><input id="need" class="grow" required placeholder="新增品項及份量"><button>加入</button></form>'+S.shop.map((s,i)=>'<div class="row spread listrow"><label><input type="checkbox" data-shop="'+i+'" '+(s.done?'checked':'')+'>'+esc(s.text)+'</label>'+btn('刪除','drop',i)+'</div>').join('')+'<p>'+btn('清除已購買','bought')+'</p>'
 $('#shopping').onsubmit=e=>{e.preventDefault();S.shop.push({text:$('#need').value,done:false});write();shop()}}

function chart(h,k){
 return '<svg class="chart" viewBox="0 0 460 185"><path d="M25 10V160H445" stroke="currentColor" fill="none"/>'+[k,'val_'+k].map((s,i)=>'<polyline fill="none" stroke="'+['#258969','#dd7941'][i]+'" stroke-width="3" points="'+h[s].map((y,j)=>[26+j*413/(h[s].length-1),160-y*145/Math.max(1,...h[k],...h['val_'+k])].join(',')).join(' ')+'"/>').join('')+'<text x="22" y="181" fill="currentColor">1</text><text x="340" y="181" fill="currentColor">'+h[k].length+' epochs</text></svg>'
}
function lab(){
 let h=C.history.softmax_adam
 page.innerHTML=heading('FIELD NOTES','系統與實驗紀錄')+'<div class="panel"><h3>從資料到料理</h3><p>HowToCook → 繁體化與份量校對 → 人工審核 → 100 道唯讀食譜 → Flask API → 瀏覽器</p><p>冰箱 → 食材向量 → 全連接神經網路 → 65% 食材比對＋35% Sigmoid → 核對份量與飲食限制</p><p>訪客的冰箱、收藏與評分留在瀏覽器。開發者可在舊版 Gradio 實驗室檢視模型。</p></div><h2>菜名辨識訓練曲線</h2><p>Softmax Adam　綠色為訓練集，橘色為驗證集。模擬食材來自已知菜色。</p><div class="grid"><section class="panel">交叉熵損失<br>'+chart(h,'loss')+'</section><section class="panel">正確率<br>'+chart(h,'categorical_accuracy')+'</section></div><h2>模擬冰箱的前三名推薦</h2><p>2,400 組中有 1,575 組至少備齊一道菜。這些組合的平均 Recall@3 為食材比對 97.95%、混合推薦 93.92%。此測試未考慮實際重量與偏好。</p><h2>問答與風味設計</h2><p>檢索增強生成（RAG）先查菜名，模型依問題挑選原文段落，網站顯示出處、完整份量與安全條件。無可用模型時改用關鍵字。</p><p>創意料理從 22 種食材與 7 項 GC-MS 揮發性成分探索搭配。配對網路為 22 個輸入 → 32 個 ReLU 神經元 → 22 類 Softmax。13 道測試菜、41 次遮蔽，前三名找回率 29.27%，低於熱門基準 36.59%，因此僅占 5%。</p><p>生成前排除禁用食材，生成後檢查用量、加熱提示與食材一致性。未通過者不顯示。這些檢查仍需人工試做與食安複核。</p><h2>本機與雲端</h2><p>舊版三道料理單次實測，Ollama Qwen3 4B 暖機後約 1.79 秒，Groq GPT-OSS 20B 約 5.23 秒。本機首次載入曾花費約 55 秒。不同設備與連線會影響結果。</p>'
}
function about(){page.innerHTML=heading('ABOUT','關於料理研究室')+'<p>本專案以家中已有的食材為起點，協助選菜、補購與跟著步驟料理。</p><h2>資料來源與授權</h2><p><a class="link" href="https://github.com/Anduin2017/HowToCook">HowToCook contributors</a>，The Unlicense。本站採用 V2.1 繁體中文改編版。插畫僅供辨識，不代表實際成品。正式食譜保留原作與食品安全參考連結。</p><p>已審核表示專案人工審閱，並非食品安全認證。AI 生成與自訂食譜須另行核對。風味研究的樣品與料理條件可能不同。</p><h2>離線使用</h2><p>第一次連線後重新整理一次，待資源儲存完成。離線可查食譜、基本比對、操作冰箱、計時、收藏及購物。使用瀏覽器的安裝或加入主畫面功能。清除網站資料前請先匯出 JSON。</p>'}
function render(){
 if(!C)return
 let [p,id]=location.hash.slice(1).split('/');route=p||'home'
 $('#nav').innerHTML=Object.entries(pages).map(([k,v])=>'<a class="'+(k===route?'on':'')+'" href="#'+k+'">'+v+'</a>').join('')
 $('#nav .on')?.scrollIntoView({inline:'nearest',block:'nearest'})
 const views={home,fridge,recommend,browse,ask,create,shop,saved,lab,about,dish}
 ;(Object.hasOwn(views,route)?views[route]:home)(id);window.scrollTo(0,0)
}
function save(x){if(!S.saved.some(s=>s.id===x.id))S.saved.unshift(x);write();toast('已加入收藏')}
document.onchange=e=>{
 const t=e.target
 if(t.id==='engine'){mode=t.value;$('#secret').hidden=mode!=='personal';if(mode!=='personal'){key='';$('#key').value=''}}
 if(t.dataset.shop!==undefined){S.shop[+t.dataset.shop].done=t.checked;write()}
 if(t.closest('#opt,#must,#ban')&&t.checked)all('#opt input,#must input,#ban input').filter(i=>i!==t&&i.value===t.value).forEach(i=>i.checked=false)
}
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-a]');if(!b)return
 const v=b.dataset.v,n=+v,r=C.recipes[v]
 switch(b.dataset.a){
 case 'close':dialog.close();break
 case 'forget':key='';$('#key').placeholder='貼上個人 Groq 金鑰';$('#key').value='';toast('已清除記憶體中的金鑰');break
 case 'apply':S.avoid=selected('prefs');S.theme=$('#theme').value;generated=[];write();theme();dialog.close();render();break
 case 'export':{let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(S)],{type:'application/json'}));a.download='recipe-lab-'+day()+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);break}
 case 'edit':{let x=S.fridge[n];$('#name').value=x.name;$('#name').oninput();$('#amount').value=x.amount;$('#date').value=x.date;$('#unit').value=x.unit;$('#amount').focus();break}
 case 'remove':S.fridge.splice(n,1);write();fridge();break
 case 'rank':rank();break
 case 'adapt':seed=[...new Set((r?names(r):active().map(i=>i.name)).map(x=>C.alias[x]||x).filter(x=>C.foods.includes(x)))];generated=[];if(route==='create')create();else location.hash='create';break
 case 'ask':answerId=v;if(route==='ask')ask();else location.hash='ask';break
 case 'custom':popup('<h2>自訂食譜</h2><p>修改僅儲存到本機收藏。變更後需自行核對份量、過敏原與食品安全。</p><textarea style="width:100%" rows="10" id="own">'+esc([r.title,...r.ingredients.map(x=>x.raw_line),r.conditions,...r.steps].join('\n'))+'</textarea>'+btn('另存至收藏','saveown',v));break
 case 'saveown':if($('#own').value.trim()){save({id:'custom-'+Date.now(),body:$('#own').value,note:'原食譜提醒僅供參考。'+r.safety,allergy:'修改後須重查過敏原。'});dialog.close()}break
 case 'save':save({id:v});break
 case 'keep':{const x=generated[n];save({id:x.key,body:x.body,note:x.note,allergy:x.allergy});break}
 case 'unsave':S.saved.splice(n,1);write();saved();break
 case 'missing':case 'buy':{
 let m=results.find(x=>x.id===v),count=0
 for(let i of r.ingredients){
 if(i.optional||b.dataset.a==='missing'&&![...m.missing,...(m.short||[])].includes(i.name))continue
 let text=r.title+' ／ '+(m?.checks?.find(t=>t.startsWith(i.name+'至少缺'))||i.raw_line)
 if(!S.shop.some(x=>x.text===text)){S.shop.push({text,done:false});count++}}
 write();toast('新增 '+count+' 筆購物項目');break}
 case 'drop':S.shop.splice(n,1);write();shop();break
 case 'bought':S.shop=S.shop.filter(x=>!x.done);write();shop();break
 case 'cook':cook();break
 case 'prev':at--;step();break
 case 'next':at++;step();break
 case 'zoom':$('#step').style.fontSize=$('#step').style.fontSize?'':'2em';break
 case 'timer':{let sec=Math.round(+$('#minutes').value*60);if(!(sec>0&&sec<=86400))return;deadline=Date.now()+sec*1000;clearInterval(timer);timer=setInterval(()=>{let left=Math.max(0,Math.ceil((deadline-Date.now())/1000));$('#clock').textContent=left?Math.floor(left/60)+':'+String(left%60).padStart(2,'0'):'時間到！';if(!left)clearInterval(timer)},250);break}
 case 'stop':clearInterval(timer);$('#clock').textContent='';break
 case 'generate':generate(b);break
 case 'rate':popup('<h2>試做評分</h2>'+['口味','創意','難度'].map(t=>'<label>'+t+'<select class="score">'+opts([1,2,3,4,5],3)+'</select></label>').join(' ')+'<p><textarea id="note" placeholder="試做心得"></textarea></p>'+btn('儲存評分','rated',v));break
 case 'rated':{const [t,c,d]=all('.score').map(e=>+e.value);S.ratings.unshift({id:v,title:generated.find(x=>x.key===v)?.name||S.saved.find(x=>x.id===v)?.body.split('｜')[0],t,c,d,note:$('#note').value});write();dialog.close();toast('已儲存評分');if(route==='saved')saved();break}
 }
})
window.onhashchange=render
async function init(){
 const open=indexedDB.open('RecipeLab',1);open.onupgradeneeded=()=>open.result.createObjectStore('state')
 db=await new Promise((resolve,reject)=>{open.onsuccess=()=>resolve(open.result);open.onerror=reject})
 const get=db.transaction('state').objectStore('state').get('guest')
 await new Promise(res=>{get.onsuccess=()=>{if(get.result)Object.assign(S,get.result);res()}})
 theme()
 C=await (await fetch('/api/catalog')).json();R=Object.values(C.recipes);render()
 if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>toast('離線快取未啟用'))
}
init().catch(err=>{console.error(err);page.textContent='載入失敗，請確認網路與瀏覽器儲存權限後重新整理。'})

