"""Plan workbench speech and original score requests offline. Never spend credits."""
import argparse,hashlib,json
from pathlib import Path
from copydesk import guard,lines_from,adjacent_events,norm
MALE='普通话，二十多岁男玩家，明亮有颗粒感，近距离跟好友打游戏。第一句像发现了离谱的事，反问有笑意。讲操作时清楚流畅，翻车时短促破音，最后激将。保持连贯，避免新闻播报、持续大喊和广告腔。'
FEMALE='普通话，二十多岁女玩家，清亮自然、有一点机灵的笑意，像跟熟人组队。开场抛挑战，讲玩法轻快利落，反转处短暂停顿后笑着改口，邀请对方下载时亲切干脆。不要夹嗓或播报腔。'
MODEL='Seed Audio 1.5'
READS={
 'confident':'压着笑，跟好友打赌时故意一本正经，露馅的那一句明显放轻，结尾小声找补。',
 'deadpan':'干净中低声，开头一本正经讲荒唐事，玩法一口气说完，包袱前停半拍，最后忍住笑。',
 'partner':'手机近讲的自然口语，像正在跟坐在旁边的人商量怎么过关，得意时加速，出错就赶紧改口。',
 'suspense':'近讲，小声说秘密，转折时短促抬高音调，立刻收回来。台词清楚，不要耳语或尖叫。',
 'rival':'有胜负欲的轻快声线，笑着下战书，讲操作利落，失手时才着急，最后把挑战抛给对方。',
 'delight':'有点淘气的松弛感，开头好奇，做成时轻笑，结尾像忍不住想把手机塞给朋友。'}
def performance(b,j):
    name=b.get('style')
    if name is not None and name not in READS:raise ValueError('未知表演方向')
    if b.get('direction'):return b['direction'].strip()
    if name is None and j==1:return FEMALE if b.get('voice')=='female' else MALE
    style=name or list(READS)[(j-2)%len(READS)]
    return '普通话，年轻玩家，'+READS[style]+' 避免广告腔，全程连贯。'

def effect(b):
    if not isinstance(b,dict) or any(not isinstance(b.get(x),str) or not b[x].strip() for x in ('event','texture')):
        raise ValueError('音效要写明具体事件和材质')
    sec=b.get('seconds',1)
    if type(sec) not in (int,float) or not 0.2<=sec<=8:raise ValueError('短音效时长应在0.2至8秒')
    prompt=f"只生成一段约{sec}秒的独立游戏拟音。{b['event']}。{b['texture']}。单次发生，起音干净，尾音自然衰减。无人声，无音乐，无旁白，不念提示。"
    return dict(prompt=prompt,event=b['event'],**controls(0,'关闭'))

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
            import re
            if re.fullmatch(r'(?:哈哈+|我去|好家伙|真香|太爽了吧?|这也太好玩了吧?|爽翻了|太上头了|真的太解压了)+',joke):
                raise ValueError('语气词不能单独充当包袱，选一句离开画面仍有意思的话')
            for row in rows:
                if len(joke)>=7 and joke in norm(row['speech']['input']):
                    raise ValueError('同批重复使用同一个包袱，换玩家动机或反转')
            if not play or not joke or joke==play or (len(play)>12 and joke in play):
                raise ValueError(f'第{j}条只把玩法或画面动作标成了包袱。写出玩家的意外、误判或反应')
            if len(play)*2>=len(norm(line)):
                raise ValueError(f'第{j}条玩法讲解占了至少一半，压缩到一个核心选择，补上玩家的真实反应')
        direction=performance(b,j)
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
        if 'sfx' in b:rows[-1]['sfx']=effect(b['sfx'])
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
