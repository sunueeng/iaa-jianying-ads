"""Local, immutable batch builds. Never operate the desktop or submit generation jobs."""
from pathlib import Path
import argparse,hashlib,json,shutil,sys,tempfile
import studio as st
from check import audit,inspect
import safety
from functools import lru_cache

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
@lru_cache(None)
def source(path,size,mtime):
    return sha(path)
def filekey(p):
    a=p.stat()
    return source(p,a.st_size,a.st_mtime_ns)
def signature(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def save(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def manifests(p):
    return {x.relative_to(p).as_posix():sha(x) for x in p.rglob('*') if x.is_file() and x.name!='verified.json'}
def valid(p):
    try:
        m=read(p/'verified.json')
        return bool(m) and manifests(p)==m
    except (OSError,ValueError):return False
def seal(p):save(p/'verified.json',manifests(p))
def build(plan_file,workspace,draft):
    base=plan_file.parent
    plan=st.typography.defaults(read(plan_file))
    from provenance import verify
    verify(plan,base)
    w,h={'vertical':(720,1280),'horizontal':(1280,720)}[plan['orientation']]
    if not plan['shots'] or not plan['captions']:raise ValueError('empty edit')
    n=sum(s['frames'] for s in plan['shots'])
    safety.validate(plan,base,filekey)
    warnings=st.pacing(plan)+safety.sound_review(plan)
    def asset(name):return filekey(st.path(base,name))
    files=[asset(s['file']) for s in plan['shots']]
    fonts=[asset(plan[k]) for k in ['font','accent_font'] if k in plan]
    audio={k:plan[k] for k in ('voice','bgm','bgm_in','music_dips','sfx') if k in plan}
    audio['sources']=[asset(plan['voice']),asset(plan['bgm'])]+[asset(c['file']) for c in plan['sfx']]
    audio['kept']=[(j,files[j],shot['in'],shot.get('speed',1),shot['frames'],shot['source_audio'])
                   for j,shot in enumerate(plan['shots']) if safety.sound(shot)]
    # Audio timing and duration depend on the preceding cuts even if their sound is muted.
    if audio['kept']:audio['lengths']=[s['frames'] for s in plan['shots']]
    code=[sha(Path(__file__).with_name(f)) for f in ['studio.py','effects.py','batch.py','check.py','provenance.py','safety.py','typography.py']]
    key=signature([code,plan,files,fonts,audio,draft])
    versions=workspace/'versions';versions.mkdir(exist_ok=True)
    for hit in versions.glob(key[:16]+'-*'):
        if valid(hit):
            return dict(output=str(hit),reuse='full',warnings=warnings)
    folder=Path(tempfile.mkdtemp(prefix=key[:16]+'-',dir=versions))
    save(folder/'plan.json',plan)
    st.caption_file(plan,base,folder,w,h,n)
    cache=workspace/'cache';cache.mkdir(exist_ok=True)
    def fetch(k,create):
        for p in cache.glob(k+'-*'):
            if valid(p):return p,True
        p=Path(tempfile.mkdtemp(prefix=k+'-',dir=cache))
        create(p);seal(p)
        return p,False
    def soundtrack(p):
        tracks=st.mix(plan,base,p,n)
        save(p/'tracks.json',[(k,f.name,a,d,db) for k,f,a,d,db in tracks])
    sound,oldmix=fetch(signature([code,n,audio]),soundtrack)
    for wav in sound.glob('*.wav'):shutil.copyfile(wav,folder/wav.name)
    tracks=[(k,folder/f,a,d,db) for k,f,a,d,db in read(sound/'tracks.json')]
    reused=0
    for j,s in enumerate(plan['shots']):
        visual={k:v for k,v in s.items() if k!='source_audio'}
        src,hit=fetch(signature([code,visual,files[j],w,h]),lambda p:st.shot(s,base,p/'clip.mp4',w,h))
        shutil.copyfile(src/'clip.mp4',folder/f'shot{j}.mp4')
        reused+=int(hit)
    (folder/'list.txt').write_text(''.join(f'file shot{j}.mp4\n' for j in range(len(files))),encoding='utf8')
    st.run('-f','concat','-safe',0,'-i','list.txt','-i','mix.wav','-vf','ass=subs.ass:fontsdir=fonts','-map','0:v','-map','1:a','-r','30','-t',n/30,'-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast','-crf','15','-threads',4,'-c:a','aac','-b:a','224k','-movflags','+faststart','review.mp4',cwd=folder)
    report=inspect(folder/'review.mp4',plan['orientation'])
    save(folder/'qc.json',report)
    if report['errors'] or report['frames']!=n:raise ValueError(report)
    if draft:st.draft(folder,plan,w,h,n,tracks)
    st.run('-i','review.mp4','-vf',f'fps=360/{n},scale=156:-2,tile=4x3','-frames:v',1,'sheet.jpg',cwd=folder)
    seal(folder)
    return dict(output=str(folder),reuse=dict(shots=reused,total=len(files),audio=oldmix),warnings=warnings+report['review'])

def montage(plan,base=None):
    groups={};reuses=[]
    for j,s in enumerate(plan.get('shots',[]),1):
        origin=s.get('origin') or s
        file=origin.get('file')
        if not file:continue
        key=filekey((base/file).resolve()) if base is not None else file
        a=origin.get('in',0)
        b=origin.get('out',a+s['frames']/30*s.get('speed',1))
        a,b=sorted((a,b))
        for idx,x,y in groups.setdefault(key,[]):
            seconds=min(b,y)-max(a,x)
            if seconds>=.5:
                reuses.append(dict(shots=[idx,j],seconds=round(seconds,2),reason=s.get('reuse_reason','')))
        groups[key].append((j,a,b))
    return dict(sources=len(groups),shots=sum(map(len,groups.values())),reuses=reuses,reason=plan.get('montage_reason',''))

def creative_review(plan,base=None):
    def norm(text):
        return ''.join(ch for ch in text.lower() if ch.isalnum())
    caps=plan['captions']
    opening=norm(''.join(c['text'] for c in caps if c['start']<90))
    events=[(e['kind'],e['end']-e['start']) for shot in plan['shots'] for e in shot.get('effects',[]) if e['kind']!='mask']
    dwell={}
    for kind,d in events:dwell[kind]=dwell.get(kind,0)+d
    roles=[st.role(c) for c in caps if st.role(c) not in ('body','guide')]
    flags=[]
    if not opening or caps[0]['start']>=30:flags.append('首秒缺少可读开场，检查首帧动作')
    from copydesk import inspect_text
    spoken=(plan.get('production') or {}).get('transcript') or '，'.join(c['text'] for c in caps)
    copy_report=inspect_text(spoken)
    flags.extend(copy_report['revise']+copy_report['listen'])
    if not roles:flags.append('核对是否有值得突出的一处关键词')
    if dwell.get('focus',0)>sum(s['frames'] for s in plan['shots'])*.15:
        flags.append('聚焦遮罩占用过长，考虑镜头内自然提示')
    edit=montage(plan,base)
    if edit['sources']==1 and not edit['reason']:
        flags.append('仅一份原片，比较跨片混剪是否更好；完整操作更顺时保留')
    if any(not r['reason'] for r in edit['reuses']):
        flags.append('有片内回用，复核是否有趣或有助理解，可保留')
    body=norm(''.join(c['text'] for c in caps if c['start']>=90))
    return dict(copy_signals=copy_report['signals'],body=body,montage=edit,opening=opening[:14],primary=max(dwell,key=dwell.get) if dwell else 'clean',
                typography=roles,flags=flags)

def compare_creatives(rows):
    from difflib import SequenceMatcher
    from collections import Counter
    flags=[]
    for i,r in enumerate(rows):
        c=r['creative_review']
        flags.extend(str(r['id'])+' '+x for x in c['flags'])
        for b in rows[:i]:
            d=b['creative_review']
            if len(c.get('body',''))>=25 and SequenceMatcher(None,d.get('body',''),c['body'],autojunk=False).ratio()>=.68:
                flags.append(f"{b['id']} 和 {r['id']} 中后段文案近似，检查是否只换了开头")
            if c['opening'] and SequenceMatcher(None,d['opening'],c['opening']).ratio()>=.7:
                flags.append(f"{b['id']} 和 {r['id']} 前三秒近似，比较玩家的念头和笑点，锁稿可保留")
    if len(rows)>=3:
        for key in ['primary','typography']:
            value,count=Counter(str(r['creative_review'][key]) for r in rows).most_common(1)[0]
            if count/len(rows)>.5:flags.append(f"{count} 条共用{dict(primary='主效果',typography='字效顺序')[key]} {value}，确认是否适合各自动作")
    return flags

def main():
    p=argparse.ArgumentParser()
    p.add_argument('manifest',type=Path);p.add_argument('workspace',type=Path)
    p.add_argument('--draft',action='store_true')
    p.add_argument('--first',action='store_true')
    p.add_argument('--plan-only',action='store_true')
    args=p.parse_args()
    m=args.manifest.resolve();ws=args.workspace.resolve();ws.mkdir(parents=True,exist_ok=True)
    job=read(m)
    if not job['items']:raise ValueError('empty batch')
    report=Path(tempfile.mkdtemp(prefix='run-',dir=ws))
    print(report,flush=True)
    from paired import code,product,date_stamp,layout,plate,first_serial
    job['operator']=code(job.get('operator'))
    job['product']=product(job.get('product'))
    job['first_serial']=first_serial(job)
    job['production_date']=date_stamp()
    if not args.plan_only:
        from doctor import require_local
        require_local(ws,args.draft)
    posters=set();seen_audio={}
    for row in job['items']:
        if row.get('product',job['product'])!=job['product']:raise ValueError('不同产品请分批')
        poster=row.get('poster') or job.get('poster')
        if not poster:raise ValueError('请先生成无字海报并填写 poster')
        row['poster']=str(st.path(m.parent,poster))
        f=st.path(m.parent,row['edit']);plan=st.typography.defaults(read(f))
        if not args.plan_only:
            if (plan.get('production') or {}).get('creative_id')!=str(row['id']):raise ValueError('回件与创意编号不一致')
            from provenance import verify
            verify(plan,f.parent)
            original=st.path(f.parent,plan['production']['raw_music'])
            if row['music'].get('original') and filekey(st.path(m.parent,row['music']['original']))!=filekey(original):raise ValueError('原曲与工作台回件不符')
            row['music']['original']=str(original)
        row['source_review']=safety.validate(plan,f.parent,filekey,seen_audio)
        row['edit']=str(f.resolve())
        marker=(row['poster'],plan['orientation'])
        row['poster_sha256']=filekey(Path(row['poster']))
        if marker not in posters:
            plate(*marker,report/f'preview-{len(posters)+1}.png')
            posters.add(marker)
        row['visual']=sorted({e['kind'] for s in plan['shots'] for e in s.get('effects',[]) if e['kind']!='mask'})
        row['creative_review']=creative_review(plan,f.parent)
        row['creative_review']['flags'].extend(safety.sound_review(plan))
        row['sfx']=plan['sfx']
        row['seconds']=sum(s['frames'] for s in plan['shots'])/30
        row['music']['rendered_input_sha256']=filekey(st.path(f.parent,plan['bgm']))
        if not row['music'].get('original'):row['music']['original']=str(st.path(f.parent,plan['bgm']))
        else:row['music']['original']=str(st.path(m.parent,row['music']['original']))
    from copydesk import analyze,load_events
    event_path=m.parent/job.get('copy_events','scripts.events.json')
    sources=load_events(event_path) if job.get('copy_events') or event_path.is_file() else []
    spoken=[]
    for item in job['items']:
        plan=read(Path(item['edit']))
        spoken.append((plan.get('production') or {}).get('transcript') or '，'.join(c['text'] for c in plan['captions']))
    reports=analyze(spoken,sources)
    for item,report_row in zip(job['items'],reports):
        report_row['id']=item['id']
        flags=item['creative_review']['flags']
        for finding in report_row['revise']+report_row['listen']:
            if finding not in flags:flags.append(finding)
    save(report/'copy-check.json',dict(sources_checked=len(sources),items=reports))
    save(report/'source-review.json',[dict(id=r['id'],**r['source_review']) for r in job['items']])
    save(report/'resolved.json',job)
    from footage import overlap,rendered
    spans=overlap(job,m.parent,read,filekey)
    save(report/'overlap.json',spans)
    qa=audit(report/'resolved.json')
    if spans:qa['review'].append(f'{len(spans)} 对源片区间重合，按观感判断是否保留，见 overlap.json')
    qa['review'].extend(compare_creatives(job['items']))
    ids={}
    for row in job['items']:ids.setdefault(row['music']['rendered_input_sha256'],[]).append(row['id'])
    qa['same_audio_inputs']=[group for group in ids.values() if len(group)>1]
    if qa['same_audio_inputs']:qa['review'].append('重复配乐文件，检查原曲和版本')
    for field in ('selling_point','opening_type','payoff'):
        counts={}
        for item in job['items']:
            tag=str(item.get(field,'')).strip().casefold()
            if tag:counts.setdefault(tag,[]).append(item['id'])
        for tag,items in counts.items():
            if len(items)>=2 and (field=='selling_point' or len(items)>len(job['items'])/2):
                qa['review'].append(f'{field} 重复 {tag}，复核 {items}')
    save(report/'plan-check.json',qa)
    print('plan',len(job['items']),'errors',len(qa['errors']),'review',len(qa['review']),flush=True)
    if qa['errors']:return 1
    results=[]
    for row in job['items'][:1 if args.first and not args.plan_only else None]:
        try:
            f=st.path(m.parent,row['edit'])
            if args.plan_only:r=dict(warnings=st.pacing(read(f)))
            else:r=build(f,ws,args.draft)
        except Exception as e:r=dict(error=str(e))
        if 'output' in r:
            from paired import adapt
            ws2=ws/'adapted';ws2.mkdir(exist_ok=True)
            try:r['opposite']=str(adapt(Path(r['output']),Path(row['poster']),ws2,args.draft))
            except Exception as e:r['error']='双版合成失败 '+str(e)
        results.append(dict(id=row['id'],**r))
        save(report/'results.json',results)
        print(row['id'],r.get('error',r.get('reuse','plan')),len(r.get('warnings',[])),flush=True)
    if any('error' in r for r in results):return 1
    if not args.plan_only:
        save(report/'final-review.json',safety.checklist(report))
        print('待实听和画面复核',report/'final-review.json')
    if not args.plan_only and len(results)>1:
        pairs=rendered([(r['id'],Path(r['output'])/'review.mp4') for r in results],ws)
        save(report/'visual.json',pairs)
        if pairs:
            qa['review'].append(f'{len(pairs)} 对画面待复核，检查 visual.json')
            save(report/'plan-check.json',qa)
        print('visual review pairs',len(pairs))
    return 2 if qa['review'] or any(r['warnings'] for r in results) else 0
if __name__=='__main__':sys.exit(main())
