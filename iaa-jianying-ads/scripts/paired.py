"""Pair a verified native render with its opposite aspect. No UI, network or source edits."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from PIL import Image,ImageOps,ImageDraw
import argparse,shutil,tempfile,subprocess as sp,re,json,copy
from batch import valid,seal,signature,read,save,filekey
from check import inspect
import studio as st

DIMS={'vertical':(720,1280),'horizontal':(1280,720)}
def code(value):
    v=str(value or '').strip()
    if not re.fullmatch('[A-Za-z0-9]{1,24}',v):raise ValueError('请先确认本轮使用者代号（英文字母或数字）')
    return v
def product(value):
    v=str(value or '').strip()
    if not v or v.endswith('.') or re.search(r'[<>:"/\\|?*\x00-\x1f]',v) or re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|COM\d|LPT\d)(\..*)?',v):raise ValueError('请提供可用的产品目录名')
    return v
def date_stamp():
    return datetime.now(timezone(timedelta(hours=8))).strftime('%y%m%d')
def layout(direction):
    if direction=='vertical':return 'horizontal',1280,720,437,0,405,720
    if direction=='horizontal':return 'vertical',720,1280,0,437,720,405
    raise ValueError(direction)
def plate(image,direction,dest):
    orientation,w,h,x,y,cw,ch=layout(direction)
    with Image.open(image) as im:
        im=ImageOps.exif_transpose(im)
        if (im.width>im.height)!=(w>h) or im.width==im.height:raise ValueError('海报方向与目标画幅不符')
        if im.convert('RGBA').getchannel('A').getextrema()[0]<255:raise ValueError('请使用不透明海报')
        frame=ImageOps.fit(im.convert('RGB'),(w,h),method=Image.Resampling.LANCZOS)
    draw=ImageDraw.Draw(frame)
    draw.rectangle((max(0,x-4),max(0,y-4),min(w-1,x+cw+3),min(h-1,y+ch+3)),fill='white')
    frame.save(dest)
def audio_hash(f):
    return sp.check_output(['ffmpeg','-v','error','-i',str(f),'-map','0:a:0','-c','copy','-f','hash','-'])
def adapt(native,poster,workspace,draft):
    plan=read(native/'plan.json')
    source=plan['orientation']
    orientation,w,h,x,y,cw,ch=layout(source)
    n=sum(s['frames'] for s in plan['shots'])
    key=signature([filekey(Path(__file__)),filekey(native/'verified.json'),str(native),filekey(poster),draft])
    for hit in workspace.glob(key[:18]+'-*'):
        if valid(hit):return hit
    dest=Path(tempfile.mkdtemp(prefix=key[:18]+'-',dir=workspace))
    plate(poster,source,dest/'plate.png')
    config=copy.deepcopy(plan);config['orientation']=orientation;config['_game_width']=cw
    config['font']=str(next((native/'fonts').glob('caption.*')))
    if 'accent_font' in plan:config['accent_font']=str(next((native/'fonts').glob('accent.*'),Path(config['font'])))
    for c in config['captions']:
        # On a horizontal game framed vertically, keep the caption below the gameplay.
        c['y']=(y+ch+84)/h if ch<h else (y+ch*c.get('y',.76))/h
    save(dest/'layout.json',dict(original=str(native),poster=str(poster),rect=[x,y,cw,ch],border=4,orientation=orientation))
    # Original processed shots have no baked-in subtitles/disclaimer.
    st.caption_file(config,native,dest,w,h,n)
    vf=f'[0:v]scale={cw}:{ch}:flags=lanczos,setsar=1,format=rgb24[play];[1:v]format=rgb24[bg];[bg][play]overlay=x={x}:y={y}:format=rgb:shortest=1,format=yuv420p[v]'
    for i,s in enumerate(plan['shots']):
        clip=dest/f'shot{i}.mp4'
        st.run('-i',native/clip.name,'-loop',1,'-framerate',30,'-i',dest/'plate.png','-filter_complex_threads',2,
            '-filter_complex',vf,'-map','[v]','-an','-frames:v',s['frames'],'-c:v','libx264','-crf',14,
            '-pix_fmt','yuv420p','-preset','veryfast','-threads',4,clip)
        frames=int(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames','-of','csv=p=0',str(clip)]))
        if frames!=s['frames']:raise ValueError('镜头帧数不一致')
    shutil.copyfile(native/'list.txt',dest/'list.txt')
    st.run('-f','concat','-safe',0,'-i','list.txt','-i',native/'review.mp4','-map','0:v','-map','1:a:0',
        '-vf','ass=subs.ass:fontsdir=fonts','-c:v','libx264','-crf',15,'-threads',4,'-preset','veryfast',
        '-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart','review.mp4',cwd=dest)
    test=inspect(dest/'review.mp4',orientation)
    if test['errors'] or test['frames']!=n or audio_hash(native/'review.mp4')!=audio_hash(dest/'review.mp4'):raise ValueError(test)
    save(dest/'qc.json',test)
    if draft:
        shutil.copyfile(native/'mix.wav',dest/'mix.wav')
        tracks=[('voice',native/'voice.wav',0,n,0),('music',native/'music.wav',0,n,-8)]
        for j,c in enumerate(plan['sfx']):
            a=st.cue_start(c)
            tracks.append(('cue',native/f'cue{j}.wav',a,min(n-a,c['frames']),c['db']))
        from safety import source_tracks
        tracks.extend(source_tracks(plan,native))
        st.draft(dest,config,w,h,n,tracks)
    seal(dest)
    return dest
def first_serial(job):
    n=job.get('first_serial',1)
    if type(n)!=int or n<1 or n%2!=1:raise ValueError('first_serial 必须为正奇数，标记本批第一支竖版的文件序号')
    return n

def publish_files(target,records,day,archive=False):
    """Only size-matched MP4s go in the date folder and its optional ZIP."""
    import zipfile
    if not re.fullmatch('[0-9]{6}',day):raise ValueError('交付日期格式错误')
    datetime.strptime(day,'%y%m%d')
    dims={f'{w}x{h}' for w,h in DIMS.values()}
    names=set();counts={d:0 for d in dims}
    for r in records:
        fields=r['file'].split('/')
        if len(fields)!=3 or fields[0]!=day or fields[1] not in dims or not re.fullmatch(r'[A-Za-z0-9]{1,24}-[0-9]{8,}\.mp4',fields[2]):
            raise ValueError('成片必须位于日期目录的对应尺寸子目录')
        if r['file'].casefold() in names:raise ValueError('成片路径重复')
        names.add(r['file'].casefold());counts[fields[1]]+=1
    if not records or len(set(counts.values()))!=1:raise ValueError('横竖版数量不完整')
    folder=target/day
    bundle=target/(day+'.zip')
    if folder.exists() or (archive and bundle.exists()):raise FileExistsError(folder)
    target.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.packing-',dir=target) as tmp:
        stage=Path(tmp)
        for r in records:
            f=stage/r['file'];f.parent.mkdir(parents=True,exist_ok=True)
            origin=Path(r['version'])/'review.mp4'
            shutil.copyfile(origin,f)
            if filekey(origin)!=filekey(f):raise IOError(f)
        if archive:
            with zipfile.ZipFile(stage/bundle.name,'x',compression=zipfile.ZIP_STORED) as z:
                for r in records:z.write(stage/r['file'],r['file'])
            with zipfile.ZipFile(stage/bundle.name) as z:
                if z.testzip() or set(z.namelist())!={r['file'] for r in records}:raise IOError('压缩包核验失败')
        if folder.exists() or (archive and bundle.exists()):raise FileExistsError(folder)
        (stage/day).rename(folder)
        if archive:(stage/bundle.name).rename(bundle)
    print(folder)

def collect(run,target,operator,game,draft=False,archive=False):
    game=product(game);operator=code(operator)
    job=read(run/'resolved.json');results=read(run/'results.json')
    if len(results)!=len(job['items']) or not results:raise ValueError('仅接受完整批次')
    if job.get('operator') and code(job['operator'])!=operator:raise ValueError('使用者代号不一致')
    if job.get('product') and product(job['product'])!=game:raise ValueError('产品名不一致')
    day=date_stamp()
    date=job.get('production_date') or day
    if not re.fullmatch('[0-9]{6}',date):raise ValueError('日期格式错误')
    datetime.strptime(date,'%y%m%d')
    if target.exists() and (not target.is_dir() or any((target/f).exists() for f in (day,'审片.html','index.json','checks.json'))):
        raise FileExistsError('已有交付或审片文件，请使用新的批次父目录 '+str(target))
    from safety import verify_review
    verify_review(run)
    workspace=run.parent/'adapted';workspace.mkdir(exist_ok=True)
    records=[]
    for j,(item,row) in enumerate(zip(job['items'],results),1):
        if item['id']!=row['id'] or 'output' not in row:raise ValueError('缺少成片')
        p=Path(row['output']).resolve()
        if not valid(p):raise ValueError('原版校验失败')
        plan=read(p/'plan.json');ori=plan['orientation']
        from provenance import verify
        verify(plan,Path(item['edit']).parent)
        if draft and not (p/'timeline.json').is_file():raise ValueError('原版缺少草稿，请使用 --draft')
        poster=item.get('poster') or job.get('poster')
        if not poster or not Path(poster).is_absolute():raise ValueError('需要已验收的无字海报绝对路径')
        opposite=Path(row['opposite'])
        if not valid(opposite):raise ValueError('请重跑批处理以恢复适配版')
        if draft and not (opposite/'timeline.json').is_file():raise ValueError('适配版草稿缺失')
        info=read(opposite/'layout.json')
        if Path(info['original'])!=p or info['orientation']!=layout(ori)[0]:raise ValueError('适配来源与原片不匹配')
        versions={ori:p,layout(ori)[0]:opposite}
        for seq,direction in enumerate(('vertical','horizontal'),start=first_serial(job)+2*(j-1)):
            version=versions[direction]
            name=f'{operator}-{date}{seq:02}.mp4'
            qc=inspect(version/'review.mp4',direction)
            if qc['errors']:raise ValueError(qc)
            w,h=DIMS[direction];dim=f'{w}x{h}'
            records.append(dict(file=day+'/'+dim+'/'+name,id=f'{seq:02} '+('竖' if h>w else '横'),action=item['action'],
                music=item['music'].get('song') or item['music'].get('source_id','待核'),seconds=qc['seconds'],
                script=' '.join(c['text'] for c in plan['captions']),version=str(version),creative=item['id']))
    publish_files(target,records,day,archive)
    save(run/'paired.json',records)
    from review import page
    page(target,[{k:v for k,v in r.items() if k!='version'} for r in records],run)
    return records

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('run',type=Path);ap.add_argument('destination',type=Path)
    ap.add_argument('--draft',action='store_true')
    ap.add_argument('--zip',action='store_true',help='在日期目录旁生成仅含双版成片的同名 ZIP')
    args=ap.parse_args()
    run=args.run.resolve();job=read(run/'resolved.json')
    game=product(job.get('product'));operator=code(job.get('operator'))
    collect(run,args.destination.resolve()/game,operator,game,args.draft,args.zip)
