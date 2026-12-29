"""Local scene index, opening selection and visual overlap review. Python 3.11+."""
from pathlib import Path
import argparse, hashlib, itertools, json, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw

RATE=3
VERSION='v15a'
def write(file,value):
    file.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')
def digest(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def sample(file,work):
    file=Path(file).resolve(strict=True)
    key=digest(file)
    cache=Path(work)/'visual-cache';cache.mkdir(parents=True,exist_ok=True)
    dest=cache/f'{VERSION}-{key}.npz'
    if dest.exists():
        try:
            with np.load(dest,allow_pickle=False) as data:
                return key,data['frames'],float(data['duration'])
        except (ValueError,KeyError,EOFError,OSError):pass
    duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(file)]))
    if not np.isfinite(duration) or duration<=0:raise ValueError('bad duration')
    if duration>600:raise ValueError('单段超过 10 分钟，请先按自然场景拆分并保留原时间偏移')
    buf=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','2','-i',str(file),'-map','0:v:0','-an',
        '-vf',f'fps={RATE}:round=up,scale=48:48:flags=area','-pix_fmt','rgb24','-f','rawvideo','-'])
    frames=np.frombuffer(buf,np.uint8).reshape(-1,48,48,3)
    if not len(frames):raise ValueError('no frames')
    with tempfile.NamedTemporaryFile(dir=cache,delete=False) as fp:
        np.savez_compressed(fp,frames=frames,duration=duration)
    Path(fp.name).replace(dest)
    return key,frames,duration

def feature(frames):
    # Exclude HUD and lower caption bands. Compare both colour and standardized detail.
    pixels=frames[:,5:33,2:46].astype('float32')
    small=pixels.reshape(len(frames),14,2,22,2,3).mean(axis=(2,4))
    gray=small.mean(axis=3).reshape(len(frames),-1)
    centered=gray-gray.mean(axis=1,keepdims=True)
    diff=np.diff(gray.reshape(-1,14,22),axis=2).reshape(len(frames),-1)
    def norm(v):return v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),.001)
    return np.concatenate([norm(centered)*.8,norm(diff)*.6],axis=1),small.reshape(len(frames),-1),gray.std(axis=1)

def similar(a,b):
    x,c,std=a;y,d,std2=b
    corr=np.einsum('ik,jk->ij',x,y)
    mse=np.maximum(0,((c*c).sum(1)[:,None]+(d*d).sum(1)[None,:]-2*np.einsum('ik,jk->ij',c,d))/c.shape[1])
    return ((corr>.86)&(mse<27**2)|(mse<7**2)) & (std[:,None]>6)&(std2[None,:]>6)

def compare(a,b,same=False):
    matrix=similar(a,b)
    if same:
        return dict(flags=['相同文件','前三秒近似'],coverage=1.,longest=round(len(matrix)/RATE,2),examples=[[0,0,round(len(matrix)/RATE,2)]])
    na,nb=matrix.shape
    spans=[]
    for shift in range(-na+1,nb):
        seq=matrix.diagonal(shift)
        if len(seq)<RATE:continue
        bounds=np.flatnonzero(np.diff(np.r_[False,seq,False]))
        for start,end in zip(bounds[::2],bounds[1::2]):
            if end-start>=RATE:
                spans.append((int(end-start),int(start+max(0,-shift)),int(start+max(0,shift))))
    used_a=np.zeros(na,bool);used_b=np.zeros(nb,bool);examples=[]
    for n,i,j in sorted(spans,key=lambda z:(-z[0],abs(z[1]-z[2]))):
        if used_a[i:i+n].any() or used_b[j:j+n].any():continue
        used_a[i:i+n]=True;used_b[j:j+n]=True
        if len(examples)<3:examples.append([round(x/RATE,2) for x in (i,j,n)])
    opening=matrix[:RATE*3,:RATE*3]
    head=opening.diagonal()
    opening_match=len(head)>=RATE and head.mean()>=.66
    coverage=float(used_a.sum()/min(na,nb))
    longest=examples[0][2] if examples else 0
    flags=[]
    if same:flags.append('相同文件')
    if bool(matrix[0,0]):flags.append('开场采样近似')
    if opening_match:flags.append('前三秒近似')
    if longest>=2 or coverage>=.25:flags.append('连续画面复用')
    return dict(flags=flags,coverage=round(coverage,3),longest=longest,examples=examples)

def comparisons(entries):
    issues=[]
    for (a,ka,fa),(b,kb,fb) in itertools.combinations(entries,2):
        r=compare(fa,fb,ka==kb)
        if r['flags']:issues.append(dict(a=a,b=b,**r))
    return sorted(issues,key=lambda r:-r['coverage'])

def scene_index(frames,duration):
    gray=frames.astype('float32').mean(3)
    motion=np.r_[0,np.abs(np.diff(gray,axis=0)).mean((1,2))]
    level=max(26,float(np.median(motion)*3))
    cuts=[0]
    for j in range(1,len(gray)-1):
        if j-cuts[-1]>=RATE and motion[j]>level and motion[j]>=max(motion[j-1],motion[j+1]):
            cuts.append(j)
    cuts.append(len(gray))
    regions=[]
    for a,b in zip(cuts,cuts[1:]):
        for start in range(a,b,RATE*5):
            end=min(b,start+RATE*5)
            m=motion[start+1:end]
            activity=float(np.mean(m)) if len(m) else 0
            clarity=float(gray[start:end].std(axis=(1,2)).mean())
            frozen=float((m<1.4).mean()) if len(m) else 1
            score=round(45*min(activity/17,1)+35*min(clarity/58,1)+20*(1-frozen)-min(25,max(0,activity-30)))
            regions.append(dict(start=round(start/RATE,3),end=round(min(duration,end/RATE),3),
                peak=round((start+1+int(np.argmax(m)))/RATE,3) if len(m) else round(start/RATE,3),
                score=score,activity=round(activity,1),still_fraction=round(frozen,2),
                boundary=bool(start==a),review='疑似静止或尾板' if frozen>.65 else '核对玩法与动作前后'))
    return regions

def index(files,work,limit=10):
    if not files:raise ValueError('empty file list')
    work.mkdir(parents=True,exist_ok=True)
    candidates=[];items=[]
    for i,file in enumerate(files):
        key,frames,seconds=sample(file,work)
        windows=scene_index(frames,seconds)
        items.append(dict(file=str(file.resolve()),source=key,seconds=seconds,segments=windows))
        for w in sorted(windows,key=lambda r:-r['score'])[:max(3,limit)]:
            if w['end']-w['start']<1:continue
            if w['still_fraction']>.85:continue
            t=max(w['start'],min(w['end']-3,w['peak']-1))
            a=round(t*RATE);clip=frames[a:a+RATE*3]
            if len(clip)>=RATE:candidates.append((w['score'],i,a,feature(clip)))
    picks=[];counts={}
    while candidates and len(picks)<limit:
        best=max(range(len(candidates)),key=lambda j:candidates[j][0]-20*counts.get(candidates[j][1],0))
        score,i,a,feat=candidates.pop(best)
        if any((items[i]['source']==items[o]['source'] and abs(a-b)<RATE*3) or compare(feat,ft)['coverage']>=.5 for _,o,b,ft in picks):continue
        picks.append((score,i,a,feat));counts[i]=counts.get(i,0)+1
    board=Image.new('RGB',(660,((max(1,len(picks))+3)//4)*172),'#141a24')
    summary=[]
    for j,(score,i,a,_) in enumerate(picks):
        start=round(a/RATE,3);row=items[i];name=f'S{i+1:02} {start:.1f}s  {score}'
        summary.append(dict(source=i+1,start=start,score=score))
        data=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-ss',str(start),'-i',row['file'],'-frames:v','1',
            '-vf','scale=158:138:force_original_aspect_ratio=decrease,pad=158:138:(ow-iw)/2:(oh-ih)/2','-f','rawvideo','-pix_fmt','rgb24','-'])
        x=j%4*165;y=j//4*172
        board.paste(Image.frombytes('RGB',(158,138),data),(x,y))
        ImageDraw.Draw(board).text((x+4,y+142),name,fill='white')
    report=Path(tempfile.mkdtemp(prefix='index-',dir=work))
    board.save(report/'openings.jpg',quality=90)
    write(report/'shots.json',dict(sources=items,openings=summary,requested=limit))
    return report,len(picks)

def overlap(job,base,read,hash_file):
    timeline=[]
    for row in job['items']:
        f=base/row['edit'];plan=read(f);clock=0;events=[]
        for shot in plan['shots']:
            origin=shot.get('origin')
            if origin:
                src=(f.parent/origin['file']).resolve()
                a,b=sorted([float(origin['in']),float(origin['out'])])
            else:
                src=(f.parent/shot['file']).resolve()
                a=float(shot['in']);b=a+shot['frames']/30*shot.get('speed',1)
            if a<0 or b<=a:raise ValueError('bad source span')
            events.append((hash_file(src),a,b,clock))
            clock+=shot['frames']/30
        timeline.append((row['id'],events))
    pairs=[]
    for (a,left),(b,right) in itertools.combinations(timeline,2):
        matches=[]
        for ka,s,e,t in left:
            for kb,x,y,u in right:
                common=min(e,y)-max(s,x)
                if ka==kb and common>=.5:
                    matches.append(dict(source=ka[:12],source_seconds=[round(max(s,x),3),round(min(e,y),3)],
                        shot_starts=[round(t,3),round(u,3)],both_open=t<3 and u<3))
        if matches:pairs.append(dict(a=a,b=b,matches=matches))
    return pairs

def rendered(records,work):
    entries=[]
    for name,file in records:
        if float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(file)]))>120:raise ValueError('compare 用于 120 秒内的单条成片')
        key,frames,_=sample(file,work)
        entries.append((name,key,feature(frames)))
    return comparisons(entries)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['index','compare']);ap.add_argument('workspace',type=Path)
    ap.add_argument('files',nargs='+',type=Path);ap.add_argument('--count',type=int,default=10)
    args=ap.parse_args()
    if args.mode=='index':
        if args.count<1:ap.error('count must be positive')
        print(index(args.files,args.workspace,args.count))
    else:
        if len(args.files)<2:ap.error('provide at least two native videos')
        flags=rendered([(f'{j+1}:{p.name}',p) for j,p in enumerate(args.files)],args.workspace)
        report=Path(tempfile.mkdtemp(prefix='compare-',dir=args.workspace))/'visual.json'
        write(report,flags);print(report,len(flags))
        if flags:raise SystemExit(2)
if __name__=='__main__':main()

