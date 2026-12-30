"""Plan workbench speech and original score requests offline. Never spend credits."""
import argparse,hashlib,json
from pathlib import Path
from copydesk import guard,lines_from,adjacent_events,norm
MALE='普通话，二十多岁男玩家，明亮有颗粒感，近距离跟好友打游戏。第一句像发现了离谱的事，反问有笑意。讲操作时清楚流畅，翻车时短促破音，最后激将。保持连贯，避免新闻播报、持续大喊和广告腔。'
FEMALE='普通话，二十多岁女玩家，清亮自然、有一点机灵的笑意，像跟熟人组队。开场抛挑战，讲玩法轻快利落，反转处短暂停顿后笑着改口，邀请对方下载时亲切干脆。不要夹嗓或播报腔。'
MODEL='Seed Audio 1.5'
def controls(speed,subtitles):
    return dict(model=MODEL,mode='全能配音',format='MP3',sample_rate=44100,speed=speed,subtitles=subtitles)
def make(lines,briefs,sources=(),review=None):
    reports=guard(lines,review,sources)
    if len(briefs)!=len(lines):raise ValueError('创意说明和稿件数量不一致')
    rows=[]
    for j,(line,b,r) in enumerate(zip(lines,briefs,reports),1):
        if not all(str(b.get(k) or '').strip() for k in ('hook','play','joke','cta','music_prompt')):raise ValueError(f'第{j}条缺钩子、玩法、包袱、下载引导或原创音乐方向')
        if not line.startswith(b['hook']) or not line.endswith(b['cta']) or any(b[k] not in line for k in ('play','joke')):raise ValueError('说明应引用原稿中真实存在的短句')
        if '下载' not in b['cta'] and '安装' not in b['cta']:raise ValueError('明确邀请下载或安装')
        note=(review or {}).get(str(j),{})
        approved=(isinstance(note,dict) and note.get('sha256')==r['sha256']
                  and isinstance(note.get('reason'),str) and len(norm(note['reason']))>=8)
        if len(norm(line))>=55 and not approved:
            play,joke=norm(b['play']),norm(b['joke'])
            if not play or not joke or joke==play or (len(play)>12 and joke in play):
                raise ValueError(f'第{j}条只把玩法或画面动作标成了包袱。写出玩家的意外、误判或反应')
            if len(play)*2>=len(norm(line)):
                raise ValueError(f'第{j}条玩法讲解占了至少一半，压缩到一个核心选择，补上玩家的真实反应')
        direction=(b.get('direction') or (FEMALE if b.get('voice')=='female' else MALE)).strip()
        if not direction or not b['music_prompt'].strip():raise ValueError('提示词为空')
        if any(mark in direction+line for mark in ('【台词】','【声音指令','【纯音乐')):raise ValueError('输入含重复的控制标签')
        gender='女' if b.get('voice')=='female' else '男'
        if b.get('voice','male') not in ('male','female'):raise ValueError('voice 取 male 或 female')
        speed=b.get('speed',8)
        if type(speed)!=int or not -50<=speed<=100:raise ValueError('语速范围 -50 到 100')
        voice='【声音指令，不朗读】'+direction+' 一名'+gender+'声全程独白，30秒左右，'+b.get('arc','开头利落抓耳，中段像在跟好友边玩边聊，包袱处有反应，结尾邀请对方下载挑战。')+'纯净干声，无音乐、无音效，只念下方台词。'
        music='【纯音乐 BGM，时长约35秒】只生成一整段原创器乐背景音乐。无台词、无旁白、无人声、无哼唱，不朗读任何文字。'+b['music_prompt'].strip()
        if any(x['music']['prompt']==music for x in rows):raise ValueError('同批每条独立设计配乐')
        rows.append(dict(id=f'{j:02}',text_sha256=r['sha256'],speech=dict(input=line,direction=voice,prompt=voice+'\n【台词】'+line,**controls(speed,'SRT')),music=dict(prompt=music,is_instrumental=True,**controls(0,'关闭')),status='prepared'))
    return rows
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for name in ('scripts','briefs','output'):a.add_argument(name,type=Path)
    a.add_argument('--events',type=Path);a.add_argument('--review',type=Path)
    p=a.parse_args()
    def read(f):return json.loads(f.read_text('utf-8-sig'))
    rows=make(lines_from(p.scripts),read(p.briefs),adjacent_events(p.scripts,p.events),read(p.review) if p.review else None)
    with p.output.open('x',encoding='utf8') as f:json.dump(rows,f,ensure_ascii=False,indent=2)
    print('仅备稿，未提交',len(rows))

