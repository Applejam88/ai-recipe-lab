from catalog import *
from itertools import combinations
from collections import Counter
import random,os,urllib.request,hashlib
net=np.load(HERE/'pair.npz')
assert net['source'].item()==fingerprint and net['foods'].tolist()==foods
W,b,V,c=[net['arr_'+str(i)] for i in range(4)]
co=X.T@X
proteins=set(foods[:4])
aroma=set(foods[17:])
allowed=set(foods)
basics={'食用油','食鹽','水'}
styles=['自動搭配','台式家常','西式','台西融合']
modes=['自由組合','改編既有食譜']
def similarity(a,b):
    return len(a&b)/max(1,len(a|b))
def reference(r):
    names={canon(i['name']) for i in r['ingredients']}-basics
    grams={canon(i['name']):i['amount_min'] for i in r['ingredients'] if i['unit']=='g' and i['amount_min']}
    return names,grams,''.join(r['steps'])+r['title']
refs=list(map(reference,cards))
def nearest(s,qty,method):
    best=(-1,None,None)
    for j,(a,q,t) in enumerate(refs):
        overlap=similarity(a,s)
        keys=(q.keys()&qty.keys())-{'牛奶','檸檬'}
        ratio=None
        if len(keys)>=2:
            x=sum(q[n] for n in keys)
            y=sum(qty[n] for n in keys)
            ratio=sum(min(q[n]/x,qty[n]/y) for n in keys)
        same=int(method in t)
        sim=(.65*overlap+.15*same+.2*(ratio or 0))/(1 if ratio!=None else .8)
        if sim>best[0]:best=sim,j,[round(overlap,3),None if ratio==None else round(ratio,3),same]
    return best
def features(ns):
    pairs=list(combinations(ns,2))
    chemistry=np.mean([similarity(tags[a],tags[d]) for a,d in pairs])
    contrasts=['甜酸','酸厚','鮮甜','辛厚','淡鮮','淡辛','酸鮮','甜辛','鮮辛']
    good=[a+'＋'+d for a,d in pairs if any((u in profiles[a] and v in profiles[d]) or (v in profiles[a] and u in profiles[d]) for u,v in contrasts)]
    ids=[foods.index(n) for n in ns]
    freq=np.mean([co[i,j]/max(1,(co[i,i]*co[j,j])**.5) for i,j in combinations(ids,2)])
    x=np.eye(len(foods),dtype='float32')[ids]
    logits=np.maximum((x.sum(0)-x)@W+b,0)@V+c
    p=np.exp(logits-logits.max(1,keepdims=True))
    p/=p.sum(1,keepdims=True)
    neural=np.mean([min(1,len(foods)*p[i,j]) if net['support'][j] else 0 for i,j in enumerate(ids)])
    return [round(100*float(z)) for z in (chemistry,len(good)/len(pairs),freq,neural)],good
def check(ns):
    s=set(ns)
    if not 2<=len(s)<=6 or not s<=allowed:return False
    if len(s&proteins)>1 or len(s&aroma)>2 or not s&set(foods[:15]):return False
    if '牛奶' in s and s&{'檸檬','番茄'}:return False
    return True
def methods(s):
    if '牛奶' in s:return ['煮','燴']
    return ['炒','燴','煮']+(['蒸'] if '雞蛋' in s and '米飯' not in s else [])
def candidates(must,opt,ban,mode,style,level):
    m,o,z=map(set,(must,opt,ban))
    if not (m|o|z)<=allowed or (m&o)|(m&z)|(o&z):raise ValueError('每種食材只能勾一區，請取消重複勾選。')
    if len(m)>6 or len(m|o)<2:raise ValueError('至少勾兩種食材，必用最多六種。')
    if mode not in modes or style not in styles or level not in range(1,6):raise ValueError('請確認模式和創意程度。')
    options=sorted(o)
    sets=set()
    rng=random.Random(421)
    for n in range(max(0,2-len(m)),min(len(o),max(0,5-len(m)))+1):
        import math
        choices=combinations(options,n) if math.comb(len(o),n)<=55 else (rng.sample(options,n) for _ in range(70))
        for comb in choices:
            s=m|set(comb)
            if check(s):sets.add(tuple(x for x in foods if x in s))
    if check(m):sets.add(tuple(x for x in foods if x in m))
    weights=[15,20,30-5*level,5,25,5+5*level]
    pool=[]
    for ns in sorted(sets):
        s=set(ns)
        base,good=features(ns)
        for method in methods(s):
            qty={n:amount[n] for n in ns}
            if method=='蒸':qty['雞蛋']=200
            if '米飯' in s and method!='炒':qty['米飯']=200
            if sum(qty.values())>820:continue
            sim,j,parts=nearest(s,qty,method)
            if sim>=.93 or any(s==r[0] and method in r[2] for r in refs):continue
            if mode==modes[1]:
                matches=sorted((len(s&refs[k][0]),int(method in refs[k][2]),similarity(s,refs[k][0]),k) for k in range(len(cards)))
                count,matched,_,origin=matches[-1]
                if count<2 or not matched:
                    matches=[r for r in matches if r[0]>=2 and r[1]]
                    if not matches:continue
                    origin=matches[-1][-1]
            else:origin=j
            ease=max(0,100-7*max(0,len(ns)-3)-10*bool(s&proteins)-10*(method=='蒸'))
            scores=base+[ease,round((1-sim)*100)]
            fit=sum(a*b for a,b in zip(weights,scores))/100
            pool.append(dict(ns=list(ns),qty=qty,method=method,ref=origin,closest=j,parts=parts,mode=mode,style=style,weights=weights,scores=scores,good=good,fit=round(fit,2)))
    return sorted(pool,key=lambda a:-a['fit'])
def select(pool,k):
    result=[]
    while pool and len(result)<k:
        def rank(x):
            return x['fit']-max([18*similarity(set(x['ns']),set(r['ns']))+10*(x['method']==r['method']) for r in result]+[0])
        pick=max(pool,key=rank)
        result.append(pick)
        pool=[x for x in pool if x['ns']!=pick['ns']] if any(x['ns']!=pick['ns'] for x in pool) and len(set(tuple(x['ns']) for x in pool))>=k-len(result)+1 else [x for x in pool if x!=pick]
    return result

safe='生熟刀具、砧板及餐盤分開，處理生食後洗手。用食品溫度計量最厚處，中心至少74°C。煮好即食，剩食兩小時內分裝冷藏，超時丟棄。'
prefix=['雙味','暖香','田園','家常','旬味','小館','一鍋','繽紛']
import time,urllib.error,http.client
LOCAL=os.getenv('OLLAMA_MODEL','qwen3:4b')
CLOUD=os.getenv('GROQ_MODEL','openai/gpt-oss-20b')
DEFAULT_BACKEND=os.getenv('CREATIVE_AI','groq' if os.getenv('RENDER') else 'ollama').lower()
def model_name(backend):
    return (os.getenv('CREATIVE_MODEL') if backend==DEFAULT_BACKEND else None) or (LOCAL if backend=='ollama' else CLOUD)

def schema(items):
    # 限制每道可選的食材配對，不允許模型自行加入新食材或改寫加熱指示。
    def obj(props):
        return dict(type='object',properties=props,required=list(props),additionalProperties=False)
    def choices(vals):
        return dict(type='string',enum=vals)
    return obj({'dish'+str(i):obj(dict(prefix=choices(prefix),
        pair=choices([x+'+'+y for x in a['ns'] for y in a['ns'] if x!=y]),
        texture=choices(['細切','粗切']))) for i,a in enumerate(items,1)})

def plan(items,backend=None):
    backend=backend or DEFAULT_BACKEND
    start=time.perf_counter()
    if backend not in ['ollama','groq']:return items,'本機配對模型與食譜規則'
    try:
        local=backend=='ollama'
        url='http://127.0.0.1:11434/api/chat' if local else 'https://api.groq.com/openai/v1/chat/completions'
        headers={'Content-Type':'application/json','User-Agent':'RecipeLab/3.0'}
        if not local:
            key=os.environ.get('GROQ_API_KEY','').strip()
            if not key:return items,'Groq 未設定 GROQ_API_KEY，已改用本機規則'
            headers['Authorization']='Bearer '+key
        context=[]
        for a in items:
            ref=cards[a['ref']]
            context.append(dict(可用食材=a['ns'],技法=a['method'],原菜=ref['title'],原菜技法摘錄=next((t[:70] for t in ref['steps'] if a['method'] in t),''),風味={n:[compounds[f][3] for f in sorted(tags[n])] for n in a['ns']},風格=a['style']))
        model=model_name(backend)
        spec=schema(items)
        msg='你是臺灣料理設計師。依序給每道料理選擇菜名前綴 prefix、主次食材 pair 及切法 texture。pair 格式為主料+配料，主料優先肉、蛋、主食，配料突出香氣。各道前綴盡量不同。請用繁體中文，只回覆 JSON。'+safe+json.dumps(context,ensure_ascii=False)
        if not local:msg+='必須符合以下 JSON schema '+json.dumps(spec,ensure_ascii=False)
        payload=dict(model=model,messages=[dict(role='user',content=msg)],stream=False)
        if local:
            payload.update(format=spec,options=dict(temperature=0.2,num_ctx=4096,num_predict=512),keep_alive='5m')
            if model.startswith('qwen3'):payload['think']=False
        else:
            payload.update(response_format={'type':'json_object'},temperature=0.2,max_completion_tokens=2048)
            if model.startswith('openai/gpt-oss-'):payload['reasoning_effort']='low'
        req=urllib.request.Request(url,json.dumps(payload,ensure_ascii=False).encode(),headers)
        with urllib.request.urlopen(req,timeout=90 if local else 25) as r:body=json.load(r)
        response=json.loads((body if local else body['choices'][0])['message']['content'])
        if not isinstance(response,dict) or set(response)!=set(spec['properties']):raise ValueError
        result=[]
        for i,a in enumerate(items,1):
            name='dish'+str(i)
            d=response[name]
            fields=spec['properties'][name]['properties']
            if not isinstance(d,dict) or set(d)!=set(fields) or any(d[f] not in fields[f]['enum'] for f in fields):raise ValueError
            main,accent=d['pair'].split('+')
            result.append(dict(a,idea=dict(main=main,accent=accent,prefix=d['prefix'],texture=d['texture'])))
        return result,f"{backend} · {model} · {time.perf_counter()-start:.1f} 秒 · 輔助命名、搭配與切法"
    except urllib.error.HTTPError as err:
        reason={403:'服務拒絕存取',404:'找不到指定模型或服務',429:'請求過多或超過額度',401:'金鑰未通過驗證'}.get(err.code,f'HTTP {err.code}')
    except (TimeoutError,):
        reason='回應逾時'
    except (OSError,http.client.HTTPException):
        reason='服務連線失敗'
    except (KeyError,ValueError,TypeError,IndexError):
        reason='輸出未通過格式或食材檢查'
    return items,f'{backend} · {reason}，已改用本機規則'
def allergens(s):
    return '、'.join(v for n,v in [('蝦','甲殼類'),('牛奶','乳類'),('雞蛋','蛋類')] if n in s) or '未命中蛋、乳、蝦，仍須核對油品及包裝'
def compose(a):
    ns=a['ns']
    s=set(ns)
    method=a['method']
    style=a['style']
    if style==styles[0]:style='西式' if s&{'牛奶','白蘑菇','馬鈴薯'} else '台式家常'
    d=a.get('idea',{})
    lead=d.get('main',ns[0])
    accent=d.get('accent',ns[-1])
    cut='細丁' if d.get('texture','細切')=='細切' else '小塊'
    head=d.get('prefix','') if a.get('sequence',1)==1 else ''
    if method=='蒸':name=head+''.join(n for n in ns if n!='雞蛋')+'蒸蛋'
    elif '米飯' in s:name=head+''.join(n for n in ns if n!='米飯')+{'炒':'炒飯','燴':'燴飯','煮':'湯飯'}[method]
    else:name=head+''.join(n for n in ns if n!=lead)+method+lead+('湯' if method=='煮' else '')
    if name in [r['title'] for r in cards]:name='雙味'+name
    qty=a['qty'].copy()
    qty.update(食用油=8,食鹽=2,水={'炒':30,'燴':130,'蒸':240,'煮':450}[method])
    if '牛奶' in s:qty['水']=max(30,qty['水']-120)
    unit=lambda n:'mL' if n in ['檸檬','水','牛奶','食用油'] else 'g'
    amounts='、'.join(n+{'檸檬':'汁','雞蛋':'液','蝦':'仁','米飯':'（現煮）','牛奶':'（殺菌）','玉米':'粒'}.get(n,'')+str(v)+unit(n) for n,v in qty.items())
    steps=['洗淨蔬果，根莖去皮，蔬菜切'+cut+'，蔥蒜切末（依食材清單）。'] if s&set(foods[6:16]+foods[17:]) else []
    if s&proteins:
        steps.append(('蝦仁' if '蝦' in s else ns[0]+'去骨切小丁')+'用半份油炒至中心至少74°C'+('、肉質不透明' if '蝦' in s else '')+'，換乾淨盤盛起。')
    veg=[n for n in ns if n in foods[6:16]+foods[18:]]
    fat='剩餘油' if s&proteins else '油'
    if veg:
        technique={'台式家常':'中火炒香後轉小火','西式':'小火慢炒至微金黃','台西融合':'先爆香，再壓碎一半熟蔬菜增加濃稠度'}[style]
        technique={'保留口感':'較嫩的蔬菜最後加入，保持形狀','柔滑濃香':'炒軟後取一半切碎再拌回鍋中','慢炒提香':'小火慢炒出香氣，避免焦黑'}.get(d.get('finish'),technique)
        steps.append('用'+fat+'炒'+'、'.join(veg)+'，硬的先下，切小加蓋至軟。'+technique+'，確認炒熟。')
    else:steps.append('取乾淨冷鍋，先加下步所需的水與鹽，再加'+fat+'。' if method!='蒸' else '用'+fat+'抹勻淺碗。')
    if method=='蒸':
        steps.append('水與鹽拌入蛋液，和炒熟材料放入淺碗。水滾後中火蒸約15分鐘，蛋完全凝固。')
    else:
        steps.append(('另取冷鍋，先加水與鹽，放入炒熟的蔬菜。' if veg else '')+('放回熟主料，' if s&proteins else '')+('加入現煮米飯，' if '米飯' in s else '')+{'炒':'中火翻炒至收汁','煮':'煮滾，轉小火煮5分鐘','燴':'小火燴煮至略收汁'}[method]+'。')
        if '牛奶' in s:steps.append('倒入殺菌牛奶，小火攪拌加熱。')
        if '雞蛋' in s:steps.append('淋入打散的蛋液，拌至完全凝固。')
    steps.append(('拌入檸檬汁，' if '檸檬' in s else '')+'確認整道中心至少74°C，未達則續熱，趁熱上桌。')
    intro=style+'風格，'+lead+'的'+profiles[lead]+'味搭配'+accent+'的'+profiles[accent]+'味。'
    body=name+'｜2 人份 · 約 '+str(15+3*len(ns)+15*(method=='蒸')+5*bool(s&proteins))+' 分鐘\n'+intro+'\n'+amounts+'\n'+'\n'.join(f'{i+1}. {t}' for i,t in enumerate(steps))
    note=safe+(' 現煮飯立即使用，本版不使用隔夜飯。' if '米飯' in s else '')
    return dict(a,name=name,body=body,amounts=qty,note=note,allergy=allergens(s),key=hashlib.sha256(body.encode()).hexdigest())
def audit(a,must,opt,ban):
    s=set(a['amounts'])-basics
    body=a['body']
    return (set(must)<=s<=set(must)|set(opt) and not s&set(ban) and check(s) and s==set(a['ns'])
            and all(n in body and 0<v<=500 for n,v in a['amounts'].items()) and len(body)<=500
            and '中心至少74°C' in body and ('雞蛋' not in s or '完全凝固' in body)
            and ('蝦' not in s or '不透明' in body) and (not s&proteins or body.count('74°C')>=2)
            and ('牛奶' not in s or '殺菌' in body) and a['allergy']==allergens(s)
            and a['name'] not in [r['title'] for r in cards] and a['scores'][-1]>=7)
def generate(must,opt,ban,mode,style,level,k,backend=None):
    if k not in (1,3,5):raise ValueError('請選擇 1、3 或 5 道。')
    pool=select(candidates(must,opt,ban,mode,style,int(level)),k)
    if not pool:raise ValueError('沒有符合條件的組合。請增加可用蔬菜、減少必用主菜，或切換自由組合。牛奶避免與酸味食材同煮。')
    plans,label=plan(pool,backend)
    out=[]
    for a in plans:
        item=compose(a)
        if any(r['name']==item['name'] for r in out):
            extra=next((n for n in item['ns'] if n not in item['name']),None)
            if extra:
                item['body']=extra+item['body']
                item['name']=extra+item['name']
                item['key']=hashlib.sha256(item['body'].encode()).hexdigest()
        if audit(item,must,opt,ban) and all(r['name']!=item['name'] for r in out):out.append(item)
    return out,label

