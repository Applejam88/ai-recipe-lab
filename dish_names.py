"""Local Chinese dish-name model. Run this file to train the reranker."""
from kitchen import *
import re,unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
MODEL=HERE/'dish_model.npz'
alias_text="""1 咖喱炒蟹 咖哩蟹
2 響油鱔魚絲
10 清蒸鲈鱼
11 白灼虾 水煮蝦
16 螃蟹煲
20 蒜泥蝦
21 蒜香黃油蝦
28 黃油煎蝦
36 手抓饼
38 煮玉米
43 牛奶燕麥粥 燕麥牛奶
48 蒸蛋 水蒸蛋 蒸雞蛋
53 蛋三明治 雞蛋三文治
73 瑪格麗特餅干
75 胡蘿蔔甜糕
77 司康餅 英式鬆餅
79 義式優格奶酪 義式優格奶凍
93 泰式奶茶 泰奶
95 牛油果拉西
109 冬瓜鑲肉
114 可乐鸡翅 可樂雞翼
115 滷肉飯 魯肉飯 台灣滷肉飯
117 咖喱肥牛 肥牛咖哩
122 奧爾良烤雞腿
123 芝士培根通心粉
125 蔥薑撈雞
127 宮保鸡丁 宫保鸡丁 宮爆雞丁 宮保雞
139 蘿蔔牛腩 牛腩燉蘿蔔
146 柱侯牛腩
149 椒鹽豬排條
154 清蒸桂魚
155 湖南紅燒肉 紅燒肉
163 甜辣烤雞翅
168 氣炸雞翅 氣炸鍋炸雞
169 粉蒸五花肉
172 紅燒豬腳
175 紅燒雞翼
184 荷蘭豆炒香腸
186 蔥燒雞腿肉
189 肉末粉絲
192 牛腩燉番茄 番茄燉牛腩 西紅柿牛腩
194 豆豉蒸排骨
201 青椒土豆炒肉
209 鱼香茄子
210 麻婆豆腐
212 印度奶油雞
214 小黃瓜炒肉
228 奶油蘑菇濃湯 蘑菇濃湯
230 南瓜山藥雞湯
231 山藥玉米排骨湯 玉米山藥排骨湯
232 苦瓜排骨湯
235 排骨玉米湯
238 蘿蔔絲湯
241 紫菜蛋湯
246 番茄蛋花湯 番茄蛋湯 蕃茄蛋花湯 西紅柿雞蛋湯
250 小黃瓜皮蛋湯
256 可樂蛋炒飯
260 義大利肉醬麵 肉醬義大利麵
262 扬州炒饭
271 炒白粿
273 炒方便麵
276 炸酱面
280 雞腿照燒飯
282 豬油飯
284 氣炸照燒雞飯
289 老乾媽拌麵
290 肉末雞蛋蓋飯
292 葱油拌面
297 番茄雞蛋麵 番茄蛋麵
304 韭菜盒
312 乾隆大白菜
318 涼拌小黃瓜 拍黃瓜
320 印度馬鈴薯花椰菜
323 日本豆腐 家常玉子豆腐
324 炒藕丁
332 油醋煎蛋
333 洋蔥炒蛋
334 清炒白花椰菜
335 蒸南瓜
342 白灼菜心
344 糖拌蕃茄 糖拌西紅柿
352 菠菜炒蛋
355 蒜炒空心菜
356 蒜蓉綠花椰菜 蒜炒青花菜 蒜香花椰菜
360 蠔油萵苣
363 櫛瓜炒蛋
365 酸辣土豆絲
370 韭菜炒雞蛋
374 鸡蛋羹"""
def norm(s):
    s=unicodedata.normalize('NFKC',s).lower()
    s=re.sub(r'[\W_]+','',s)
    for x,y in [('台','臺'),('蕃茄','番茄'),('西紅柿','番茄'),('西红柿','番茄'),('咖喱','咖哩'),('土豆','馬鈴薯'),('鸡','雞'),('饭','飯'),('虾','蝦'),('汤','湯'),('鱼','魚'),('面','麵'),('红','紅'),('烧','燒'),('葱','蔥'),('蒜泥','蒜蓉'),('綠花椰菜','青花菜'),('炒雞蛋','炒蛋')]:
        s=s.replace(x,y)
    return s
keys={norm(t):i for i,t in enumerate(titles)}
for row in alias_text.splitlines():
    n,*words=row.split()
    i=next(j for j,c in enumerate(cards) if c['recipe_id']=='HTC%04d'%int(n))
    for s in words:
        assert keys.setdefault(norm(s),i)==i
def grams(q):return list(q)+[q[i:i+2] for i in range(len(q)-1)]
vocab=sorted(set(g for k in keys for g in grams(k)))
vix={v:i for i,v in enumerate(vocab)}
def vec(q):
    x=np.zeros(len(vocab),dtype=np.float32)
    for g in grams(q):
        if g in vix:x[vix[g]]=1
    return x/max(np.linalg.norm(x),1)
sig=hashlib.sha256(json.dumps([keys,titles,vocab],ensure_ascii=False).encode()).hexdigest()
def train():
    # Learn a character unigram / bigram classifier with ReLU + softmax.
    rng=np.random.default_rng(47)
    rows=[]
    for k,i in keys.items():
        rows.extend([(vec(k),i)]*4)
        if len(k)>=4:
            for j in range(len(k)):
                q=k[:j]+k[j+1:]
                if q not in keys:rows.append((vec(q),i))
    X=np.stack([x for x,i in rows]);Y=np.eye(len(titles),dtype='float32')[[i for x,i in rows]]
    w=[rng.normal(0,.07,(d,h)).astype('float32') for d,h in [(len(vocab),128),(128,len(titles))]]
    m=[np.zeros_like(a) for a in w];v=[np.zeros_like(a) for a in w]
    for t in range(1,81):
        H=np.maximum(X@w[0],0);z=H@w[1];e=np.exp(z-z.max(1,keepdims=True))
        dz=(e/e.sum(1,keepdims=True)-Y)/len(X)
        for j,g in enumerate([X.T@((dz@w[1].T)*(H>0)),H.T@dz]):
            m[j]=.9*m[j]+.1*g;v[j]=.999*v[j]+.001*g*g
            w[j]-=.02*(m[j]/(1-.9**t))/(np.sqrt(v[j]/(1-.999**t))+1e-8)
    np.savez_compressed(MODEL,first=w[0],last=w[1],sig=sig)
    print('names, examples, classes',len(keys),len(rows),len(cards))
@lru_cache(1)
def weights():
    with np.load(MODEL) as f:
        if f['sig'].item()!=sig:raise ValueError('菜名有異動，請重新執行 dish_names.py')
        return f['first'],f['last']
def find(s):
    q=norm(s)
    if q in keys:return titles[keys[q]],[]
    if not q or len(q)>36:return None,[]
    w,h=weights()
    z=np.maximum(vec(q)@w,0)@h
    scores={}
    for k,i in keys.items():
        sim=SequenceMatcher(None,k,q).ratio()
        if q in k:sim+=.55
        elif len(q)<2 or sim<.56 or len(set(k)&set(q))<2:continue
        scores[i]=max(scores.get(i,0),sim+.18*np.tanh(float(z[i])/6))
    return None,[titles[i] for i in sorted(scores,key=scores.get,reverse=True)[:8]]
if __name__=='__main__':train()
