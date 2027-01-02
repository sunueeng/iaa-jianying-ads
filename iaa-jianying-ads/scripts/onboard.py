"""Local readiness and optional read-only device check. Never pairs or starts workers."""
import argparse,json,subprocess,shutil,sys
from pathlib import Path
import doctor,seed_cli as cli

def install_client():
    import urllib.request,os,tempfile
    target=cli.CLIENT
    if target.is_symlink():raise ValueError('请人工核对客户端目录')
    if target.exists():
        if cli.digest(target)==cli.CLIENT_HASH:return
        if cli.digest(target)!='8c5822e05ba3e3ee1fd85072451765e31cdb73cb87c8970d7218b578c5c89625':
            raise ValueError('已有其他版本，不覆盖。请核实官方说明')
    url='https://dn-img.vigame.cn/api/canvas-v2/cli/v2/dn.cjs'
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        dest=Path(tmp)/'dn.cjs'
        with urllib.request.urlopen(url,timeout=35) as response:
            if response.geturl()!=url:raise ValueError('核实官方下载地址')
            dest.write_bytes(response.read(8*1024*1024))
        if cli.digest(dest)!=cli.CLIENT_HASH:raise ValueError('官方文件已更新，本版未核实，保持原状')
        if target.exists():
            backup=target.with_name('dn-r422.cjs.bak')
            if not backup.exists():
                with backup.open('xb') as f:f.write(target.read_bytes())
            if cli.digest(backup)!=cli.digest(target):raise ValueError('旧版备份不一致')
        os.replace(dest,target)

def evaluate(client,online=False,project=None):
    out={'archive_access':False,'can_request_quote':False,'generation_permission':False,
         'connection':'not_checked','worker':'not_checked','next':[]}
    if not shutil.which('node'):
        out['next'].append('使用 Node.js 22+，优先找 Codex 自带的 node 并在当前进程加入 PATH。')
        return out
    version=subprocess.check_output(['node','-v'],timeout=10).decode().strip()
    out['node']=version
    if int(version.lstrip('v').split('.')[0])<22:out['next'].append('需要 Node.js 22+。')
    out['client']='missing' if not client.is_file() else ('verified' if cli.digest(client)==cli.CLIENT_HASH and client.name=='dn.cjs' else 'unverified')
    if out['client']!='verified':out['next'].append('按 references/cli.md 下载并核验官方客户端，保留旧版。')
    if out['next']:return out
    if not online:
        out['next'].append('加 --online 核对设备及执行器，只检查，不生成。')
        return out
    try:
        d=cli.call(client,'info').get('device') or {}
    except ValueError as e:
        if 'PAIR_REQUIRED' not in str(e):raise
        d={}
    if d.get('revoked') or not d.get('readyToWork'):
        out['connection']='needs_pair_or_check'
        out['next'].append('先查 info 的具体原因，仅 PAIR_REQUIRED 时 connect --web 后 wait，本人授权目标画布。')
        return out
    state=cli.call(client,'worker','status').get('state')
    out.update(connection='paired',selected=d.get('selected'),permission=d.get('permission'),worker=state)
    if not project or d.get('selected')!=project:
        out['next'].append('当前目标未核对。确认项目编号再加 --project，不能自行切画布。')
    else:
        out.update(archive_access=True,can_request_quote=state=='ready',generation_permission=d.get('permission')=='generate')
        if not out['generation_permission']:out['next'].append('不具备生成权限，下载历史归档无需扩大权限。')
    if state!='ready':
        out['next'].append({'login_required':'需本人在官方独立登录窗口完成登录。','sign_in':'请在已打开的官方窗口登录。','awaiting_approval':'等待本人确认设备授权，勿反复拉起窗口。'}.get(state,'核对 worker status 和原队列，避免唤醒未知计费任务。'))
    elif out['can_request_quote']:out['next'].append('按本项目 models、schema、quote 核对能力与费用，未提交生成。')
    return out

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('work',type=Path)
    a.add_argument('--install-client',action='store_true',help='从动能官方固定地址安装本版校验过的 CLI')
    a.add_argument('--online',action='store_true')
    a.add_argument('--project',type=cli.wb.project_id)
    a.add_argument('--client',type=Path,default=cli.CLIENT)
    p=a.parse_args()
    if p.install_client:
        if p.client!=cli.CLIENT:a.error('安装仅适用于本人默认缓存目录')
        try:install_client()
        except (ValueError,OSError) as exc:a.error(str(exc))
    r=doctor.probe(p.work)
    try:r['workbench']=evaluate(p.client.expanduser().resolve(),p.online,p.project)
    except (OSError,ValueError,subprocess.SubprocessError,KeyError) as e:
        r['workbench']={'connection':'unknown','next':['检查网络、官方 info 和 worker status。不要重复配对或发单。'],'error_type':type(e).__name__}
    r['pending']=r['workbench']['next']+r['pending'][1:]
    print(json.dumps(r,ensure_ascii=False,indent=2))
    sys.exit(1 if r['blocking_local'] or r['workbench'].get('client')!='verified' or (p.online and r['workbench']['connection']!='paired') else 0)
