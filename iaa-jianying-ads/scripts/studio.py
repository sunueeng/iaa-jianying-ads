"""Build one immutable local review version from an edit decision list. Never launch Jianying."""
from pathlib import Path
import sys,json,subprocess as sp,argparse,uuid,time,math,shutil
from PIL import Image,ImageFont
from effects import apply
import safety
from check import inspect
WARN='相关场景需达到一定关卡/条件，触发相关支线/奖励玩法'
def run(*args,cwd=None):
    sp.run(['ffmpeg','-nostdin','-v','error','-n',*map(str,args)],cwd=cwd,check=True)
def stamp(f):return f'{f//108000}:{f//1800%60:02}:{(f%1800)/30:05.2f}'
def us(f):return round(f*1000000/30)
def path(base,name):
    f=(base/name).resolve()
    if not f.is_file():raise FileNotFoundError(f)
    return f

def shot(s,base,dest,w,h):
    source=path(base,s['file']); n=s['frames']; speed=s.get('speed',1.)
    if speed<=0 or n<=0:raise ValueError('invalid shot duration or speed')
    effects=safety.masks(s,w,h)+s.get('effects',[])
    for e in effects:
        if not 0<=e['start']<e['end']<=n:raise ValueError(e)
    vf=f'setpts=(PTS-STARTPTS)/{speed},fps=30,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1'
    src=['-threads','2','-ss',str(s['in']),'-i',str(source),'-vf',vf,'-frames:v',str(n),'-an']
    enc=['-c:v','libx264','-pix_fmt','yuv420p','-threads','4','-preset','veryfast','-crf','15',str(dest)]
    if not effects:run(*src,*enc)
    else:
        prefix=['ffmpeg','-nostdin','-v','error','-n']
        with sp.Popen(prefix+src+['-pix_fmt','rgb24','-f','rawvideo','-'],stdout=sp.PIPE) as rd:
            with sp.Popen(prefix+['-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r','30','-i','-']+enc,stdin=sp.PIPE) as wr:
                try:
                    for i in range(n):
                        rgb=rd.stdout.read(w*h*3)
                        if len(rgb)!=w*h*3:raise ValueError(f'{source} too short at frame {i}')
                        if any(e['start']<=i<e['end'] for e in effects):
                            rgb=apply(Image.frombytes('RGB',(w,h),rgb),i,effects).tobytes()
                        wr.stdin.write(rgb)
                finally:
                    wr.stdin.close();rd.stdout.close()
                if wr.wait() or rd.wait():raise RuntimeError('video pipeline failed')
    frames=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames','-of','csv=p=0',str(dest)])
    if int(frames)!=n:raise ValueError(f'{source} expected {n}, got {frames}')

# ASS uses BGR. Draft text uses RGB.
STYLES={
 'body':('FFFFFF',0,''),
 'hit':('20DEFF',5,r'\fscx90\fscy90\t(0,110,\fscx100\fscy100)'),
 'question':('FFE679',3,r'\frz-3\t(0,180,\frz0)'),
 'payoff':('84FF91',4,r'\fad(65,80)\bord5\shad2'),
 'oops':('8290FF',3,r'\fscy115\t(0,170,\fscy100)'),
 'guide':('FFF4D1',0,r'\fad(80,60)\bord5')}
STYLES.update({
 'smash':('36D9FF',7,r'\bord5\3c&H1E142B&\4c&H243EB5&\xshad3\yshad5\fscx84\fscy85\t(0,88,\fscx105\fscy108)\t(88,182,\fscx100\fscy100)'),
 'snap':('F3FF54',5,r'\bord4\3c&H341D0B&\4c&H956000&\yshad4\fsp4\t(0,155,\fsp0)'),
 'lime':('71FFBE',6,r'\3c&H231B10&\bord5\4c&H344D13&\shad3\fscy78\t(0,125,\fscy108)\t(125,210,\fscy100)'),
 'comic':('AFA1FF',5,r'\3c&H2A122F&\bord5\4c&H76165A&\shad3\fscx76\fscy115\t(0,110,\fscx103\fscy95)\t(110,205,\fscx100\fscy100)')})
def role(c):
    return c.get('role','hit' if c.get('hot') else 'body')

def caption_file(plan,base,folder,w,h,n):
    font=path(base,plan['font'])
    face=ImageFont.truetype(str(font),48).getname()[0]
    fonts=folder/'fonts';fonts.mkdir()
    shutil.copyfile(font,fonts/('caption'+font.suffix))
    accent=path(base,plan.get("accent_font",plan["font"]))
    accent_face=ImageFont.truetype(str(accent),48).getname()[0]
    if accent!=font:shutil.copyfile(accent,fonts/("accent"+accent.suffix))
    size=48 if h>w else 39
    sub_y=round(h*.76)
    lines=['[Script Info]','ScriptType: v4.00+',f'PlayResX: {w}',f'PlayResY: {h}','ScaledBorderAndShadow: yes',
        '[V4+ Styles]','Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding',
        f'Style: Body,{face},{size},&H00FFFFFF,&H00FFFFFF,&H0020110D,&H66000000,0,0,0,0,100,100,0,0,1,4,1,5,0,0,0,1',
        '[Events]','Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text']
    def add(a,b,y,style,text):
        if any(ch in text for ch in '{}\\\r\n'):raise ValueError('plain single-line captions required')
        lines.append(f'Dialogue: 0,{stamp(a)},{stamp(b)},Body,,0,0,0,,{{\\pos({w//2},{y})\\q2{style}}}{text}')
    if h>w:add(0,n,h-18,r'\fs20\bord2\shad0',WARN)
    last=0
    for c in plan['captions']:
        a,b,text=c['start'],c['end'],c['text']
        if not (last<=a<b<=n and text.strip()):raise ValueError(c)
        last=b
        color,extra,anim=STYLES[role(c)]
        use_alt=role(c) not in ('body','guide') and accent!=font
        fontfile=accent if use_alt else font
        name=accent_face if use_alt else face
        s=size+extra
        width=plan.get('_game_width',w)
        min_size=23 if width<w else size-4
        word=c.get('emphasis')
        special=role(c) in ('smash','snap','lime','comic')
        def measure(sz):
            main=ImageFont.truetype(str(font),min(sz,size))
            accent_type=ImageFont.truetype(str(fontfile),sz)
            if special and word:
                before,_,after=text.partition(word)
                return main.getlength(before+after)+accent_type.getlength(word)*1.06+len(word)*4
            return accent_type.getlength(text)*(1.06 if special else 1)+(4*len(text) if role(c)=='snap' else 0)
        while s>=min_size and measure(s)>width*.88:s-=1
        if s<min_size:raise ValueError('split caption: '+text)
        if width<w:c['_fit_scale']=s/(size+extra)
        ypos=float(c.get('y',.76))
        if not .18<=ypos<=.89:raise ValueError('subtitle outside safe area')
        style=rf'\fn{name}\fs{s}\c&H{color}&'+anim
        word=c.get('emphasis')
        if word:
            if word not in text:raise ValueError('keyword absent: '+word)
            if any(x in text for x in '{}\\\r\n'):raise ValueError('plain captions only')
            prefix,_,suffix=text.partition(word)
            if special:
                # Lay out the full phrase once. Only the accent run receives transforms.
                neutral=rf'\rBody\fn{face}\fs{min(s,size)}\c&HFFFFFF&'
                accent_style=rf'\rBody\fn{name}\fs{s}\c&H{color}&'+anim
                tag=rf'{{\pos({w//2},{round(h*ypos)})\q2{neutral}}}'
                lines.append(f'Dialogue: 0,{stamp(a)},{stamp(b)},Body,,0,0,0,,{tag}{prefix}{{{accent_style}}}{word}{{{neutral}}}{suffix}')
                continue
            style+=r'\c&HFFFFFF&'
            accent_color=color if color!='FFFFFF' else '20DEFF'
            lines.append(f'Dialogue: 0,{stamp(a)},{stamp(b)},Body,,0,0,0,,{{\\pos({w//2},{round(h*ypos)})\\q2{style}}}{prefix}{{\\c&H{accent_color}&}}{word}{{\\c&HFFFFFF&}}{suffix}')
        else:add(a,b,round(h*ypos),style,text)
    (folder/'subs.ass').write_text('\n'.join(lines)+'\n',encoding='utf8')

def cue_start(c):
    # Align audible peak, not leading silence, to the visual event.
    start=round(c['at']*30)-int(c.get('peak_frame',0))
    if not 0<=start or not 0<=c.get('peak_frame',0)<c['frames']:
        raise ValueError('adjust effect trim or peak_frame')
    return start

def mix(plan,base,folder,n):
    safety.validate(plan,base)
    sec=n/30; tracks=[]
    for name,key in [('voice','voice'),('music','bgm')]:
        f=path(base,plan[key])
        start=plan.get('bgm_in',0) if key=='bgm' else 0
        length=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(f)]))
        if key=='voice' and (length>sec+.04 or length<sec-1.5):raise ValueError('retime narration and captions before rendering')
        if key=='bgm' and length<start+sec-.04:raise ValueError('music too short')
        audio='aresample=48000,apad'
        if key=='bgm':audio+=f',afade=t=in:d=0.1,afade=t=out:st={max(0,sec-.75)}:d=0.75'
        if key=='bgm':
            for a,b,db in plan.get('music_dips',[]):
                if not (0<=a<b<=n and -12<=db<=0):raise ValueError('music dip outside bounds')
                ramp=min(.12,(b-a)/90)
                audio+=f",volume='1-{1-10**(db/20)}*clip(min((t-{a/30})/{ramp},({b/30}-t)/{ramp}),0,1)':eval=frame"
        target=folder/(name+'.wav')
        run('-ss',start,'-i',f,'-vn','-af',audio,'-t',sec+.1,'-ar',48000,'-ac',2,target)
        tracks.append((name,target,0,n,-8 if key=='bgm' else 0))
    tracks.extend(safety.extract(plan,base,folder,run))
    args=[];filters=[]
    for i,c in enumerate(plan['sfx']):
        start=cue_start(c);dur=min(n-start,c['frames'])
        if dur<1 or start<0:raise ValueError(c)
        f=path(base,c['file']);target=folder/f'cue{i}.wav'
        run('-ss',c.get('in',0),'-i',f,'-vn','-af',f'apad,afade=t=out:st={max(0,dur/30-.025)}:d=0.025','-t',dur/30+.06,'-ar',48000,'-ac',2,target)
        tracks.append(('cue',target,start,dur,c['db']))
    for i,(_,f,a,d,db) in enumerate(tracks):
        args+=['-i',f]
        filters.append(f'[{i}:a]atrim=end_sample={d*1600},volume={db}dB,adelay={a*1600}S:all=1[a{i}]')
    filters.append(''.join(f'[a{i}]' for i in range(len(tracks)))+f'amix=inputs={len(tracks)}:normalize=0,alimiter=limit=0.93:latency=1,atrim=end_sample={n*1600}[a]')
    run(*args,'-filter_complex',';'.join(filters),'-map','[a]',folder/'mix.wav')
    return tracks

def draft(folder,plan,w,h,n,tracks):
    import pyJianYingDraft as d
    name='IAA-'+uuid.uuid4().hex[:10]
    s=d.DraftFolder(str(folder)).create_draft(name,w,h,allow_replace=False)
    def track(kind,key):s.append_track(d.TrackSpec(kind,key))
    track(d.TrackType.video,'镜头');track(d.TrackType.text,'口播字幕')
    a=0
    for j,clip in enumerate(plan['shots']):
        end=a+clip['frames'];length=us(end)-us(a)
        s.add_segment(d.VideoSegment(str(folder/f'shot{j}.mp4'),d.Timerange(us(a),length),source_timerange=d.Timerange(0,length),volume=0),'镜头')
        a=end
    def title(text,a,b,y,size,color,key,font_name="兰亭圆"):
        s.add_segment(d.TextSegment(text,d.Timerange(us(a),us(b)-us(a)),font=getattr(d.FontType,font_name),style=d.TextStyle(size=size,align=1,bold=True,color=color),border=d.TextBorder(),clip_settings=d.ClipSettings(transform_y=y)),key)
    if h>w:
        track(d.TrackType.text,'提示');title(WARN,0,n,-.973,4.6,(1,1,1),'提示')
    for c in plan['captions']:
        bgr,extra,_=STYLES[role(c)]
        rgb=tuple(x/255 for x in bytes.fromhex(bgr)[::-1])
        face=plan.get('draft_font','兰亭圆')
        if role(c) not in ('body','guide'):face=plan.get('draft_accent_font',face)
        title(c['text'],c['start'],c['end'],1-2*c.get('y',.76),(11+extra*.4)*c.get('_fit_scale',1),rgb,'口播字幕',face)
    ends={}
    for key,f,a,dur,db in sorted(tracks,key=lambda item:item[2]):
        if key=='cue':
            k=1
            while ends.get('音效'+str(k),0)>a:k+=1
            key='音效'+str(k)
        if key not in ends:track(d.TrackType.audio,key)
        ends[key]=a+dur;length=us(a+dur)-us(a)
        s.add_segment(d.AudioSegment(str(f),d.Timerange(us(a),length),source_timerange=d.Timerange(0,length),volume=10**(db/20)),key)
    s.save()
    content=folder/name/'draft_content.json'
    data=json.loads(content.read_text(encoding='utf8'));data['id']=str(uuid.uuid4()).upper()
    content.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    meta=content.with_name('draft_meta_info.json')
    m=json.loads(meta.read_text(encoding='utf8'))
    now=int(time.time()*1e6)
    m.update(draft_id=data['id'],draft_name=name,draft_root_path=folder.as_posix(),draft_fold_path=content.parent.as_posix(),tm_duration=us(n),tm_draft_create=now,tm_draft_modified=now)
    meta.write_text(json.dumps(m,ensure_ascii=False),encoding='utf8')
    print(content.parent)

def pacing(plan):
    shots=plan['shots']
    n=sum(s['frames'] for s in shots)
    speech=plan.get('speech_spans',[])
    if len(shots)>1 and not speech:
        raise ValueError('多镜头先实听并填写 speech_spans，勿按字幕切分')
    spans=speech+plan.get('action_spans',[])
    for a,b in spans:
        if not 0<=a<b<=n:raise ValueError('语意或动作时间越界')
    cuts=[];slow=[];warnings=[];pos=0
    for j,s in enumerate(shots):
        if j and s.get('continuous') is not True:
            cuts.append(pos)
            if any(a<pos<b for a,b in plan.get('action_spans',[])):
                raise ValueError(f'第 {pos} 帧会打断关键动作，保留操作到结果')
            if any(a<pos<b for a,b in speech) and not str(s.get('bridge_reason') or '').strip():
                warnings.append(f'{pos/30:.2f} 秒口播跨镜，实听自然可保留，勿按字切镜')
        speed=s.get('speed',1)*s.get('source_speed',1)
        if not math.isfinite(speed) or speed<=0:raise ValueError('速度参数无效')
        if speed<1:
            if not str(s.get('slow_reason') or '').strip():
                raise ValueError(f'第 {j+1} 段慢放缺少强调目标，优先恢复原速')
            slow.append((pos,s['frames']))
        pos+=s['frames']
    if len(slow)>1 or any(d>30 for _,d in slow):
        warnings.append(f'慢放频率或时长需复核，优先恢复原速 {slow}')
    for a,b in zip(cuts,cuts[2:]):
        if b-a<150:warnings.append(f'{a/30:.2f} 秒起切镜密集，请合并并实听')
    for c in plan.get('captions',[]):
        if c['end']-c['start']<12 or len(c['text'])*30>9*(c['end']-c['start']):
            warnings.append(f"字幕过快 {c['start']/30:.2f}s {c['text']}")
    starts=sorted(round(c['at']*30) for c in plan.get('sfx',[]))
    for a,b in zip(starts,starts[2:]):
        if b-a<12:warnings.append(f'音效过密 {a/30:.2f}s')
    caps=plan.get('captions',[])
    strong=[c for c in caps if role(c) not in ('body','guide')]
    if len(caps)>=5 and len(strong)>.42*len(caps):warnings.append('强调字幕过多，保留反转和落点，恢复普通叙述')
    if any(c['start']-a['start']<60 for a,b,c in zip(strong,strong[1:],strong[2:])):
        warnings.append('两秒内三次字效，合并为一次关键词强调')
    busy=[];clock=0
    for shot in shots:
        for e in shot.get('effects',[]):
            if e['kind'] in ('focus','push','recoil','impact','speedlines','sparks'):
                busy.append((clock+e['start'],clock+e['end']))
        clock+=shot['frames']
    if any(sum(a<=f<b for a,b in busy)>=3 for f,_ in busy):warnings.append('多层强效果同时出现，保留主动作')
    if caps and len(shots)>1 and not plan.get('action_spans'):warnings.append('复核操作到反馈的连续性，补全动作区间')
    return warnings

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('plan',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--draft',action='store_true')
    args=p.parse_args();base=args.plan.resolve().parent
    plan=json.loads(args.plan.read_text(encoding='utf-8-sig'))
    from provenance import verify
    verify(plan,base)
    from doctor import require_local
    require_local(args.output.resolve().parent,args.draft)
    if plan['orientation'] not in ('vertical','horizontal'):raise ValueError('orientation')
    w,h=(720,1280) if plan['orientation']=='vertical' else (1280,720)
    if not plan['shots'] or not plan['captions']:raise ValueError('empty edit')
    n=sum(s['frames'] for s in plan['shots'])
    safety.validate(plan,base)
    for message in pacing(plan)+safety.sound_review(plan):print(message,file=sys.stderr)
    folder=args.output.resolve();folder.mkdir(parents=True,exist_ok=False)
    shutil.copy2(args.plan,folder/'plan.json')
    caption_file(plan,base,folder,w,h,n)
    tracks=mix(plan,base,folder,n)
    for j,s in enumerate(plan['shots']):shot(s,base,folder/f'shot{j}.mp4',w,h)
    (folder/'list.txt').write_text(''.join(f'file shot{j}.mp4\n' for j in range(len(plan['shots']))))
    run('-f','concat','-safe',0,'-i','list.txt','-i','mix.wav','-vf','ass=subs.ass:fontsdir=fonts','-map','0:v','-map','1:a','-r','30','-t',n/30,'-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast','-crf','15','-threads',4,'-c:a','aac','-b:a','224k','-movflags','+faststart','review.mp4',cwd=folder)
    report=inspect(folder/'review.mp4',plan['orientation'])
    print(json.dumps(report,ensure_ascii=False))
    if report['errors'] or report['frames']!=n:raise ValueError('media validation failed')
    if args.draft:draft(folder,plan,w,h,n,tracks)
if __name__=='__main__':main()



