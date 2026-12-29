"""Read-only preflight and delivered media checks. No network or editor calls."""
import argparse, hashlib, json, re, subprocess, sys
from pathlib import Path
from fractions import Fraction
from collections import defaultdict,Counter

def inspect(file,orientation):
    cmd=['ffprobe','-v','error','-show_entries',
         'stream=index,codec_type,codec_name,width,height,pix_fmt,avg_frame_rate,r_frame_rate,time_base,duration:stream_side_data=rotation:format=format_name:packet=stream_index,pts,duration','-of','json',str(file)]
    data=json.loads(subprocess.check_output(cmd))
    streams=data['streams']
    v,=[s for s in streams if s['codec_type']=='video']
    a=[s for s in streams if s['codec_type']=='audio']
    pts=sorted((int(x['pts']),int(x.get('duration',0))) for x in data['packets'] if x['stream_index']==v['index'])
    tb=Fraction(v['time_base'])
    dims=(v['width'],v['height'])
    allowed={'vertical':[(720,1280)],'horizontal':[(1280,720)],'auto':[(720,1280),(1280,720)]}
    seconds=len(pts)/30
    checks={
        'mp4':file.suffix.lower()=='.mp4' and 'mp4' in data['format']['format_name'].split(','),
        'h264':v['codec_name']=='h264','yuv420p':v['pix_fmt']=='yuv420p',
        'geometry':dims in allowed[orientation] and not any(int(s.get('rotation',0))%360 for s in v.get('side_data_list',[])),
        'cfr30':len(pts)>1 and all(Fraction(v[x])==30 for x in ('avg_frame_rate','r_frame_rate')) and all((p-pts[0][0])*tb==Fraction(i,30) and (not d or d*tb==Fraction(1,30)) for i,(p,d) in enumerate(pts)),
        'aac':len(a)==1 and a[0]['codec_name']=='aac',
        'sync_length':len(a)==1 and abs(float(a[0].get('duration',-1))-seconds)<0.10 and abs(float(v['duration'])-seconds)<.05}
    return dict(file=str(file),codec=v['codec_name'],dimensions=dims,frames=len(pts),seconds=seconds,errors=[k for k,b in checks.items() if not b],review=[] if 28<=seconds<=33 else ['确认时长'])

def canonical(x):
    return re.sub(r'\s+','',str(x)).casefold()

def audit(file):
    obj=json.loads(file.read_text(encoding='utf-8-sig'))
    rows=obj['items']
    errors=[]; review=[]; groups=[]; seen={}; families=Counter(); banks=[]; types=Counter()
    ids=set()
    if not rows:errors.append('未提供计划')
    if obj.get('expected',len(rows))!=len(rows):errors.append('数量不符')
    for row in rows:
        key=str(row['id'])
        if not key or key in ids:errors.append('编号缺失或重复 '+key)
        ids.add(key)
        bg=row['music']
        keys=set()
        for field in ['source_id','song','sha256']:
            if bg.get(field):keys.add(field+'='+canonical(bg[field]))
        if bg.get('original'):
            original=file.parent/bg['original']
            if original.is_file():
                with original.open('rb') as stream:
                    keys.add('sha256='+hashlib.file_digest(stream,'sha256').hexdigest())
            else:errors.append(key+' 原曲文件缺失')
        if not keys:errors.append(key+' 无原曲标识')
        if not bg.get('source_id') and not bg.get('song'):review.append(key+' 缺少原曲名或资源ID，核查不同编码')
        if not bg.get('rights_confirmed'):review.append(key+' 核实音乐投放授权')
        matches=[g for g in groups if g[0]&keys]
        merged=[keys,[key]]
        for g in matches:
            merged[0].update(g[0]);merged[1]+=g[1];groups.remove(g)
        groups.append(merged)
        if keys & {canonical(x) for x in obj.get('recent',[])}:review.append(key+' 近期已用曲')
        vis={canonical(x) for x in row['visual'] if canonical(x)}
        if not vis:review.append(key+' 缺少视觉设计')
        types.update(vis)
        cues=row['sfx']
        bank=set(); classes=set()
        for cue in cues:
            asset=canonical(cue['asset']); kind=canonical(cue['family'])
            if not asset or not kind or float(cue['at'])<0 or float(cue['at'])>=float(row.get('seconds',30)):errors.append(key+' 音效信息或时间错误')
            bank.add(asset);classes.add(kind)
            if not cue.get('origin'):review.append(key+' 音效来源缺失')
        if len(classes)<3:review.append(key+' 音效类别少，核对关键动作')
        if not cues:review.append(key+' 核对关键动作是否需要补音效')
        families.update(classes)
        for other,assets in banks:
            if bank and len(bank&assets)/len(bank|assets)>=.8:review.append(other+' / '+key+' 音效组合高度相似')
        banks.append((key,bank))
        signature=(canonical(row['hook']),canonical(row['action']))
        if signature in seen:review.append(seen[signature]+' / '+key+' 开场及主动作重复')
        seen[signature]=key
    repeats=[sorted(g[1]) for g in groups if len(g[1])>1]
    if repeats:review.append('同曲复用，先换曲或记录用户指定和库存限制')
    if len(rows)>1 and len(types)<2:review.append('整批仅一种视觉手法')
    if len(rows)>=3:
        for name,count in types.items():
            if count==len(rows):review.append('所有视频都用了 '+name+'，检查是否机械重复')
    return dict(items=len(rows),unique_music_sources=sum(bool(g[0]) for g in groups),repeated_groups=repeats,
                visual_counts=types,sfx_family_counts=families,errors=errors,review=list(dict.fromkeys(review)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['plan','media'])
    p.add_argument('files',nargs='+',type=Path)
    p.add_argument('--orientation',choices=['vertical','horizontal','auto'],default='auto')
    args=p.parse_args()
    results=[]
    for f in args.files:
        try:results.append(audit(f) if args.mode=='plan' else inspect(f,args.orientation))
        except Exception as e:results.append(dict(file=str(f),errors=[str(e)],review=[]))
    print(json.dumps(results,ensure_ascii=False,indent=2))
    sys.exit(1 if any(r['errors'] for r in results) else 2 if any(r['review'] for r in results) else 0)

