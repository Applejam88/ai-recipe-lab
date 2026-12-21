import sys,os,sqlite3,json,time,threading,urllib.request,collections,re,math
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'.review_deps'))
from flask import Flask,request,jsonify,send_from_directory
import creative as cr, recommend as rec, dish_bot as bot
from kitchen import cards,DATA,OUT,read
app=Flask(__name__)
app.config['MAX_CONTENT_LENGTH']=48000
cloud=bool(os.getenv('RENDER'))
with sqlite3.connect((DATA/'recipes.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True) as db:
    stored={i:json.loads(body) for i,body in db.execute('select recipe_id,content from recommended')}
    category={i:(n,c) for i,n,c in db.execute('select recipe_id,title,category from recommended')}
assert all(stored[r['recipe_id']]==r for r in cards)
assert len(category)==len(cards)==100 and all(category[c['recipe_id']][0]==c['title'] for c in cards)
recipes={r['recipe_id']:dict(stored[r['recipe_id']],category=category[r['recipe_id']][1],groups=rec.groups[i]) for i,r in enumerate(cards)}
lookup={r['title']:r for r in recipes.values()}
rules={'牛肉':'牛|肥牛','豬肉':'豬|肉末|火腿|臘腸|午餐肉|大排|排骨|肋排|培根|熱狗','海鮮':'蝦|蟹|魚|鱔|蠔|海鮮|甲殼|軟體動物|鮮貝','蛋類':'蛋','乳類':'乳|奶|起司|優格|酪梨奶|酥油','堅果':'堅果|腰果|杏仁|板栗','花生':'花生','大豆':'豆|醬油|生抽|老抽|豉','麩質':'麩質|麵|小麥|吐司|餅乾|啤酒','芝麻':'芝麻|香油'}
rules['蛋奶素']='雞肉|雞腿|雞翅|雞全翅|雞精|雞粉|雞湯|肉|鴨肉|吉利丁|'+ '|'.join(rules[n] for n in ('牛肉','豬肉','海鮮'))
rules['全素']=rules['蛋奶素']+'|蛋|蜂蜜|'+rules['乳類']
def conflicts(text):
    return [n for n,p in rules.items() if re.search(p,text.replace('牛奶','鮮奶').replace('雞蛋','蛋').replace('蛋白質',''))]
for r in recipes.values():
    r['avoid']=conflicts(' '.join([*r['groups'],*r['allergens'],r['conditions'],*(i['raw_line'] for i in r['ingredients'])]))
    if r['recipe_id']=='HTC0127':r['extra']=(DATA/'HTC0127_advanced.md').read_text(encoding='utf8')
catalog=dict(recipes=recipes,units=rec.units,foods=cr.foods,alias=cr.alias,styles=cr.styles,modes=cr.modes,avoid=list(rules),flags={n:conflicts(n) for n in rec.names},cloud=cloud,history=read(OUT/'history.json'),pair=read(ROOT/'pair_report.json'),evidence=cr.rows,compounds=cr.compounds,sources=cr.sources,taste=cr.profiles)
@app.get('/api/catalog')
def catalog_view():return jsonify(catalog)
@app.get('/')
def index():return app.send_static_file('index.html')
@app.get('/sw.js')
def sw():return app.send_static_file('sw.js')
@app.after_request
def protect(r):
    r.headers['Content-Security-Policy']="default-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' https://api.groq.com; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
    r.headers['X-Content-Type-Options']='nosniff'
    if request.method=='POST':r.headers['Cache-Control']='no-store'
    return r
lock=threading.Lock()
hits=collections.deque()
def quota(ip,now):
    with lock:
        while hits and hits[0][0]<now-3600:hits.popleft()
        if len(hits)>=int(os.getenv('GLOBAL_HOURLY','60')) or sum(i==ip for t,i in hits)>=int(os.getenv('IP_HOURLY','8')):return False
        hits.append((now,ip))
        return True
def ask(d,msg,spec):
    engine=d.get('engine','auto')
    if engine=='rules':return None,'離線規則'
    payload=dict(model=cr.CLOUD,messages=[dict(role='user',content=msg+'。僅回傳符合以下規格的 JSON '+json.dumps(spec,ensure_ascii=False))],response_format={'type':'json_object'},temperature=.2,max_completion_tokens=2048)
    if cr.CLOUD.startswith('openai/gpt-oss-'):payload['reasoning_effort']='low'
    if engine=='personal':
        if 'reply' not in d:return None,payload
        return d['reply'],'個人 Groq' if d['reply'] else '個人連線未完成，使用規則'
    remote=cloud or engine=='groq'
    headers={'Content-Type':'application/json','User-Agent':'RecipeLab/4.0'}
    if remote:
        key=os.getenv('GROQ_API_KEY','').strip()
        if not key:return None,'未設定共用金鑰，使用規則'
        ip=request.remote_addr
        if cloud:ip=request.access_route[-1] if request.access_route else ip
        if not quota(ip,time.monotonic()):return None,'共用請求達上限，使用規則'
        headers['Authorization']='Bearer '+key
        url='https://api.groq.com/openai/v1/chat/completions'
    else:
        url='http://127.0.0.1:11434/api/chat'
        payload=dict(model=cr.LOCAL,think=False,stream=False,format=spec,messages=[dict(role='user',content=msg)],options=dict(num_ctx=4096,num_predict=700,temperature=.2))
    try:
        req=urllib.request.Request(url,json.dumps(payload).encode(),headers)
        with urllib.request.urlopen(req,timeout=26 if remote else 90) as res:b=json.load(res)
        result=json.loads((b['choices'][0] if remote else b)['message']['content'])
        if not isinstance(result,dict) or not result:raise ValueError
        return result,payload['model']
    except Exception:return None,'模型暫時無法使用，已切換規則'
def obj(fields):return dict(type='object',required=list(fields),properties=fields,additionalProperties=False)
def answer(d,avoid):
    q=d['q'][:100].strip()
    exact=next((n for n in sorted(lookup,key=len,reverse=True) if n in q),None)
    _,state,opts=bot.answer(q)
    r=lookup.get(exact or (state[0] if state else None)) or recipes.get(d.get('id'))
    if not r:return dict(options=[n for n in (opts or list(lookup)) if not set(lookup[n]['avoid'])&avoid][:5])
    if set(r['avoid'])&avoid:raise ValueError('這道菜與排除設定衝突，請換一道。')
    lines=[r['serving']+' '+'、'.join(i['raw_line'] for i in r['ingredients'])+' '+r['conditions'],r['safety']+' 可能過敏原 '+ '、'.join(r['allergens'])]+[f'第{i+1}段　{s}' for i,s in enumerate(r['steps'])]
    spec=obj(dict(ids=dict(type='array',items=dict(type='integer',minimum=0,maximum=len(lines)-1),minItems=1,maxItems=4)))
    data,label=ask(d,'依問題選出最相關的原文索引，0 為用量、1 為食安、2 起為步驟，按料理順序。只回覆 JSON {"ids":[0]}。問題 '+q+'。'+r['title']+json.dumps(dict(enumerate(lines)),ensure_ascii=False)[:2900],spec)
    if isinstance(label,dict):return dict(payload=label)
    ids=data.get('ids') if isinstance(data,dict) else None
    if not isinstance(ids,list) or not 1<=len(ids)<=4 or not all(type(x)==int and 0<=x<len(lines) for x in ids):
        if data:label='輸出格式不符，採原文'
        ids={'份量':[0],'食安':[1],'步驟':[2]}.get(bot.topic(q),[0,2])
    return dict(id=r['recipe_id'],label=label,text='\n'.join(lines[i] for i in sorted(set(ids)))[:500])
def create(d,avoid):
    blocked={n for n in cr.foods if set(conflicts(n))&avoid}
    must,opt,ban=d['must'],d['opt'],d['ban']
    if set(must)&blocked:raise ValueError('必用食材和飲食偏好衝突。')
    opt=sorted(set(opt)-blocked)
    ban=sorted(set(ban)|blocked)
    k=d['k']
    if k not in (1,3,5):raise ValueError('請選擇 1、3 或 5 道')
    pool=cr.select(cr.candidates(must,opt,ban,d['mode'],d['style'],d['level']),k)
    if not pool:raise ValueError('組合不足，請增加可用食材，或改用自由組合。')
    spec=cr.schema(pool)
    info=[]
    for i,a in enumerate(pool,1):
        f=spec['properties']['dish'+str(i)]
        f['properties']['finish']=dict(type='string',enum=['保留口感','柔滑濃香','慢炒提香'])
        f['required'].append('finish')
        ref=cards[a['ref']]
        info.append([a['ns'],a['method'],a['style'],ref['title'],next((s[:60] for s in ref['steps'] if a['method'] in s),''),[cr.profiles[n] for n in a['ns']]])
    raw,label=ask(d,'替每道設計不同菜名、主次配對、切法與收尾技法。只回覆 JSON。參考 '+json.dumps(info,ensure_ascii=False)+cr.safe,spec)
    if isinstance(label,dict):return dict(payload=label)
    out=[]
    for i,a in enumerate(pool,1):
        n='dish'+str(i)
        proposal=raw.get(n) if isinstance(raw,dict) else None
        fields=spec['properties'][n]['properties']
        if isinstance(proposal,dict) and all(proposal.get(x) in fields[x]['enum'] for x in fields):
            main,accent=proposal['pair'].split('+')
            a['idea']=dict(main=main,accent=accent,**{key:proposal[key] for key in ['prefix','texture','finish']})
        elif raw is not None:label='部分模型輸出不符，改用規則'
        a['sequence']=i
        item=cr.compose(a)
        if cr.audit(item,must,opt,ban) and not any(x['name']==item['name'] for x in out):
            item['origin']=cards[a['ref']]['title']
            out.append(item)
    if not out:raise ValueError('本次無通過規則檢查的料理。')
    return dict(items=out,label=label)
@app.post('/api/<task>')
def api(task):
    d=request.get_json()
    if not isinstance(d,dict):return jsonify(error='請檢查資料格式'),400
    try:
        avoid=set(d.get('avoid',[]))
        if task=='ask':return jsonify(answer(d,avoid))
        if task=='create':return jsonify(create(d,avoid))
        if task=='recommend':
            rows=d['rows']
            main,buy=rec.recommend_recipe([r[0] for r in rows],rows,100,d['mode'])
            soon=set(d['soon'])
            results=[dict(x,id=lookup[x['title']]['recipe_id'],urgent=sorted(soon&set(x['owned']))) for x in main+buy if not set(lookup[x['title']]['avoid'])&avoid]
            results.sort(key=lambda x:(bool(x['core']),not x['ready'],-x['score']-.12*bool(x['urgent'])))
            return jsonify(items=results[:12])
    except (ValueError,KeyError,TypeError,IndexError,ArithmeticError,AttributeError) as e:
        return jsonify(error=str(e) if type(e)==ValueError else '請檢查輸入。'),400
    return jsonify(error='無此功能'),404
if __name__=='__main__':
    from werkzeug.serving import make_server
    import socket,webbrowser
    with socket.socket() as sock:
        try:sock.bind(('127.0.0.1',5088));port=5088
        except OSError:port=0
    server=make_server('127.0.0.1',port,app,threaded=True)
    url=f'http://127.0.0.1:{server.server_port}/'
    print(url,flush=True)
    if '--browser' in sys.argv:webbrowser.open(url)
    server.serve_forever()
