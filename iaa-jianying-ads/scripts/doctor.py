"""Local-only readiness probes. No app launch, installation, login, or network."""
import argparse,sys,shutil,subprocess,json,os,tempfile,importlib,importlib.metadata
from pathlib import Path

def probe(work,font=None,mp4_only=False):
    work=work.resolve()
    issues=[];checks={'node':shutil.which('node'),'canvas_cli_cached':(Path.home()/'.cache'/'iaa-jianying-ads'/'cli'/'dn.cjs').is_file(),'desktop_worker':'NOT_CHECKED','ego_browser':shutil.which('ego-browser'),'browser_status':'NOT_CHECKED','seed_audio':'NOT_CHECKED'}
    def record(key,ok,help_text):
        checks[key]=bool(ok)
        if not ok:issues.append(help_text)
    checks['python_executable']=sys.executable
    record('python',sys.version_info>=(3,11),'选择 Python 3.11 或 3.12')
    for mod in ['PIL.ImageFont','numpy']:
        try:
            m=importlib.import_module(mod)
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
    try:
        import typography
        checks['bundled_fonts']=typography.inspect()
    except Exception as e:record('bundled_fonts',False,'检查内置字体和许可 '+str(e))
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
                pending=['用 seed_cli.py info 验证配对、目标项目及独立执行器；本地缓存不代表已经登录','核对制作代号、稿号和工作台回件','预览双版字幕、海报和成片'],ready_for_production=False)

def require_local(work,draft):
    result=probe(work,mp4_only=not draft)
    if result['blocking_local']:raise RuntimeError(' / '.join(result['blocking_local']))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('workspace',type=Path)
    ap.add_argument('--font')
    ap.add_argument('--mp4-only',action='store_true')
    a=ap.parse_args()
    info=probe(a.workspace,font=a.font,mp4_only=a.mp4_only)
    print(json.dumps(info,ensure_ascii=False,indent=2))
    sys.exit(1 if info['blocking_local'] else 0)
