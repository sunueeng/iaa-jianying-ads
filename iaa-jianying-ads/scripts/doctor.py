"""Local-only readiness probes. No app launch, installation, login, or network."""
import argparse,sys,shutil,subprocess,json,os,tempfile,importlib,importlib.metadata
from pathlib import Path

def probe(work,client=None,drafts=None,font=None,mp4_only=False):
    work=work.resolve()
    issues=[];checks={}
    def record(key,ok,help_text):
        checks[key]=bool(ok)
        if not ok:issues.append(help_text)
    record('python',sys.version_info>=(3,11),'选择 Python 3.11 或 3.12')
    for mod in ['PIL.ImageFont','numpy']+([] if mp4_only else ['pyJianYingDraft']):
        try:
            m=importlib.import_module(mod)
            if mod=='pyJianYingDraft':
                for attr in ['DraftFolder','TrackSpec','TextSegment','VideoSegment','AudioSegment']:
                    getattr(m,attr)
                checks['draft_version']=importlib.metadata.version('pyJianYingDraft')
                if checks['draft_version']!='0.3.1':raise ValueError('需已测试的 0.3.1')
            checks[mod]=True
        except Exception as e:record(mod,False,f'在当前 Python 环境安装 requirements.txt，{mod} 检查失败 {e}')
    for binary in ['ffmpeg','ffprobe']:
        try:
            subprocess.run([binary,'-version'],check=True,capture_output=True,timeout=10)
            checks[binary]=True
        except Exception:record(binary,False,'检查 PATH 中的 '+binary)
    if checks['ffmpeg']:
        for flag,name in [('-encoders','libx264'),('-encoders','aac'),('-filters','ass')]:
            result=subprocess.run(['ffmpeg','-hide_banner',flag],capture_output=True,text=True,errors='replace',timeout=15)
            record(name,any(len(t.split())>1 and t.split()[1]==name for t in result.stdout.splitlines()),'FFmpeg 缺少 '+name)
    local=Path.home()/'AppData/Local/JianyingPro'
    app=Path(client) if client else None
    candidates=[app] if app else [local/'Apps/JianyingPro.exe',*local.glob('Apps/*/JianyingPro.exe')]
    checks['client_hint']='检测到应用文件' if any(p.is_file() for p in candidates) else '未定位，需核实自定义安装位置或使用安装状态工具'
    root=Path(drafts) if drafts else local/'User Data/Projects/com.lveditor.draft'
    checks['draft_directory_detected']=root.is_dir()
    checks['font_candidates']=sum(1 for p in (local/'User Data/Cache/effect').glob('*/**/FZLanTY*.TTF'))
    if font:
        try:
            from PIL import ImageFont
            checks['font']=ImageFont.truetype(str(font),32).getname()[0]
        except Exception:record('font',False,'指定字体不可读，请核对原生字体资源')
    try:
        work.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryFile(dir=work) as f:f.write(b'check')
        checks['free_GiB']=round(shutil.disk_usage(work).free/2**30,2)
    except OSError as e:record('workspace',False,'工作目录不可写 '+str(e))
    return dict(local_checks=checks,blocking_local=issues,editor='codex',mcp_required=False,
                pending=['由宿主检查 MCP 是否可用（可选）及桌面操作能力','核对实际剪映安装、登录、音色权益、前台授权或已有对应剪映原声','确认字体与字效、音画授权、海报能力及素材可读性','代号、产品、草稿位置和磁盘空间'],ready_for_production=False)

def require_local(work,draft):
    result=probe(work,mp4_only=not draft)
    if result['blocking_local']:raise RuntimeError(' / '.join(result['blocking_local']))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('workspace',type=Path)
    ap.add_argument('--client');ap.add_argument('--drafts');ap.add_argument('--font')
    ap.add_argument('--mp4-only',action='store_true')
    a=ap.parse_args()
    info=probe(a.workspace,a.client,a.drafts,a.font,a.mp4_only)
    print(json.dumps(info,ensure_ascii=False,indent=2))
    sys.exit(1 if info['blocking_local'] else 0)
