"""Offline, stateful dish assistant. No external generation or user logging."""
if __name__=='__main__':
    import sys
    from assistant_start import reuse,launch
    browser='--browser' in sys.argv
    if reuse(browser):
        raise SystemExit(0)
from dish_names import find,norm,keys
from recommend import cards,titles,DATA,HERE,lookup
import re
by_title={c['title']:c for c in cards}
briefs={'HTC%04d'%int(i):s for i,s in (line.split(' ',1) for line in (HERE/'dish_steps.txt').read_text(encoding='utf-8-sig').splitlines() if line.strip())}
assert set(briefs)=={c['recipe_id'] for c in cards}
def compact(z):
    a,b=z['amount_min'],z['amount_max']
    if a is None:return z['raw_line'].strip()
    q={'approx':'約','minimum':'至少'}.get(z['precision'],'')+f'{a:g}'
    if b is not None and b!=a:q+=f'–{b:g}'
    return z['form']+q+z['unit']
def ingredients(c):
    lines=[]
    for opt in (0,1):
        items=[compact(z) for z in c['ingredients'] if z['optional']==opt]
        if items:lines.append(('可選　' if opt else '食材　')+'、'.join(items))
    return '\n'.join(lines)
def safety(c):return '食安　'+c['safety']+'\n可能過敏原　'+'、'.join(c['allergens'])
def summary(c):
    title=c['title']+'　｜　'+c['serving']
    text=title+'\n\n'+ingredients(c)+'\n\n做法　'+briefs[c['recipe_id']]+'\n\n'+safety(c)
    if len(text)>500:raise ValueError((c['title'],len(text)))
    return text
def pages(text,size=420):
    parts=[]
    while len(text)>size:
        cut=max(text.rfind(sep,0,size) for sep in ['。','\n','，','、'])+1
        if cut<size//3:cut=size
        parts.append(text[:cut]);text=text[cut:]
    return parts+[text]
def topic(q):
    if re.search('過敏|安全|食安|熟度',q):return '食安'
    if re.search('食材|材料|用量|份量|配料|幾人份',q):return '份量'
    if re.search('第一步|步驟|帶我做|開始煮',q):return '步驟'
    return '摘要'
def query(q):
    q=norm(q)
    if q in keys:return q
    q=re.sub(r'^(?:請問|請|我想要|我想|想要|想|可以|幫我|告訴我|教我|我要|給我|查詢|查|做一道|一道|煮|做|學|知道|如何製作|如何做|怎麼做|怎麼煮|看看|看|製作|有沒有|需要|找)+','',q)
    return re.sub(r'(?:的|怎麼做|怎麼煮|如何做|如何製作|要怎麼做|要怎麼煮|需要什麼材料|需要哪些食材|有哪些過敏原|怎麼料理|有什麼過敏原|需要哪些材料|需要什麼食材|做法|食譜|材料|食材|配料|用量|份量|幾人份|步驟|食安|過敏原|第一步|嗎|呢|啊|謝謝)+$','',q)
def show(title,mode='摘要',page=0):
    c=by_title[title]
    if mode=='摘要':parts=[summary(c)]
    elif mode=='食安':parts=[safety(c)]
    elif mode=='份量':
        parts=pages(c['serving']+'\n'+'\n'.join(('可選　' if z['optional'] else '• ')+z['raw_line'] for z in c['ingredients'])+'\n'+c['conditions'])
    else:
        parts=[]
        for j,line in enumerate(c['steps'],1):
            for chunk in pages(line.strip(),395):parts.append(f'第 {j} 段　'+chunk)
    page=max(0,min(page,len(parts)-1))
    response=parts[page]
    if mode!='摘要':response=f'{title}　｜　{mode}　{page+1}/{len(parts)}\n\n'+response
    if mode=='步驟' and page==len(parts)-1:response+='\n\n已到最後一段，請核對食安提示與熟度。'
    assert len(response)<=500
    return response,(title,mode,page),[]
def answer(message,state=None):
    q=(message or '').strip()
    if not q:return '請輸入菜名，例如「蒸水蛋怎麼做？」。',state,[]
    if len(q)>100:return '請用 100 字以內輸入一道菜名，或直接選擇下方的料理。',None,[]
    topic_name=topic(q)
    if state and state[0] in by_title:
        title,mode,page=state
        if norm(q) in ('下一步','下一段','下一頁','繼續','下一個','上一步','上一段','上一頁'):
            if mode not in ('步驟','份量') or (mode=='份量' and '步' in q):return show(title,'步驟')
            return show(title,mode,page+(-1 if '上' in q else 1))
        if norm(q) in ('摘要','重看','再看一次','簡短食譜','帶我做','開始煮','第一步','做法','食安提醒','哪些過敏原','有哪些過敏原','食材與份量','看用量','食材用量','需要什麼材料','要準備什麼'):return show(title,'份量' if '準備' in q else topic_name)
    name=query(q)
    if not name and state and topic_name!='摘要':return show(state[0],topic_name)
    if norm(q) in ('摘要','上一步','下一步','上一頁','下一頁','第一步','帶我做'):name=''
    if not name:return '請先選一道料理，再查看份量、步驟或食安。',None,[]
    exact,options=find(name)
    if exact:return show(exact,topic_name)
    if options:return '請確認您想做哪一道。從候選菜名選擇後，我會顯示食譜。',None,options
    return '這個名稱在 100 道食譜中沒有可靠的對應。請試試較短的菜名，或搜尋完整清單。',None,[]
def mount():
    import gradio as gr
    with gr.Tab('② 菜名食譜助手'):
        gr.Markdown('## 想做哪一道菜？\n輸入菜名或從第一個助手的結果挑選。短版食譜最多 500 字，條件用量及替代材料請核對完整版。')
        state=gr.State(None)
        with gr.Row():
            with gr.Column(scale=4,min_width=275):
                stock=gr.Dropdown(choices=[],label='從食材推薦結果挑選（含補購）',interactive=True,value=None)
                msg=gr.Textbox(label='問食譜助手',placeholder='例如「教我做宮保雞丁」或「番茄蛋湯的份量」',max_lines=2)
                ask=gr.Button('送出',variant='primary')
                pick=gr.Dropdown(choices=titles,label='搜尋全部 100 道料理',filterable=True,interactive=True,value=None)
                candidates=gr.Radio(choices=[],label='您想做哪一道？',visible=False,interactive=True)
                gr.Markdown('**試試看**　可樂雞翅怎麼做？ · 苦瓜排骨湯 · 雞翅\n\n短版只提供料理概要。單步模式依完整食譜分段，若有兩種做法，請擇一。')
                clear=gr.Button('重新開始')
            with gr.Column(scale=6,min_width=300):
                result=gr.Textbox(label='助手回覆',value='輸入菜名開始，或先到「食材推薦」找靈感。',interactive=False,lines=8,max_lines=24,buttons=['copy'])
                with gr.Row():
                    cmds=[gr.Button(x,size='sm') for x in ['摘要','份量','食安','第一步']]
                with gr.Row():
                    prev=gr.Button('上一頁',size='sm')
                    nxt=gr.Button('下一頁',size='sm')
                reminder=gr.Markdown('')
        with gr.Accordion('核對完整食譜、原始來源與條件用量',open=False):
            full=gr.Markdown('')
        def respond(q,st):
            response,new,opts=answer(q,st)
            name=new[0] if new else None
            note=safety(by_title[name]) if name and new[1] in ('步驟','份量') else ''
            return response,new,gr.update(choices=opts,value=None,visible=bool(opts)),lookup(name) if name else '',note,'',name
        out=[result,state,candidates,full,reminder,msg,pick]
        gr.on(triggers=[ask.click,msg.submit],fn=respond,inputs=[msg,state],outputs=out,api_name='dish_ask')
        for widget in [stock,pick,candidates]:widget.input(respond,[widget,state],out,api_name=False)
        def command(q):
            def handle(st):return respond(q,st)
            return handle
        for button,q in zip([*cmds,prev,nxt],['摘要','份量','食安','第一步','上一頁','下一頁']):
            button.click(command(q),state,out,api_name=False)
        clear.click(lambda:('請輸入菜名。',None,gr.update(choices=[],value=None,visible=False),'','','',None,None),None,[*out,stock],api_name=False)
    return stock
if __name__=='__main__':
    from app import interface
    launch(interface(mount),browser)
