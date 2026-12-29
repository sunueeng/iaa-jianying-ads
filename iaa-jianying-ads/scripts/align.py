"""Prepare a local pair using reviewed speech, node SRT and editor-specified single-line breaks."""
from pathlib import Path
import argparse, re, subprocess as sp, tempfile, math, json
import numpy as np
from workbench import load_job, read, write, receipt
from provenance import norm

def seconds(value):
    h,m,s=re.split(':',value.replace(',','.'))
    return int(h)*3600+int(m)*60+float(s)

def parse_srt(text,script):
    result=[]
    for block in re.split(r'\n[ \t]*\n',text.replace('\r','').strip()):
        lines=block.splitlines()
        if lines and lines[0].strip().isdigit():lines=lines[1:]
        match=re.fullmatch(r'\s*(\d+:[0-5]\d:[0-5]\d[,.]\d{1,3})\s*-->\s*(\d+:[0-5]\d:[0-5]\d[,.]\d{1,3})\s*',lines[0] if lines else '')
        if not match:raise ValueError('SRT 时间格式不正确')
        a,b=map(seconds,match.groups())
        if a>=b or (result and a<result[-1][1]-.001):raise ValueError('字幕时间重叠或倒序')
        line=norm(''.join(lines[1:]))
        if line:result.append((a,b,line))
    if not result or ''.join(x[2] for x in result)!=norm(script):
        raise ValueError('工作台字幕与本稿不符。先核对原单或按实听另存校准字幕，不重投')
    return result

def align(y,parts,captions,bed,keep_pauses=False):
    if any(not norm(t) for t in captions) or ''.join(map(norm,captions))!=''.join(c for a,b,c in parts):
        raise ValueError('断句文件缺字、改稿或含空行')
    if not len(y) or not np.all(np.isfinite(y)) or parts[-1][1]>len(y)/48000+.25:
        raise ValueError('音频长度与字幕不符')
    # Work on 10 ms blocks. Preserve all voiced frames and breathing room on both sides.
    y=np.pad(y,(0,(-len(y))%480))
    vol=np.sqrt(np.mean(y.reshape(-1,480)**2,axis=1))
    active=np.flatnonzero(vol>.005)
    if not len(active):raise ValueError('配音没有可辨认信号')
    gaps=[(int(active[i]+1),int(active[i+1])) for i in np.flatnonzero(np.diff(active)>15)]
    keep=np.ones(len(vol),dtype=bool)
    if not keep_pauses and len(y)>32*48000:
        keep[:max(0,active[0]-7)]=False
        keep[active[-1]+14:]=False
        for a,b in gaps:
            if b-a>37:keep[a+15:b-18]=False
    trimmed=y.reshape(-1,480)[keep].ravel()
    length=len(trimmed)/48000
    goal=min(31.8,max(28.2,bed+.25))
    frames=round(min(length+.22,goal)*30)
    speed=max(1.,length/(frames/30-.22))
    if speed>1.20:
        frames=math.ceil((length/1.20+.22)*30)
        speed=length/(frames/30-.22)
    if frames>1500:raise ValueError('语音过长，先复核口播，不能截断结尾')
    ratio=bed/(frames/30+.10)
    if ratio<.92:raise ValueError('音乐不够长，请按乐句另行剪接复听，不自动重发')
    timeline=np.cumsum(keep)/100/speed
    def at(t):return min(frames,round(30*float(timeline[min(len(timeline)-1,max(0,round(t*100)))])))
    word=[];spans=[]
    for a,b,line in parts:
        x0,x1=int(a*100),min(int(b*100),len(vol))
        if x0>=x1 or at(a)>=at(b):raise ValueError('字幕时间超出有效语音，请复核')
        # Vary reading time by vocal activity inside the platform's phrase boundaries.
        weights=np.cumsum(np.where(vol[x0:x1]>.009,1.,.28))
        word.extend(np.interp(np.arange(len(line))*weights[-1]/len(line),weights,np.arange(x0,x1))/100)
        spans.append([at(a),at(b)])
    out=[];offset=0
    for line in captions:
        t=word[offset];offset+=len(norm(line))
        candidates=[(b-5)/100 for a,b in gaps if abs(b/100-t)<.20]
        if candidates:t=min(candidates,key=lambda v:abs(t-v))
        start=at(t) if out else 0
        if out:
            start=max(start,out[-1]['start']+13)
            out[-1]['end']=start
        if start>=frames:raise ValueError('断句太密，合并短句后重试')
        out.append(dict(start=start,end=frames,text=line,y=.809))
    return trimmed,dict(frames=frames,seconds=frames/30,voice_tempo=speed,bed_tempo=min(ratio,1.05) if ratio<1.09 else 1.,
        speech_spans=spans,captions=out,removed_quiet_seconds=round(float((~keep).sum())/100,2))

def prepare(root,num,srt,lines,keep_pauses=False):
    job=load_job(root,num)
    proof=read(root/(num+'.receipt.json'))
    expected=receipt(root,job,proof['transcript'])
    if any(proof.get(k)!=v for k,v in expected.items()):raise ValueError('请复核试听记录和两轨原件')
    parts=parse_srt(srt.read_text('utf-8-sig'),job['speech']['input'])
    caps=[t.strip() for t in lines.read_text('utf-8-sig').strip().splitlines()]
    raw=sp.check_output(['ffmpeg','-nostdin','-v','error','-i',str(root/proof['raw_voice']),'-ac','1','-ar','48000','-f','f32le','-'])
    bed_file=root/proof['raw_music']
    bed=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(bed_file)]))
    pcm,settings=align(np.frombuffer(raw,'<f4'),parts,caps,bed,keep_pauses)
    dst=Path(tempfile.mkdtemp(dir=root,prefix=num+'-aligned-'))
    dur=settings['seconds']
    for key,inp,gain,tempo,limit in [
        ('voice',['-f','f32le','-ar','48000','-ac','1','-i','pipe:0'],'highpass=f=65,loudnorm=I=-16:TP=-2.5:LRA=8',settings['voice_tempo'],dur),
        ('bgm',['-i',str(bed_file)],'loudnorm=I=-19:TP=-2.7:LRA=8',settings['bed_tempo'],dur+.1)]:
        target=dst/(key+'.wav')
        fx=f'atempo={tempo:.7f},{gain},aresample=48000,apad'
        sp.run(['ffmpeg','-nostdin','-v','error','-n',*inp,'-vn','-af',fx,'-t',str(limit),'-ac','2',str(target)],
               input=pcm.astype('<f4').tobytes() if key=='voice' else None,check=True)
        settings[key]=str(target)
    write(dst/'settings.json',settings)
    return dst/'settings.json'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path);p.add_argument('--id',required=True)
    p.add_argument('--lines',type=Path,required=True);p.add_argument('--srt',type=Path)
    p.add_argument('--keep-pauses',action='store_true')
    a=p.parse_args()
    print(prepare(a.work.resolve(),a.id,a.srt or a.work/(a.id+'.srt'),a.lines,a.keep_pauses))
