"""食材編碼、模擬樣本與五類食材權重。可在 Spyder 以 # %% 分段執行。"""
# %%
from pathlib import Path
import os,sys,json,hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
runtime=ROOT/'.ai_runtime'
if runtime.exists():sys.path.insert(0,str(runtime))
os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL','2')
os.environ['GRADIO_ANALYTICS_ENABLED']='False'
import numpy as np
DATA=HERE/'data'
OUT=HERE/'outputs'
def read(p):return json.loads(p.read_text(encoding='utf8'))
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
cards=read(DATA/'recommended.json')
names=[x['name'] for x in read(DATA/'dataset.json')['ingredients']]
titles=[r['title'] for r in cards]
fingerprint=hashlib.sha256((DATA/'recommended.json').read_bytes()).hexdigest()
# 每一道菜都有自己的核心食材和主要配料。其餘依可選、常備、輔助來分。
rules="""11 活蝦|洋蔥 薑
36 麵粉|生菜 雞蛋 火腿 起司片
73 低筋麵粉 熟蛋黃|玉米澱粉 奶油
74 紅柚果肉 雞蛋|麵粉
77 低筋麵粉 泡打粉|無鹽奶油 雞蛋 鮮奶油
79 原味優格 吉利丁片|鮮奶油
139 牛腩 白蘿蔔|柱侯醬 紅腐乳
150 牛肉|豆芽 豆瓣醬 乾辣椒粉
163 雞全翅|甜椒粉 生抽
172 豬蹄|冰糖 八角
180 帶皮五花肉 紅腐乳|腐乳汁
193 大陸妹 鯪魚罐頭|大蒜
228 白蘑菇 奶油|牛奶 鮮奶油 麵粉
230 雞肉 山藥 小南瓜|板栗 紅棗
238 白蘿蔔|白胡椒粉
250 黃瓜 皮蛋|大蒜
252 豌豆澱粉|花生碎 辣椒粉
256 米飯 可樂|雞蛋
257 生米 鹹肉|青菜
260 義大利麵 肉末|義大利麵醬 洋蔥
269 火腿 生米|沙拉醬
270 涼粉|豆瓣醬 十三香
284 雞肉 米飯|麗滋餅乾 雞蛋 醬油
304 韭菜 麵粉|蝦仁 雞蛋
324 蓮藕|小米椒 大蔥
332 雞蛋|香醋 生抽
334 花菜|大蒜
335 南瓜|
344 番茄|白砂糖
356 青花菜|大蒜
1 肉蟹 咖哩塊|椰漿 雞蛋
2 鱔絲|大蒜 豬油
10 鱸魚|蒸魚豉油
16 肉蟹|馬鈴薯 年糕
20 海蝦 蒜蓉醬|
21 大蝦 無鹽奶油|大蒜
23 螃蟹|豆瓣醬
28 鮮蝦 奶油|黑胡椒粒
38 玉米|
43 牛奶 燕麥|雞蛋
48 雞蛋|水
53 雞蛋 吐司|培根 蛋黃醬
75 紅蘿蔔 全脂牛奶|酥油 腰果
85 冬瓜 冰糖|
93 茶粉|煉乳 牛奶
95 酪梨 原味優格|牛奶 蜂蜜
109 冬瓜 豬肉末|澱粉
114 雞翅 可樂|生抽
115 帶皮五花肉 米飯|紅蔥頭
117 肥牛捲 咖哩塊|馬鈴薯 牛奶
122 雞腿 新奧爾良烤翅調料|豉油調味汁
123 通心粉 起司 培根|牛奶
125 雞腿 薑 青蔥|鹽焗雞粉
127 雞腿 熟花生|大蔥 乾辣椒
146 牛腩 柱侯醬|南腐乳
149 大排|椒鹽粉 麵粉
154 鱖魚|大蔥
155 五花肉|冰糖 八角
168 雞翅中|中筋麵粉 甜椒粉
169 五花肉 蒸肉米粉|馬鈴薯
175 雞翅|冰糖 老抽
184 荷蘭豆 臘腸|
186 雞腿 大蔥|青蔥
189 紅薯粉絲 豬肉末|郫縣豆瓣醬
192 牛腩 番茄|
194 肋排 陽江豆豉|大蒜
201 青椒 馬鈴薯 豬肉|
209 茄子|肉末 豆瓣醬
210 內酯豆腐 鹹鴨蛋|五花肉
212 雞腿肉 奶油|鮮奶油 腰果 番茄
214 黃瓜 豬肉|大蒜
231 排骨 山藥 玉米|紅蘿蔔
232 排骨 苦瓜|蝦皮
235 排骨 玉米|紅蘿蔔
241 乾紫菜 雞蛋|
246 番茄 雞蛋|香油
262 米飯 雞蛋|冷凍去頭去皮基圍蝦 午餐肉罐頭 青豆
271 年糕|青蔥
273 泡麵|雞蛋
276 掛麵 肉末|甜麵醬 豆瓣醬
280 雞腿 米飯|蜂蜜 生抽
282 米飯 豬油|生抽
289 麵條 老干媽|
290 米飯 雞蛋 肉末|
292 乾麵條 青蔥|生抽
297 掛麵 番茄 雞蛋|
312 大白菜嫩葉 芝麻醬|陳醋
318 黃瓜|醋 大蒜
320 馬鈴薯 花菜|印度綜合香料粉
323 日本豆腐|青椒
333 洋蔥 雞蛋|
339 青菜|大蒜
342 菜心|蠔油
352 菠菜 雞蛋|
355 空心菜 大蒜|
360 生菜 蠔油|
363 櫛瓜 雞蛋|
365 馬鈴薯|乾辣椒 陳醋
370 韭菜 雞蛋|
374 雞蛋|香油 生抽"""
config={}
for line in rules.splitlines():
    left,right=line.split('|')
    code,*core=left.split()
    config['HTC%04d'%int(code)]=(set(core),set(right.split()))
pantry='水 食鹽 食用油 糖 白砂糖 醬油 生抽 老抽 料理酒 醋 胡椒粉 白胡椒粉'.split()
roles=['核心','主要','輔助','基本調味','可選']
# 每列為一道料理，每欄為一種食材；0 代表食譜不需要。
W=np.zeros((len(cards),len(names)),dtype='float32')
groups=[]
for i,r in enumerate(cards):
    core,main=config[r['recipe_id']]
    allnames={x['name'] for x in r['ingredients']}
    assert (core|main)<=allnames,(r["title"],(core|main)-allnames)
    group={}
    for n in sorted(allnames):
        opt=all(x['optional'] for x in r['ingredients'] if x['name']==n)
        assert not (opt and n in core),n
        k=4 if opt else 0 if n in core else 1 if n in main else 3 if n in pantry else 2
        group[n]=roles[k]
        W[i,names.index(n)]=[6,3,1.5,0.6,0.25][k]
    groups.append(group)
core_mask=(W==6).astype('float32')
aliases={x['alias']:names[x['ingredient_id']-1] for x in read(DATA/'dataset.json')['ingredient_aliases']}
def canonical(n):return aliases.get(n.strip(),n.strip())
def encode(items):
    """一筆輸入只有 0 和 1，無須像像素再除以 255。"""
    items={canonical(n) for n in items}
    return np.array([float(x in items) for x in names],dtype='float32')
def match(x):
    """加權符合率。核心齊備是展示主推薦的必要條件。"""
    return x@W.T/W.sum(1),x@core_mask.T==core_mask.sum(1)

# %%

def samples(seed=42):
    """每道 300 組，按完整 multi-hot 去重。額外食材取自該配方以外。"""
    rng=np.random.default_rng(seed)
    seen=set()
    result=[[],[],[]]
    for i in range(len(cards)):
        w=W[i]
        core=np.flatnonzero(w==6)
        other=np.flatnonzero(w==0)
        prob=np.select([w==6,w==3,w==1.5,w==.6,w==.25],[1,.8,.65,.5,.25])
        batch=[]
        for attempt in range(5000):
            x=(rng.random(len(w))<prob).astype('float32')
            if rng.random()<.20 and x.sum()>1:
                x[rng.choice(core)]=0
            x[rng.choice(other,rng.integers(0,8),replace=False)]=1
            key=x.tobytes()
            if key in seen:continue
            seen.add(key);batch.append((x,i))
            if len(batch)==300:break
        assert len(batch)==300
        rng.shuffle(batch)
        for split,chunk in zip(result,[batch[:210],batch[210:255],batch[255:]]):split.extend(chunk)
    parts={}
    for name,split in zip(('train','val','test'),result):
        rng.shuffle(split)
        x=np.stack([z for z,i in split])
        y=np.array([i for z,i in split])
        _,ok=match(x)
        req=(W>=.6).astype('float32')
        multi=(ok & (x@req.T>=req.sum(1)*.5)).astype('float32')
        multi[np.arange(len(y)),y]=1
        parts[name]=x,y,multi
    return parts
