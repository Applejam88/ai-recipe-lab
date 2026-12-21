from app import *
import unittest
class Lab(unittest.TestCase):
 def setUp(self):self.c=app.test_client()
 def test_catalog(self):
    assert len(recipes)==100
    for r in recipes.values():
        assert r['ingredients'] and r['steps'] and r['safety'] and r['sources']
    for path in ['/', '/sw.js','/static/app.webmanifest','/static/icon-192.png','/static/icon-512.png','/api/catalog']:assert self.c.get(path).status_code==200
 def test_inventory(self):
    d=dict(rows=[['雞肉',200,'g'],['米飯','',''],['雞蛋','','']],soon=['雞肉'],mode='混合推薦')
    r=self.c.post('/api/recommend',json=d).json['items']
    x=next(x for x in r if x['title']=='氣炸鍋照燒雞飯')
    print(x['checks'],x['urgent'])
    assert '雞肉' in x['short'] and x['urgent']==['雞肉']
    d['avoid']=['蛋類']
    assert all('蛋類' not in recipes[x['id']]['avoid'] for x in self.c.post('/api/recommend',json=d).json['items'])
 def test_models(self):
    for engine in ['rules','personal']:
        for task,d in [('ask',dict(q='蒸水蛋需要多少水？')),('create',dict(must=['雞肉'],opt=['米飯','洋蔥','大蒜'],ban=['蝦'],style=cr.styles[0],mode=cr.modes[0],level=3,k=3))]:
            d['engine']=engine
            r=self.c.post('/api/'+task,json=d).json
            if engine=='personal':
                assert 'payload' in r and 'Authorization' not in str(r)
                d['reply']={'ids':[0]} if task=='ask' else {}
                r=self.c.post('/api/'+task,json=d).json
            if task=='ask':assert r['id']=='HTC0048' and '1.5' in r['text']
            else:assert len(r['items'])==3 and all('蝦' not in a['body'] for a in r['items'])
            d['avoid']=['蛋類','全素']
            assert self.c.post('/api/'+task,json=d).status_code==400
 def test_limit(self):
    assert sum(quota('a',100) for _ in range(12))==8
    assert sum(quota(str(i),100) for i in range(80))==52
    assert quota('a',3800)
if __name__=='__main__':unittest.main()
