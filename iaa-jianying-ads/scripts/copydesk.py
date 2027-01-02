"""Local pre-voice checks for Chinese game commentary. No model, editor or network calls."""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path


def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKC', s).casefold() if c.isalnum())


def lines_from(path):
    return [s.strip() for s in path.read_text(encoding='utf-8-sig').splitlines() if s.strip()]


# These are audible wording signals, not proof of an action or of humor.
SEQUENCE = re.compile(r'^(?:大家|咱们|我们|我|玩家|你们|你|这里|在这里)?(?:首先|然后|接着|紧接着|随后|最后|下一步|接下来|现在|此时|此刻|再来|先(?=把|将|点击|向|点|滑|往)|再(?=把|将|点|向|滑|往))')
SCREEN = re.compile(r'(?:屏幕上方|屏幕下方|画面中|画面里|画面上|我们可以看到|大家可以看到|我们看到|可以看见|左上角|左下角|右上角|右下角|正上方|正下方|左边的|右边的|中间的|前方的|上面的|下方的|这时候|此时|此刻)')
OP = re.compile(r'(?:点击|点开|点一下|点进|点掉|点选|拖动|拖到|移到|滑动|划到|往[上下左右]|按住|松开|划动|选择|对准|瞄准|消除|合成|收集|获得|使用|完成|收取|摆放|解锁|进入|打开|关掉|放入|放进|移动|射击|发射|过关|通关|收钱|端盘|加桌|升级|雇佣|清理|掉下来|露出|拆掉|装满)')
DIRECT = re.compile(r'^(?:我们|咱们|玩家|大家|你|我|把|将)?(?:直接|只要|只需|只需要|可以)?(?:点击|点开|点一下|点进|点掉|点选|拖动|移到|滑动|按住|松开|选择|对准|瞄准|收集|使用|摆放|打开|放入|移动|升级|发射|完成|进入|解锁|收钱|端盘|加桌|雇佣|清理|拆掉)')
FILLER = re.compile(r'^(?:哈++|我去|兄弟们|朋友们|家人们|来来来|哎呀|哎哟|哎|诶|哇|嚯|嘿嘿|好家伙|太爽了吧|太爽了|看好了|走你)+$')
GENERIC = re.compile(r'^(?:大家好|今天给大家推荐|今天给大家介绍|欢迎来到|这是一款|你敢相信吗|今天给大家带来|还在为|快来体验这款)')
SELL = re.compile(r'极致体验|沉浸式体验|欲罢不能|老少皆宜|玩法简单易上手|快来下载体验|等你来挑战|精彩纷呈|海量关卡|无限可能|不容错过|前所未有的')


# Distinguish a mechanic from a list of frame-specific anchors.
COLOUR_ITEM=re.compile(r'^(?:这[个只辆块颗]?|那[个只辆块颗]?|一[个只辆块颗])?[红橙黄绿青蓝紫黑白粉灰](?:色的?|的)?[\u3400-\u9fff]{0,5}$')
LOCATE=re.compile(r'(?:顺着|沿着|贴着|绕着|照着.{0,6}(?:轮廓|形状|图案|颜色|位置|方向)|对着.{0,6}(?:屏幕|图标|箭头)|挨着|从.+?[里边侧])|(?:底下|上方|下方|转角|角落|左边|右边|旁边|脚边|后面|前面|里头|头顶|正中间)')
VISUAL_ACTION=re.compile(r'露(?:出|个)|滚到|蹦出|跳出|掉到|跑到|出现|冒出|飘过|从.+?钻出|摆在|落在|躲在')
SEARCH_STEP=re.compile(r'(?:找[到出来齐一]|找$|捡|挑出|挑起|捡起|摆齐|一边扫|一遍扫|送回|放回|挪到|搬到|扫一|拖到|层层翻|钻进)')
SPOT=re.compile(r'^(?:咦|诶|哎|快|你|大家|再|我们|我|然后|接着|往|朝|去|先|就|把|给|从|现在|还|又|再来|直接)*(?:这[边里儿个只辆块]|那[边里儿个只辆块]|看这|瞧这|左边|右边|上面|下面|拐角|往左|往右|中间|旁边)')
def scene_checks(parts):
    """Require review for clusters of visual cues, never for a lone control or prop."""
    signals=[];evidence=[];reasons=[]
    for c in parts:
        flags=set()
        if COLOUR_ITEM.fullmatch(c):flags.add('colour')
        if LOCATE.search(c):flags.add('place')
        if VISUAL_ACTION.search(c):flags.add('appearance')
        if SEARCH_STEP.search(c):flags.add('step')
        if SPOT.search(c) or SCREEN.search(c):flags.add('point')
        signals.append(flags)
    for i in range(len(parts)):
        span=signals[i:i+6];rows=parts[i:i+6]
        def count(tag):return sum(tag in f for f in span)
        listed={row for row,f in zip(rows,span) if 'colour' in f}
        why=None
        if len(listed)>=3:why='连续报颜色和物件'
        elif count('point')>=3:why='连续指着画面讲位置'
        elif count('place')>=2 and count('step')>=2 and sum(bool(f) for f in span)>=3:why='依赖场景路线讲步骤'
        elif count('appearance')>=2 and count('step')+count('place')+count('point')>=2:why='用一连串物件出场推动口播'
        if why:
            evidence=[row[:20] for row,f in zip(rows,span) if f]
            reasons.append(why+'。把这段换成玩家为什么想试、试了才发现的笑点；保留真正有用的玩法')
            break
    return reasons,evidence

def inspect_text(text):
    if not isinstance(text, str) or not norm(text):
        raise ValueError('文稿为空或没有可朗读字符')
    chunks = [norm(s) for s in re.split(r'[。！？!?，,；;、：:\n…]+', text)]
    parts = [s for s in chunks if s and not FILLER.fullmatch(s)]
    if not parts:
        parts = [norm(text)]
    reasons, notices, samples = [], [], []
    streak = best = linked = screens = commands = 0
    for c in parts:
        seq = bool(SEQUENCE.match(c))
        ref = bool(SCREEN.search(c))
        op = bool(OP.search(c))
        direct = bool(DIRECT.match(c))
        linked += seq
        screens += ref
        commands += direct
        if direct or (op and (seq or ref)) or (ref and len(c) > 4):
            streak += 1
            best = max(streak, best)
            if len(samples) < 4:
                samples.append(c[:22])
        else:
            streak = 0
    if best >= 4 or (linked >= 4 and (commands >= 2 or screens >= 2)) or screens >= 5:
        reasons.append('连续解说画面或操作。只留一个值得演示的动作，其余改写为玩家的动机、误判或回扣')
    elif best >= 3 or linked >= 3 or screens >= 3:
        notices.append('核对是否在按录像顺序念操作，删掉中间两步再试读')
    han=sum('\u3400'<=ch<='\u9fff' for ch in text)
    if han>=.7*len(norm(text)) and (han<115 or han>145):
        notices.append(f'中文 {han} 字，若目标约30秒请实测。允许自然短稿，别为字数加废话或慢放')
    tail=norm(text)[-36:]
    if han>=42:
        empty=re.compile(r'太(?:爽|好玩|有意思|解压|刺激)了|太(?:好玩|解压|刺激)了吧|好玩到停不下来|根本停不下来|真的很有趣|真的太上头了|我去|哈哈+|爽翻了|好家伙')
        generic_end=re.search(r'(?:快来|赶紧|快去|赶快)?下载(?:体验|试试|试玩|挑战|玩玩|来玩)(?:一下|吧|哦|呀|啊)?$',tail)
        if len(empty.findall(norm(text)))>=2 and generic_end and sum(bool(OP.search(c)) for c in parts)>=2:
            reasons.append('感叹词夹着操作，结尾还可以换给任何游戏。换个玩家动机，让刚才的失误或得意变成下载理由')
        elif generic_end:
            notices.append('结尾偏通用，试听能否回扣这个玩法的一个具体挑战')
        usable=[c for c in parts if len(c)>=3 and not empty.fullmatch(c)]
        verbs=[c for c in usable if OP.search(c)]
        if len(verbs)>=5 and 3*len(verbs)>=2*len(usable):
            reasons.append('讲解动作过密。保留关键选择，听听玩家遇到什么意外，有什么想法')

    if len(norm(text))>=55 and not re.search(r'你|大家|谁来|敢不敢|来试|换人|挑战|试一|试试|比一|轮到|来玩|体验|下载|交给|拿去',tail):
        notices.append('收尾只顾自己玩了？试着把笑点递给观众，让他选、试或挑战')
    if han>=55 and not re.search(r'下载|安装|下一个玩|下一个试|下个玩|下个试',tail):
        reasons.append('收尾要明确邀请下载，把刚才的笑点变成观众想亲手挑战的理由')
    if GENERIC.match(norm(text)):
        reasons.append('首句缺少可玩的悬念，先给出与本游戏有关的意外或挑战')
        notices.append('把通用寒暄换成具体的怪念头、诱惑或挑战')
    if len(SELL.findall(norm(text))) >= 2:
        reasons.append('推广套话过多，改成玩家现在还想试的那一手')
    if not any(s and not FILLER.fullmatch(s) for s in chunks):
        reasons.append('只剩感叹词，补上具体的玩法与玩家想法')
    if re.search(r'\d{1,2}:\d{2}|(?:镜头|画面|旁白|字幕)\s*[一二三四五六七八九十\d]*[：:]', text):
        reasons.append('混入时间码或分镜标签，朗读前提取纯口播')
    if len(parts)>=5 and len(set(parts))<.55*len(parts):
        notices.append('反复念相同短句，核对是否有意回扣')
    frame_reasons,anchors=scene_checks(parts)
    reasons.extend(frame_reasons)
    return dict(chars=len(norm(text)), han=han, scene_evidence=anchors, signals=dict(sequence=linked, screen=screens, longest_chain=best),
                examples=samples, revise=reasons, listen=notices)


def cut_text(text):
    parts = [norm(s) for s in re.split(r'[。？！?!…]+', text) if norm(s)]
    cleaned = norm(text)
    if len(parts) >= 4:
        return parts[0][:16], ''.join(parts[1:-1]), parts[-1][-13:]
    return cleaned[:14], cleaned[14:-10], cleaned[-10:]



def adjacent_events(scripts,explicit=None):
    if explicit is not None:return load_events(explicit)
    path=Path(scripts).with_suffix('.events.json')
    return load_events(path) if path.is_file() else []


def load_events(path):
    if not path:
        return []
    value=json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(value,list) or not value:
        raise ValueError('事件表应为非空数组，每项是一条原片的事件列表')
    used=set()
    for src in value:
        if not isinstance(src,dict) or not isinstance(src.get('events'),list) or not src['events']:
            raise ValueError('每条原片须包含 events 列表')
        if not isinstance(src.get('id'),str) or not src['id'].strip() or src['id'] in used:
            raise ValueError('原片需要不同的 id')
        used.add(src['id'])
        for aliases in src['events']:
            if not isinstance(aliases,list) or not aliases or any(not isinstance(a,str) or len(norm(a))<2 for a in aliases):
                raise ValueError('每个动作需提供至少一个具体说法，每个说法至少两个可读字符')
    return value


def order_risk(text,sources):
    """Longest in-order chain of non-overlapping event mentions in a single source."""
    voice=norm(text)
    best=None
    for src in sources:
        # For a chain of k events retain the earliest possible ending in the voiceover.
        states={0:(0,[])}
        for aliases in src['events']:
            for k,(offset,chain) in sorted(states.items(),reverse=True):
                ends=[]
                for alias in aliases:
                    word=norm(alias)
                    pos=voice.find(word,offset)
                    if pos>=0:ends.append((pos+len(word),alias))
                if ends:
                    end,alias=min(ends)
                    if k+1 not in states or end<states[k+1][0]:
                        states[k+1]=(end,chain+[alias])
        count=max(states)
        fraction=count/len(src['events'])
        priority=(int(count>=5 or (count>=4 and fraction>=2/3)),count,fraction)
        if best is None or priority>best[0]:
            best=(priority,dict(source=src['id'],matched=count,available=len(src['events']),chain=states[count][1]))
    return best[1] if best else None


def inspect_order(row,text,sources):
    result=order_risk(text,sources)
    if result is None:return
    row['source_order']=result
    n=result['matched']
    if n>=5 or (n>=4 and n/result['available']>=2/3):
        row['revise'].append('多项动作沿原片顺序出现。保留核心操作，尝试用玩家动机或反差重写中段；若是真实教学或有意叙述可说明保留')
    elif n>=3:
        row['listen'].append('多处沿用录屏顺序。检查去掉中间步骤后是否更顺，不要为降低数字打乱因果')

def analyze(lines, sources=()):
    if not lines:
        raise ValueError('没有口播稿')
    results = []
    for i, text in enumerate(lines):
        r = inspect_text(text)
        inspect_order(r,text,sources)
        r.update(number=i+1, sha256=hashlib.sha256(text.encode('utf-8')).hexdigest())
        head, body, tail = cut_text(text)
        for j, previous in enumerate(lines[:i]):
            if norm(previous) == norm(text):
                r['revise'].append(f'与第{j+1}稿正文重复，请换一个玩家动机')
                continue
            h, b, t = cut_text(previous)
            if min(len(body),len(b)) >= 24 and SequenceMatcher(None, body, b, autojunk=False).ratio() >= .72:
                r['revise'].append(f'与第{j+1}稿中段高度相似，换笑点和推进方式，保留必要玩法')
            if len(head) >= 5 and SequenceMatcher(None, h, head).ratio() >= .8:
                r['listen'].append(f'与第{j+1}稿起句相似，检查是否同一套路')
            if len(tail) >= 6 and tail == t:
                r['listen'].append(f'与第{j+1}稿结尾相同，尝试回扣本条开头')
        results.append(r)
    # Catch a repeated *middle* even if each opening and ending is unique.
    for j,t in enumerate(lines):
        body=cut_text(t)[1]
        if len(body)<35:continue
        for i,other in enumerate(lines[:j]):
            prev=cut_text(other)[1]
            if len(prev)<35:continue
            overlap=SequenceMatcher(None,prev,body,autojunk=False).find_longest_match()
            if overlap.size>=14:
                fragment=body[overlap.b:overlap.b+overlap.size]
                results[j]['listen'].append(f'与第{i+1}稿中段重复“{fragment[:24]}”。核查是否只换了物件和开头，保留必要规则')
                break
    return results


def validate(lines, review=None, sources=()):
    """Return reports and unresolved draft numbers. Notes are for this exact revision."""
    report = analyze(lines,sources)
    review = {} if review is None else review
    if not isinstance(review,dict):
        raise ValueError('复核记录必须按稿号组织')
    pending = []
    for r in report:
        if not r['revise']:
            continue
        note = review.get(str(r['number']))
        if not (isinstance(note,dict) and note.get('sha256') == r['sha256']
                and isinstance(note.get('reason'),str) and len(norm(note['reason'])) >= 8):
            pending.append(r['number'])
        else:
            r['retained_reason'] = note['reason']
    return report,pending


def guard(lines, review=None, sources=()):
    report, pending = validate(lines,review,sources)
    if pending:
        details = '；'.join(f"{i}号 {' / '.join(report[i-1]['revise'])}" for i in pending)
        raise ValueError('配音前先改稿或核实保留理由。'+details+'。运行 copydesk.py 查看具体提示')
    return report


def cli():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('scripts',type=Path,help='UTF-8，每行一篇完整口播')
    ap.add_argument('--events',type=Path,help='本地独立的源片动作顺序表，不进入配音')
    ap.add_argument('--review',type=Path,help='已核实的保留理由 JSON')
    a=ap.parse_args()
    try:
        sources=adjacent_events(a.scripts,a.events)
        rows,pending=validate(lines_from(a.scripts),json.loads(a.review.read_text(encoding='utf-8-sig')) if a.review else None,sources)
    except (OSError,ValueError) as exc:
        ap.error(str(exc))
    print(json.dumps(dict(count=len(rows),sources_checked=len(sources),pending=pending,items=rows),ensure_ascii=False,indent=2))
    return 2 if pending else 0


if __name__=='__main__':
    sys.exit(cli())
