"""Official dn.cjs adapter. Use only the verified desktop worker and the selected canvas."""
import argparse, contextlib, json, os, subprocess, sys, time, uuid
from pathlib import Path
import workbench as wb
from workbench import read, write, digest

CLIENT_HASH='541eee86d7b0f9bf61816180c00391dec1243c15244f737b83873299c4615f8a'
MODEL='doubao-seed-audio-1-5-261128'
CACHE=Path.home()/'.cache'/'iaa-jianying-ads'
CLIENT=CACHE/'cli'/'dn.cjs'

def require(ok,msg):
    if not ok:raise ValueError(msg)

def call(client,*args):
    require(client.name=='dn.cjs' and digest(client)==CLIENT_HASH,'官方客户端版本不匹配，请从官方连接页核对下载摘要和命令，不能运行未知版本')
    version=subprocess.check_output(['node','--version'],timeout=10).decode().strip()
    require(int(version.lstrip('v').split('.')[0])>=22,'需要 Node.js 22+')
    p=subprocess.run(['node',str(client),'codex',*map(str,args)],cwd=client.parent,capture_output=True,timeout=130)
    r=json.loads(p.stdout or p.stderr)
    if (p.returncode or r.get('error')) and 'ORIGINAL_UNAVAILABLE' in str(r):
        raise ValueError('ORIGINAL_UNAVAILABLE，核对画布与本地原件，执行器 ready 后仅对原单 collect --desktop')
    require(not p.returncode and r.get('ok') is not False and not r.get('error'),str(r.get('code') or '')+' '+str(r.get('error') or 'CLI 返回异常')+'，检查原任务和 worker status，不自动重试')
    return r

def ready(client,project,paid=False,*,archive=False):
    info=call(client,'info')
    device=info.get('device') or {}
    require(device.get('readyToWork') and not device.get('revoked'),'当前设备未就绪，请按本人账号完成配对')
    require(device.get('selected')==project,'所选项目不一致，请先确认目标再用 select')
    require(not paid or device.get('permission')=='generate','没有本项目的生成权限')
    if not archive or paid:
        state=call(client,'worker','status').get('state')
        require(state=='ready','桌面执行器未就绪 '+str(state)+'，检查本人登录及设备批准，不重复发单')
    return device['id']

def params(spec):
    require(spec.get('model')=='Seed Audio 1.5' and spec.get('mode')=='全能配音','当前适配器只接受已核实的 Seed Audio 1.5 全能配音，不能代换模型')
    require(spec['format']=='MP3' and spec['sample_rate']==44100 and spec['subtitles'] in ('SRT','关闭'),'音频配置不匹配')
    return dict(mode='creative',format='mp3',sampleRate=44100,speechRate=spec['speed'],loudness=0,pitch=0,
                subtitles='srt' if spec['subtitles']=='SRT' else 'none')

@contextlib.contextmanager
def spaced():
    directory=CACHE/'audio-pacing'
    directory.mkdir(parents=True,exist_ok=True)
    lock=directory/'generate.lock';stamp=directory/'last-click-ms'
    with lock.open('x') as f:f.write(str(int(time.time()*1000)))
    attempted=False
    try:
        if stamp.exists():
            last=int(stamp.read_text().strip())
            require(last>0,'间隔记录异常')
            delay=max(0,10-max(0,time.time()-last/1000))
            if delay:time.sleep(delay)
        attempted=True
        yield
    finally:
        if attempted:stamp.write_text(str(int(time.time()*1000)))
        lock.unlink()

def task_of(response,project,key,action,spec):
    t=response.get('task') or {}
    require(t.get('projectId')==project and t.get('requestId')==key and t.get('action')==action,'项目或请求号不一致')
    opts=t.get('args') or {}
    require(opts.get('kind')=='voice' and opts.get('model')==MODEL and opts.get('count')==1 and
            opts.get('prompt')==spec['prompt'] and opts.get('params')==params(spec),'模型、声音参数或稿件不匹配')
    return t

def submit(client,action,record):
    response=call(client,action,'voice',record['spec']['prompt'],'--model',MODEL,'--project',record['project'],
                  '--params',json.dumps(params(record['spec']),separators=(',',':')),'--count','1',
                  '--request',record['requestId'],'--async')
    return task_of(response,record['project'],record['requestId'],action,record['spec'])

def check_record(r,item):
    require(r.get('transport')=='dn-cli' and all(r.get(k)==item[k] for k in ('project','id','track','spec')),'原单不属于当前 CLI 项目、稿号或轨道')

def quote(client,root,item,create):
    path=root/(item['id']+'-'+item['track']+'.quote.json')
    if path.exists():
        r=read(path);check_record(r,item)
        t=task_of(call(client,'status',r['requestId']),r['project'],r['requestId'],'quote',r['spec'])
    elif create:
        r=dict(item,requestId='cli_'+str(uuid.uuid4()))
        write(path,r)
        t=submit(client,'quote',r)
    else:raise ValueError('先核价')
    result=t.get('result') or {}
    print(item['id'],item['track'],'quote',t['state'],(result.get('estimate') or {}).get('label',''))
    return t

def asset_for(response,r):
    t=task_of(response,r['project'],r['requestId'],'generate',r['spec'])
    summary=response.get('summary') or {}
    if t['state']!='succeeded':
        print(r['id'],r['track'],t['state'],summary.get('status',''),r['requestId'])
        return None
    result=t.get('result') or {};items=result.get('results') or []
    require(summary.get('originalBound') is True and result.get('model')==MODEL and result.get('kind')=='voice'
            and result.get('state')=='succeeded' and result.get('nodeId') and len(items)==1
            and items[0].get('state')=='succeeded' and items[0].get('assetId')
            and items[0].get('requestId') in result.get('requestIds',[]),'未核实原件关联，只查原单')
    return dict(taskId=t['id'],node=result['nodeId'],assetId=items[0]['assetId'],generationId=items[0]['requestId'])

def verify_original(reply,project,asset,path,mime='audio/mpeg'):
    if 'task' in reply:
        t=reply['task'];res=t.get('result') or {}
        require(t.get('state')=='succeeded' and res.get('state')=='succeeded','桌面原件尚未确认')
    else:
        t=res=reply
        require(reply.get('ok') is True,'归档原件尚未确认')
    require(t.get('action')=='asset.download' and t.get('projectId')==project and
            res.get('assetId')==asset and res.get('original') is True and res.get('mime')==mime and
            path.is_file() and path.stat().st_size>0 and res.get('size')==path.stat().st_size
            and res.get('sha256')==digest(path),'原件不符，保留文件，只查原单')

def restore(root,item,backup):
    req,media,dl=wb.paths(root,item['id'],item['track'])
    r=read(req);check_record(r,item)
    oldreq,original,record=wb.paths(backup,item['id'],item['track'])
    require(digest(oldreq)==digest(req),'备份来自其他请求，不得复用')
    old=read(record)
    require(old.get('transport')=='dn-cli' and old.get('project')==item['project']
            and old.get('request_sha256')==digest(req) and all(old.get(k) for k in ('assetId','taskId','node','generationId')),
            '原回执不匹配')
    meta=wb.check_download(original)
    require(all(old.get(k)==meta[k] for k in ('sample_rate','sha256')) and meta['sample_rate']==item['spec']['sample_rate'],'备份音频不匹配')
    require(not dl.exists() and not media.exists(),'不能覆盖回件')
    with media.open('xb') as f:f.write(original.read_bytes())
    require(digest(media)==meta['sha256'],'恢复后摘要不符')
    write(dl,dict(old,recovered_from='verified_local_backup'))
    print(item['id'],item['track'],'local_backup_verified',meta['seconds'])

def collect(client,root,item,desktop=False):
    req,media,dl=wb.paths(root,item['id'],item['track'])
    r=read(req);check_record(r,item)
    ref=asset_for(call(client,'status',r['requestId']),r)
    if not ref:return
    require(not media.exists() and not dl.exists(),'已有回件，请先复核')
    temp=media.with_name(media.stem+'-'+uuid.uuid4().hex[:10]+'.mp3')
    opts=['--desktop'] if desktop else []
    reply=call(client,'download',ref['assetId'],temp,'--project',r['project'],*opts)
    verify_original(reply,r['project'],ref['assetId'],temp)
    meta=wb.check_download(temp)
    require(meta['sample_rate']==r['spec']['sample_rate'],'采样率不符，需复核')
    with media.open('xb') as f:f.write(temp.read_bytes())
    require(digest(media)==meta['sha256'],'复制校验失败')
    write(dl,dict(project=r['project'],request_sha256=digest(req),transport='dn-cli',**ref,**meta))
    temp.unlink()
    print(r['id'],r['track'],'downloaded',meta['seconds'])

def run(a):
    root=a.work.resolve();client=a.client.expanduser().resolve()
    if a.action=='info':
        r=call(client,'info');d=r.get('device',{})
        print(json.dumps(dict(selected=d.get('selected'),permission=d.get('permission'),worker=call(client,'worker','status').get('state')),ensure_ascii=False))
        return
    project=wb.project_id(a.project)
    require(a.track and a.ids,'请明确轨道和稿号')
    for previous in root.glob('*.request.json'):
        require(read(previous).get('transport')=='dn-cli','存在网页原单，先按原记录核对，不跨通道补发')
    items,skipped=wb.batch_items(root,project,a.ids,a.track,'collect' if a.action in ('collect','restore') else 'dispatch')
    items=[{k:i[k] for k in ('project','id','track','spec')} for i in items]
    for i in items:i['transport']='dn-cli'
    print(json.dumps(dict(track=a.track,planned=[x['id'] for x in items],skip=skipped),ensure_ascii=False),flush=True)
    if not items or (a.action=='dispatch' and not a.authorized):return
    if a.action=='restore':
        require(a.backup,'仅从本人原工作目录恢复，需 --backup')
        for i in items:restore(root,i,a.backup.resolve())
        return
    desktop=getattr(a,'desktop',False)
    device=ready(client,project,a.action=='dispatch',archive=a.action=='collect' and not desktop)
    if a.action=='collect':
        problems=[]
        for i in items:
            try:collect(client,root,i,desktop)
            except (ValueError,OSError,subprocess.SubprocessError) as e:problems.append(i['id']+' '+str(e))
        require(not problems,' / '.join(problems))
        return
    quotes=[quote(client,root,i,a.action=='quote') for i in items]
    if a.action=='quote':return
    for t in quotes:
        result=t.get('result') or {}
        require(t['state']=='succeeded' and result.get('state')=='succeeded' and t['deviceId']==device,'报价未完成或设备变更，暂不生成')
        require(result.get('priced') is True or a.accept_unpriced,'费用待确认，需本人明确授权按实际账单执行')
    for item in items:
        req,media,dl=wb.paths(root,item['id'],item['track'])
        r=dict(item,node=None,requestId='cli_'+str(uuid.uuid4()))
        with spaced():
            require(ready(client,project,True)==device,'设备已变化')
            require(not media.exists() and not dl.exists() and not req.exists(),'该轨已存在记录')
            write(req,r)
            t=submit(client,'generate',r)
        print(item['id'],t['state'],r['requestId'],flush=True)
        require(t['state'] in ('queued','running','checking','succeeded'),'状态待核，停止后续提交')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('info','quote','dispatch','collect','restore'))
    p.add_argument('work',type=Path)
    p.add_argument('--client',type=Path,default=CLIENT);p.add_argument('--project')
    p.add_argument('--track',choices=['speech','music','sfx']);p.add_argument('--ids',nargs='+')
    p.add_argument('--backup',type=Path)
    p.add_argument('--desktop',action='store_true',help='仅收件时从桌面执行器读取同一原件')
    p.add_argument('--authorized',action='store_true');p.add_argument('--accept-unpriced',action='store_true')
    try:run(p.parse_args())
    except (ValueError,KeyError,TypeError,IndexError,OSError,subprocess.SubprocessError) as e:p.error(str(e))
