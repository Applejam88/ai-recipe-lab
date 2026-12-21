"""推薦邏輯不依賴網頁框架，Gradio 及 Flask 都能共用。"""
from kitchen import *
from functools import lru_cache
from collections import defaultdict
from decimal import Decimal

@lru_cache(None)
def load(kind):
    enc=read(OUT/'encoding.json')
    if (enc['sha256'],enc['ingredients'],enc['titles'],enc['roles'])!=(fingerprint,names,titles,groups):
        raise ValueError('資料有變動，請重新訓練。')
    with np.load(OUT/(read(OUT/'selected.json')[kind]+'.npz')) as z:
        return [z[k] for k in z.files]
def neural(x,kind):
    weights=load(kind)
    for i in range(0,len(weights),2):
        x=x@weights[i]+weights[i+1]
        if i<len(weights)-2:x=np.maximum(0,x)
    if kind=='sigmoid':return 1/(1+np.exp(-np.clip(x,-80,80)))
    p=np.exp(x-x.max())
    return p/p.sum()

# 份量支援同單位相加，未知及跨單位不做猜測。輸入量為所選食材的可用總量。
units={n:sorted({x['unit'] for c in cards for x in c['ingredients'] if x['name']==n and x['unit']}) for n in names}
def inventory(selected,rows):
    have={canonical(n) for n in selected}
    if not have<=set(names):raise ValueError('請從食材清單選擇。')
    amounts={}
    for n,v,u in rows or []:
        if not n or v in (None,''):continue
        n=canonical(n)
        if n not in have:continue
        if n in amounts:raise ValueError('同一食材只填一列總量。')
        a=Decimal(str(v))
        if not a.is_finite() or a<0:raise ValueError('數量需為非負數。')
        if a==0:have.remove(n)
        elif not units[n]:continue
        elif u in units[n]:amounts[n]=(a,u)
        else:raise ValueError(n+' 請使用 '+ ' / '.join(units[n]))
    return have,amounts
def compare(c,amounts):
    sums=defaultdict(Decimal); highs=defaultdict(Decimal);unknown=set()
    for m in c['ingredients']:
        n=m['name']
        if n not in amounts or m['optional']:continue
        if m['amount_min'] is None or (amounts[n][1]!=m['unit'] and not (n=='雞蛋' and {amounts[n][1],m['unit']}=={'枚','個'})):
            unknown.add(n);continue
        sums[n]+=Decimal(str(m['amount_min']))
        highs[n]+=Decimal(str(m['amount_max'] if m['amount_max'] is not None else m['amount_min']))
    result=[];low=[]
    for n in sorted(set(sums)|unknown):
        a,u=amounts[n]
        if a<sums[n]:
            low.append(n)
            result.append(f'{n}至少缺 {sums[n]-a:g} {u}')
        elif n in unknown:result.append(n+' 有未定量或不同單位，請核對')
        elif a<highs[n]:result.append(n+' 只達用量下限')
        else:result.append(n+' 達基本用量')
    return low,result

def recommend_recipe(items,rows=None,k=3,mode='混合推薦',policy='原始排序'):
    have,amounts=inventory(items,rows)
    if not have:return [],[]
    x=encode(have)
    match_score,ok=match(x)
    ai=neural(x,'softmax' if mode=='Softmax' else 'sigmoid')
    rank={'混合推薦':.65*match_score+.35*ai,'食材比對':match_score,'Softmax':ai,'Sigmoid':ai}[mode]
    main=[];buy=[]
    for i in np.argsort(-rank,kind='stable'):
        c=cards[i];group=groups[i]
        core={n for n in group if group[n]=='核心'}
        need={n for n in group if group[n]!='可選'}
        missing=sorted(need-have)
        low,checks=compare(c,amounts)
        absent=sorted((core-have)|(core&set(low)))
        # 食材越少符合門檻的菜色越少，不用無關料理湊滿前三名。
        if not (have & (need-set(pantry))):continue
        record=dict(title=c['title'],score=float(rank[i]),model=float(ai[i]),
                    coverage=len(need&have)/len(need),owned=sorted(need&have),
                    ready=not missing and not low,short=low,missing=missing,core=absent,checks=checks,serving=c['serving'],
                    allergens=c['allergens'],reason=('請補核心食材或用量' if absent else '核心齊備，仍需核對缺料與用量' if missing or low else '具備全部必要食材，請核對用量'))
        (buy if absent else main).append(record)
    if policy=='備齊優先':
        main.sort(key=lambda r:not r['ready'])
    elif policy=='只看備齊':
        main=[r for r in main if r['ready']]
    return main[:int(k)],buy[:int(k)]

def lookup(title):
    if title not in titles:return '請選擇料理。'
    c=cards[titles.index(title)]
    extra=(DATA/'HTC0127_advanced.md').read_text(encoding='utf8') if c['recipe_id']=='HTC0127' else ''
    return '\n\n'.join(['## '+title,c['serving'],'### 食材與份量',
        '\n'.join('- '+('（可選）' if x['optional'] else '')+x['raw_line'] for x in c['ingredients']),
        c['conditions'],'### 烹調注意事項',c['safety'], '可能過敏原　'+'、'.join(c['allergens']),
        '### 製作步驟','\n\n'.join(f'{i}. {s}' for i,s in enumerate(c['steps'],1)),
        extra,'[HowToCook 原文]('+c['sources'][0]['source_url']+') · Unlicense · 繁體中文改編'])

