from kitchen import cards,HERE,np,fingerprint,write
import json
sources=json.loads((HERE/'sources.json').read_text(encoding='utf-8-sig'))
foods='雞肉 豬肉 牛肉 蝦 雞蛋 米飯 玉米 馬鈴薯 南瓜 紅蘿蔔 花菜 白蘑菇 青椒 黃瓜 番茄 洋蔥 牛奶 檸檬 大蒜 紅蔥頭 青蔥 大蔥'.split()
alias={n:k for k,v in zip(foods,['雞全翅 雞翅 雞翅中 雞腿 雞腿肉','帶皮五花肉 五花肉 排骨 豬肉末 肋排 大排','牛腩 肥牛捲','活蝦 海蝦 蝦仁 鮮蝦 大蝦 冷凍去頭去皮基圍蝦','','','玉米粒 冷凍玉米粒','','小南瓜','','','','','','','','全脂牛奶','檸檬汁']) for n in v.split()}
def canon(n):return alias.get(n,n)
baskets=[sorted({foods.index(canon(i['name'])) for i in r['ingredients'] if canon(i['name']) in foods}) for r in cards]
X=np.zeros((len(cards),len(foods)),dtype='float32')
for i,b in enumerate(baskets):X[i,b]=1

compounds=dict(H=('己醛 Hexanal','66-25-1',6184,'青草、脂香'),N=('壬醛 Nonanal','124-19-6',31289,'柑橘、蠟香'),O=('1-辛烯-3-醇','3391-86-4',18827,'菇香'),B=('β-蒎烯','127-91-3',14896,'松木'),D=('二烯丙基二硫醚','2179-57-9',16590,'蒜香'),S=('二甲基三硫醚','3658-80-8',19310,'熟蔥'),T=('二丙基三硫醚','6028-61-1',22383,'蔥蒜'))
records="""雞肉 烤 H a0
雞肉 煮 HN a3
豬肉 五類樣品 HN h7 己醛一樣品3.22±0.02μg/kg
豬肉 紅燒 HN h6
牛肉 肉類比較 N m7
蝦 冷藏處理試驗 HN m9
雞蛋 水煮蛋黃 H a14
米飯 熟飯 H b4 己醛53.2–109μg/kg
玉米 汆燙5分鐘 HO c0 己醛38.50±7.45、1-辛烯-3-醇36.64±2.36ng/g鮮重
玉米 熱處理 H c10
馬鈴薯 烘烤 H c4
南瓜 芋香品種 H d11
紅蘿蔔 品種比較 HB p3
花菜 花椰菜樣品 HN f9
白蘑菇 鮮菇 O c7
青椒 椒類品種代理 HN d13
黃瓜 果實發育期 HN d1 己醛0.074–0.67、壬醛0.002–0.003μg/g
番茄 16°C儲存 H f4
洋蔥 新鮮 T g0
洋蔥 炸蔥油 HS g0
牛奶 加熱研究 HO f11
檸檬 Fino49 B p8
大蒜 新鮮 HND g0
大蒜 炸蒜油 HDS g0
紅蔥頭 新鮮 HT g0
紅蔥頭 炸蔥油 HS g0
青蔥 新鮮 D g0
青蔥 炸蔥油 S g0
大蔥 新鮮 HNDT g0
大蔥 炸蔥油 HS g0"""
rows=[s.split() for s in records.splitlines()]
tags={n:set(''.join(r[2] for r in rows if r[0]==n)) for n in foods}
taste='鮮厚 鮮厚 鮮厚 鮮甜 鮮厚 淡 甜 淡 甜 甜 淡 鮮 辛 淡 酸鮮 辛甜 甜厚 酸 辛 辛 辛 辛'.split()
profiles=dict(zip(foods,taste))
amount=dict(zip(foods,[180,180,180,160,100,260,100,180,180,90,150,120,90,120,150,80,160,10,6,12,12,25]))
if __name__=='__main__':
    write(HERE/'evidence.json',dict(compounds=compounds,fields=['食材','樣品','化合物代碼','來源','部分樣品含量（選填）'],records=rows,sources=sources))

