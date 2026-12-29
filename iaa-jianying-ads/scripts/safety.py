"""Review declarations, generate feathered masks and keep only reviewed game sounds."""
from pathlib import Path
import argparse, hashlib, json, subprocess, math, tempfile
from effects import center

TARGETS=('flag','english_title','english_subtitle','branding')
KINDS=('sfx_only','silent','speech','music','mixed','unknown')
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def masks(shot,w,h):
    screen=shot.get('screen')
    if not isinstance(screen,dict) or set(screen)!=set(TARGETS):
        raise ValueError('先核对每段的国旗、英文标题、英文字幕和品牌标识，填写 screen')
    result=[]
    for key in TARGETS:
        regions=screen[key]
        if not isinstance(regions,list):
            raise ValueError(f'{key} 尚未确认，先逐帧复核或换素材')
        for box in regions:
            if not isinstance(box,dict):raise ValueError(key+' 区域无效')
            e=dict(box,kind='mask',target=key)
            e.setdefault('feather',40)
            for k in ('start','end','w','h','feather'):
                if type(e.get(k)) is not int:raise ValueError(key+' 检查 '+k)
            a,b=e['start'],e['end']
            if not (0<=a<b<=shot['frames'] and e['w']>0 and e['h']>0 and e['feather']>=8):
                raise ValueError(key+' 范围、尺寸或羽化不合要求')
            if 'path' in e:
                pts=e['path']
                if not pts or any(len(v)!=3 or any(type(t)!=int for t in v) for v in pts):
                    raise ValueError(key+' 跟踪点须为整数三元组')
                if any(p[0]>=q[0] for p,q in zip(pts,pts[1:])) or pts[0][0]>a or pts[-1][0]<b-1:
                    raise ValueError(key+' 轨迹未覆盖首尾帧或顺序错误')
            elif any(type(e.get(k))!=int for k in ('x','y')):
                raise ValueError(key+' 需要坐标')
            for f in range(a,b):
                x,y=center(e,f)
                if not (0<=x<=w-e['w'] and 0<=y<=h-e['h']) or e['h']==h:
                    raise ValueError(f'{key} 在第 {f} 帧越界或没有背景可取，重新构图或换镜')
            result.append(e)
    return result

def sound(s):
    a=s.get('source_audio',{})
    if not isinstance(a,dict) or a.get('kind') not in KINDS:
        raise ValueError('缺少源片音轨分类 source_audio.kind')
    keep=a.get('keep',False)
    if type(keep)!=bool:raise ValueError('keep 必须是布尔值')
    if keep:
        if a['kind']!='sfx_only' or a.get('listened') is not True:
            raise ValueError('原声仅允许保留逐段确认过的纯音效')
        if not -80<=float(a.get('db',-12))<=0:raise ValueError('检查原生音效增益')
        if not .5<=s.get('speed',1)<=2:raise ValueError('超出保留音效的变速范围，先单独校准音轨')
    return keep

def validate(plan,base=None,key=sha,seen=None):
    w,h=(720,1280) if plan['orientation']=='vertical' else (1280,720)
    seen={} if seen is None else seen
    tally={k:0 for k in TARGETS}
    keep=[];windows=[];pos=0
    for j,s in enumerate(plan['shots']):
        for m in masks(s,w,h):
            k=m['target'];tally[k]+=1
            windows.append(dict(shot=j+1,kind=k,start=pos+m['start'],end=pos+m['end']))
        retained=sound(s)
        if any(e.get('kind')=='mask' for e in s.get('effects',[])):
            raise ValueError('请把旧 mask 迁入对应的 screen 类别，避免未标注或重复处理')
        if retained:keep.append(j+1)
        if base is not None:
            for clip in (s,s.get('origin')):
                if not clip:continue
                source=key((base/clip['file']).resolve())
                previous=seen.get(source)
                state='clean' if retained else ('discard' if s['source_audio']['kind']!='sfx_only' else 'skip')
                if {state,previous}=={'clean','discard'}:
                    raise ValueError('同一原片的声音分类冲突，先复听整个源文件，混合音轨整条弃用')
                if state!='skip':seen[source]=state
        pos+=s['frames']
    return dict(regions=tally,windows=windows,retained=keep,source_kinds=[s['source_audio']['kind'] for s in plan['shots']])

def source_tracks(plan,folder):
    tracks=[];f=0
    for i,s in enumerate(plan['shots']):
        n=s['frames']
        if sound(s):
            tracks.append(('原片纯音效',folder/f'original{i}.wav',f,n,float(s['source_audio'].get('db',-12))))
        f+=n
    return tracks

def extract(plan,base,folder,run):
    for i,s in enumerate(plan['shots']):
        if not sound(s):continue
        f=(base/s['file']).resolve(strict=True)
        n=s['frames'];speed=float(s.get('speed',1))
        duration=n/30
        # Align the first audio track with the video. Unknown offsets are not guessed for delayed audio.
        streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
            'stream=codec_type,start_time','-of','json',str(f)]))['streams']
        starts={}
        for stream in streams:
            starts.setdefault(stream['codec_type'],float(stream.get('start_time',0)))
        if 'audio' not in starts or 'video' not in starts:
            raise ValueError('保留纯音效需要含原声的视频文件')
        offset=starts['audio']-starts['video']
        if abs(offset)>.04:raise ValueError('原片音画起点不一致，请先对齐原片或弃用原声')
        tempo='' if speed==1 else f'atempo={speed},'
        filters=(f'atrim=duration={duration*speed},asetpts=PTS-STARTPTS,aresample=48000,{tempo}'
                 f'apad,atrim=end_sample={n*1600},afade=t=in:d=0.004,afade=t=out:st={max(0,duration-.012)}:d=0.012,apad')
        run('-ss',s['in'],'-i',f,'-map','0:a:0','-vn','-af',filters,'-t',duration+.08,
            '-ar',48000,'-ac',2,folder/f'original{i}.wav')
    return source_tracks(plan,folder)

def sound_review(plan):
    notes=[];n=sum(s['frames'] for s in plan['shots'])
    if not plan['sfx'] and not any(sound(s) for s in plan['shots']):
        raise ValueError('没有动作音效，先为关键动作补选匹配声音')
    by_event={}
    at=0
    original=[]
    for s in plan['shots']:
        if sound(s):original.append((at,at+s['frames']))
        at+=s['frames']
    for c in plan['sfx']:
        peak=round(c['at']*30)
        if not isinstance(c.get('event'),str) or not c['event'].strip():
            raise ValueError('每个新增音效须在 event 中写明具体动作或情绪')
        if any(a<=peak<b for a,b in original) and not str(c.get('layer_reason') or '').strip():
            notes.append(f'{peak/30:.2f}s 已有原声，试听是否重复叠加，补充用途或删减')
        if peak<0 or peak>=n:raise ValueError('音效事件超出成片')
        if c.get('event'):
            pair=(c['event'],str(c.get('asset',c.get('file',''))))
            frame=round(c['at']*30)
            if any(abs(frame-t)<5 for t in by_event.setdefault(pair,[])):notes.append('同一事件紧邻重复同一采样，检查音效叠加')
            by_event[pair].append(frame)
    return list(dict.fromkeys(notes))

def checklist(run):
    items=[]
    for row in json.loads((run/'results.json').read_text(encoding='utf8')):
        if row.get('error') or not row.get('opposite'):raise ValueError('需要完整双版')
        plan=json.loads((Path(row['output'])/'plan.json').read_text(encoding='utf8'))
        data=validate(plan)
        for k in ['output','opposite']:
            file=Path(row[k])/'review.mp4'
            items.append(dict(id=row['id'],version=k,file=str(file),sha256=sha(file),
                              windows=data['windows'],retained=data['retained'],
                              no_flags=None,no_english_overlays=None,no_branding=None,sound_ok=None))
    if not items:raise ValueError('空清单')
    return items

def verify_review(run):
    f=run/'final-review.json'
    if not f.exists():raise ValueError('交付前运行 safety.py 并实际检查双版，缺少 final-review.json')
    actual=json.loads(f.read_text(encoding='utf-8-sig'))
    expected=checklist(run)
    if not isinstance(actual,list) or len(expected)!=len(actual):raise ValueError('复核数量不符')
    for a,e in zip(actual,expected):
        if any(a.get(k)!=e[k] for k in ('id','version','sha256','file')):
            raise ValueError('成片变更，需重新复核')
        for k in ('no_flags','no_english_overlays','no_branding','sound_ok'):
            if a.get(k) is not True:raise ValueError(f"{e['id']} {e['version']} 复核未通过 {k}")

def sheets(run,rows):
    """Inspect boundaries and key intervals; these sheets are not automatic clearance."""
    from PIL import Image,ImageDraw
    dest=Path(tempfile.mkdtemp(prefix='scan-',dir=run))
    for idx,item in enumerate(rows,1):
        file=item['file']
        w,h,n=map(int,subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
            '-show_entries','stream=width,height,nb_frames','-of','csv=p=0',file]).split(b','))
        width,height=(216,384) if h>w else (384,216)
        frames=set(range(0,n,15))|{n-1}
        for box in item['windows']:
            a,b=box['start'],box['end']
            frames.update([a-1,a,a+1,b-2,b-1,b])
            frames.update(range(a,b,3 if box['kind']=='flag' else 8))
        frames=sorted(i for i in frames if 0<=i<n)
        columns=4 if h>w else 3
        with subprocess.Popen(['ffmpeg','-v','error','-nostdin','-i',file,'-vf',f'scale={width}:{height}',
            '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE) as rd:
            k=0
            for fi in range(n):
                data=rd.stdout.read(width*height*3)
                if len(data)!=width*height*3:raise ValueError('解码帧数不足')
                if k>=len(frames) or fi!=frames[k]:continue
                slot=k%(columns*4)
                if not slot:
                    board=Image.new('RGB',(columns*width,math.ceil(min(columns*4,len(frames)-k)/columns)*(height+20)),'#132231')
                x,y=slot%columns*width,slot//columns*(height+20)
                board.paste(Image.frombytes('RGB',(width,height),data),(x,y))
                ImageDraw.Draw(board).text((x+3,y+height+2),f'{fi} | {fi/30:.2f}s',fill='white')
                if slot==columns*4-1 or k==len(frames)-1:
                    board.save(dest/f'{idx:03}-{k//(columns*4)+1:02}.jpg',quality=94)
                k+=1
            if rd.wait() or k!=len(frames):raise ValueError('画面检查未完成')
    return dest

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('run',type=Path)
    ap.add_argument('--sheets',action='store_true')
    args=ap.parse_args()
    rows=checklist(args.run)
    target=args.run/'final-review.json'
    if not target.exists():
        with target.open('x',encoding='utf8') as fp:json.dump(rows,fp,ensure_ascii=False,indent=2)
    if args.sheets:print(sheets(args.run,rows))
    print(target,len(rows),'待逐条复核。脚本不自动认定旗帜、文字或声音。')
