"""Local Codex helper for the visible Seed Audio canvas. No account secrets or private API."""
import argparse, hashlib, json, re, shutil, subprocess, sys, uuid, os
from pathlib import Path


HERE=Path(__file__).resolve().parent
MODEL='Seed Audio 1.5'
BROWSER=('dispatch','collect','subtitles','connect','handoff','resume','open','new','inspect','add','fill','submit','download','recover','finish')
TRACK=('add','fill','submit','download','recover')
def read(p):return json.loads(p.read_text('utf-8-sig'))
def write(p,obj):
    with p.open('x',encoding='utf8') as f:json.dump(obj,f,ensure_ascii=False,indent=2)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def current(root):
    f=root/'space.txt'
    if not f.exists():f.write_text('IAA-'+uuid.uuid4().hex[:14],encoding='utf8')
    name=f.read_text('utf8').strip()
    if not re.fullmatch(r'IAA-[a-f0-9]{14}',name):raise ValueError('工作区标记无效')
    return name
def project_id(value):
    if not re.fullmatch(r'[0-9a-fA-F-]{36}',value or ''):raise ValueError('从工作台当前画布 URL 读取 projectId，不要粘贴登录链接')
    return str(uuid.UUID(value))
def load_job(root,num):
    jobs=read(root/'jobs.json')
    rows=[j for j in jobs if j.get('id')==num]
    if not re.fullmatch('[0-9]{2,5}',num or '') or len(rows)!=1:raise ValueError('稿号必须唯一且存在')
    job=rows[0];text=job['speech']['input']
    if hashlib.sha256(text.encode()).hexdigest()!=job['text_sha256']:raise ValueError('文稿已变化，请重新备稿')
    for k in ('speech','music'):
        spec=job[k]
        if spec.get('model')!=MODEL or spec.get('mode')!='全能配音':raise ValueError('使用新版 prepare_voice.py 生成双节点配置')
    if job['speech']['prompt']!=job['speech']['direction']+'\n【台词】'+text or not job['music'].get('is_instrumental'):
        raise ValueError('正文或配乐配置与预期不符')
    if 'sfx' in job:
        s=job['sfx']
        if s.get('model')!=MODEL or s.get('mode')!='全能配音' or s.get('subtitles')!='关闭' or not s.get('event') or not s['prompt'].startswith('只生成一段约') or s['event'] not in s['prompt']:raise ValueError('音效配置错误')
    return job
def check_download(p):
    if not p.is_file() or p.stat().st_size<1024:raise ValueError('未取得完整音频，请回到原节点下载')
    data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration:stream=codec_type,codec_name,sample_rate','-of','json',str(p)]))
    streams=data['streams']
    if len(streams)!=1 or streams[0]['codec_type']!='audio' or streams[0]['codec_name']!='mp3' or float(data['format']['duration'])<=0:
        raise ValueError('音频格式异常，请查原件')
    subprocess.run(['ffmpeg','-v','error','-xerror','-nostdin','-i',str(p),'-f','null','-'],check=True)
    return dict(seconds=round(float(data['format']['duration']),3),sha256=digest(p),sample_rate=int(streams[0]['sample_rate']))
def spec_for(job,track):
    x=job[track]
    return {k:x[k] for k in ('model','mode','prompt','speed','subtitles','format','sample_rate')}
def paths(root,num,track):
    return [root/(num+'-'+track+suffix) for suffix in ('.request.json','.mp3','.download.json')]
def recorded(root,job,track):
    req,mp3,dl=paths(root,job['id'],track)
    q=read(req)
    if q['spec']!=spec_for(job,track) or q['id']!=job['id'] or q['track']!=track:raise ValueError('原单与备稿不符，不重投')
    project=project_id(q['project'])
    meta=read(dl)
    if meta['project']!=project or meta.get('request_sha256')!=digest(req) or meta['sha256']!=digest(mp3):
        raise ValueError('回件或请求记录改变，请查原单')
    return project,mp3,meta
def receipt(root,job,transcript):
    from provenance import norm
    voice=recorded(root,job,'speech');music=recorded(root,job,'music')
    if voice[0]!=music[0] or voice[2]['sha256']==music[2]['sha256']:raise ValueError('两轨必须属于同一画布且内容不同')
    if norm(job['speech']['input'])!=norm(transcript):raise ValueError('实听文本有出入，请先对照音频')
    def ref(x):return x[0]+'/sha256/'+x[2]['sha256']
    return dict(id=job['id'],status='completed',text_sha256=job['text_sha256'],voice_model=MODEL,music_model=MODEL,
        raw_voice=voice[1].name,raw_music=music[1].name,voice_ref=ref(voice),music_ref=ref(music),voice_control='prompt',
        applied_direction=job['speech']['direction'],music_prompt=job['music']['prompt'],transcript=transcript,
        audio_review='listened',preflight_checked=True,voice_sha256=voice[2]['sha256'],music_sha256=music[2]['sha256'],
        ref_type='画布项目与下载文件摘要，非计费订单号')
def status(root,job):
    for tr in ('speech','music','sfx'):
        if tr not in job:continue
        req,media,dl=paths(root,job['id'],tr)
        stage='prepared'
        filled=root/(job['id']+'-'+tr+'.filled.json')
        if filled.exists():stage='filled_not_submitted'
        if req.exists():
            stage='check_original_no_resubmit'
            ack=root/(job['id']+'-'+tr+'.ack.json')
            if ack.exists():
                a=read(ack);q=read(req)
                if all(a.get(k)==q.get(k) for k in ('project','id','track','node')) and a.get('status')=='SUBMITTED':
                    stage='submitted_check_original'
        if media.exists():stage='verify_download'
        if dl.exists():
            recorded(root,job,tr);stage='downloaded'
        if req.exists() and read(req).get('transport')=='dn-cli':
            print(tr,stage,'dn-cli',read(req).get('requestId'));continue
        print(tr,stage,read(req).get('node','') if req.exists() else read(filled).get('node','') if filled.exists() else '')
    if (root/(job['id']+'.receipt.json')).exists():print('receipt exists')
def finalize_download(root,job,tr):
    req,media,dl=paths(root,job['id'],tr)
    if dl.exists():return recorded(root,job,tr)[2]
    q=read(req)
    if q.get('transport')=='dn-cli':raise ValueError('CLI 回件请用 seed_cli.py collect 验证原件')
    if q['spec']!=spec_for(job,tr):raise ValueError('请求发生变化')
    meta=dict(project=project_id(q['project']),request_sha256=digest(req),**check_download(media))
    write(dl,meta)
    return meta
def batch_items(root,project,ids,track,action):
    """Separate plans for one audio type. A request intent is never a retry ticket."""
    if track not in ('speech','music','sfx') or not ids or len(ids)!=len(set(ids)) or len(ids)>10:
        raise ValueError('请指定一种轨道和 1 到 10 个不重复的稿号')
    project=project_id(project)
    created=root/'created-project.json.id'
    if created.exists() and read(created)['project']!=project:raise ValueError('工作目录已绑定其他画布')
    seen=set()
    for file in root.glob('*.request.json'):
        record=read(file)
        if record['project']!=project:raise ValueError('已有记录属于其他画布')
        seen.add(record['spec']['prompt'])
    pending=[];skip={}
    for num in ids:
        job=load_job(root,num)
        req,media,dl=paths(root,num,track)
        prefix=num+'-'+track
        prepared=root/(prefix+'.filled.json')
        if track not in job:raise ValueError('该稿没有指定音效，请先核实当前稿件和音效范围')
        spec=spec_for(job,track)
        item=dict(project=project,id=num,track=track,spec=spec,request=str(req),
                  prepared=str(prepared),media=str(media),ack=str(root/(prefix+'.ack.json')))
        if dl.exists():
            recorded(root,job,track)
            skip[num]='downloaded'
        elif media.exists() or (root/(num+'.receipt.json')).exists():
            skip[num]='verify_existing'
        elif req.exists():
            old=read(req)
            if any(old[k]!=item[k] for k in ('project','track','id','spec')):raise ValueError(num+' 原单与稿件不匹配')
            if action=='collect':
                pending.append(dict(item,node=old['node']))
            else:skip[num]='check_original_no_resubmit'
        elif action=='collect':skip[num]='not_submitted'
        elif prepared.exists() or Path(item['ack']).exists() or (root/(prefix+'.selected')).exists():
            skip[num]='check_existing_node'
        elif spec['prompt'] in seen:skip[num]='duplicate_prompt'
        else:
            pending.append(item)
            seen.add(spec['prompt'])
    return pending,skip

def run(args):
    root=args.work.resolve()
    root.mkdir(exist_ok=True,parents=True)
    action=args.action
    cfg=dict(action=action,project=None,page=args.page)
    if not re.fullmatch(r'p[1-9]\d*',args.page):raise ValueError('使用实际返回的页面标签')
    if action in ('new','add','fill','dispatch','submit','download','collect','recover','subtitles') and any(read(f).get('transport')=='dn-cli' for f in root.glob('*.request.json')):
        raise ValueError('本批是 CLI 原单，不能切网页重复提交或下载。使用 seed_cli.py collect')
    if action in ('dispatch','collect'):
        if args.id or args.node:raise ValueError('批量请用 --ids 明列本次稿号')
        items,skip=batch_items(root,args.project,args.ids,args.track,action)
        print(json.dumps(dict(action=action,track=args.track,planned=[x['id'] for x in items],skip=skip),ensure_ascii=False),flush=True)
        if not items or (action=='dispatch' and not args.authorized):return
        cfg.update(project=project_id(args.project),items=items,authorized=action=='dispatch' and args.authorized)
    if action=='status' and not args.id:
        for row in read(root/'jobs.json'):
            job=load_job(root,row['id'])
            print(job['id'],end=' ')
            status(root,job)
        return
    if action=='subtitles':
        job=load_job(root,args.id)
        project,_,_=recorded(root,job,'speech')
        if args.project and project_id(args.project)!=project:raise ValueError('请使用原配音项目')
        node=read(paths(root,args.id,'speech')[0])['node']
        if not re.fullmatch(r'[a-zA-Z0-9_-]{4,100}',node):raise ValueError('配音节点标识异常')
        srt=root/(args.id+'.srt')
        if srt.exists():
            from align import parse_srt
            parse_srt(srt.read_text('utf-8-sig'),job['speech']['input'])
            print('SRT_ALREADY_PRESENT',args.id)
            return
        cfg.update(project=project,node=node,id=args.id,srt=str(srt))
    if action in TRACK+('status','receipt','verify'):
        job=load_job(root,args.id)
        if action=='status':return status(root,job)
        if action=='receipt':
            if not args.listened or not args.transcript:raise ValueError('先实听两条原件并提供核对后的文本，不能只用转写代替试听')
            value=receipt(root,job,args.transcript.read_text('utf-8-sig').strip())
            write(root/(args.id+'.receipt.json'),value);print('receipt ready',args.id);return
        if not args.track:raise ValueError('指定 --track speech 或 music')
        if action=='verify':
            print(finalize_download(root,job,args.track));return
        req,media,dl=paths(root,args.id,args.track)
        prepared=root/(args.id+'-'+args.track+'.filled.json')
        cfg['prepared']=str(prepared)
        if action in ('add','fill','submit') and any(f.exists() for f in (req,media,dl)):
            raise ValueError('该轨已有记录，使用 status 和 download，不能重提')
        if action in ('fill','submit','add') and prepared.exists():
            filled=read(prepared)
            if action=='add':raise ValueError('已填稿，请回到对应节点')
            if filled.get('id')!=args.id or filled.get('track')!=args.track:raise ValueError('填稿标识不匹配')
            if filled['project']!=args.project or filled['spec']!=spec_for(job,args.track):raise ValueError('该稿对应的画布或内容已改变')
            cfg['node']=filled['node']
        if action=='recover':
            if not args.node or not re.fullmatch(r'[a-zA-Z0-9_-]{4,100}',args.node):raise ValueError('指定已核实的原节点 --node')
            cfg['node']=args.node
        if action=='download':
            if req.exists() and args.project and read(req)['project']!=args.project:raise ValueError('画布不一致')
            if dl.exists():print(recorded(root,job,args.track)[2]);return
            if media.exists():print(finalize_download(root,job,args.track));return
            if not req.exists():raise ValueError('缺少该轨原单记录')
            record=read(req)
            cfg['node']=record['node']
            if record['spec']!=spec_for(job,args.track) or record['project']!=args.project:raise ValueError('画布或提示词不一致')
        elif any(f.exists() for f in (req,media,dl)):
            raise ValueError('该轨已有记录，使用 status 和 download，不能重提')
        if action=='submit':
            if not args.authorized:raise ValueError('仅持有本轮明确生成授权时传 --authorized')
            if not cfg.get('node'):raise ValueError('先在本项目新节点填稿并确认参数')
            cfg['authorized']=True
        cfg.update(id=args.id,track=args.track,spec=spec_for(job,args.track),request=str(req),media=str(media))
    if action in TRACK+('open',):cfg['project']=project_id(args.project)
    if action in TRACK:
        created=root/'created-project.json.id'
        if created.exists() and read(created)['project']!=cfg['project']:raise ValueError('非本工作区绑定的项目')
        for f in root.glob('*.request.json'):
            saved=read(f)
            if saved.get('project')!=cfg['project']:raise ValueError('批次已有其他项目的记录，请恢复原画布或使用独立目录')
            if action=='submit' and (saved['spec']['prompt']==cfg['spec']['prompt'] or saved.get('node')==cfg['node']):raise ValueError('同批已有相同请求，请按原单核对')
    if action=='inspect' and args.project:cfg['project']=project_id(args.project)
    if action=='new':
        if any(root.glob('*.filled.json')) or any(root.glob('*.download.json')):
            raise ValueError('已存在节点记录，请先核对原项目')
        if not args.name or not args.name.strip() or len(args.name)>80:raise ValueError('指定 --name 项目名称')
        cfg['name']=args.name
        cfg['newRecord']=str(root/'created-project.json')
        if Path(cfg['newRecord']).exists() or any(root.glob('*.request.json')):raise ValueError('已请求创建，inspect 查找原画布')

    exe=shutil.which('ego-browser')
    if not exe:raise ValueError('BROWSER_MISSING：参照 references/connect.md 使用已授权浏览器或完成 ego lite 安装')
    if action in ('submit','dispatch'):
        cfg['pacingDir']=str(Path.home()/'.cache'/'iaa-jianying-ads'/'audio-pacing')
    cfg['space']=current(root)
    logs=root/'.rounds';logs.mkdir(exist_ok=True)
    script=logs/(uuid.uuid4().hex+'.mjs')
    script.write_text('const cfg='+json.dumps(cfg,ensure_ascii=False)+';\n'+(HERE/'canvas.mjs').read_text('utf-8-sig'),encoding='utf8')
    uri=script.as_uri().replace("'",'%27')
    timeout=120 if action not in ('dispatch','collect') else 60+40*len(cfg['items'])
    if action=='dispatch':timeout+=10*len(cfg['items'])
    elif action=='submit':timeout+=10
    result=subprocess.run([exe,'nodejs','-e',"await import('"+uri+"')"],timeout=timeout)
    if action=='collect':
        for item in cfg['items']:
            if Path(item['media']).exists():
                finalized=finalize_download(root,load_job(root,item['id']),item['track'])
                print('verified',item['id'],item['track'],finalized['seconds'])
    if result.returncode:raise ValueError('工作台操作未完成，检查现有页面与记录；提交结果不明时不可重试生成')
    if action in ('download','recover') and media.exists():print(finalize_download(root,job,args.track))
    if action=='subtitles':
        if not srt.exists():raise ValueError('原节点暂无 SRT，保留音频，本地转写校准，不重发')
        from align import parse_srt
        parse_srt(srt.read_text('utf-8-sig'),job['speech']['input'])
        print('SRT_VERIFIED',args.id)
    if action=='finish':(root/'space.txt').rename(logs/(cfg['space']+'.closed.txt'))
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('action',choices=BROWSER+('status','verify','receipt'))
    a.add_argument('work',type=Path);a.add_argument('--page',default='p1')
    for key in ('name','project','id','node'):a.add_argument('--'+key)
    a.add_argument('--ids',nargs='+')
    a.add_argument('--track',choices=('speech','music'))
    a.add_argument('--authorized',action='store_true');a.add_argument('--listened',action='store_true')
    a.add_argument('--transcript',type=Path)
    try:run(a.parse_args())
    except (ValueError,OSError,KeyError,subprocess.SubprocessError) as e:a.error(str(e))
