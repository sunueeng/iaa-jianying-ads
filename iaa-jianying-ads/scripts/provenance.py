"""Check local workbench receipts and bind exact files. Never submit or retry jobs."""
import json,hashlib,subprocess,unicodedata,argparse
from pathlib import Path
import typography

def sha(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def norm(text):
    return ''.join(c for c in unicodedata.normalize('NFKC',text).casefold() if c.isalnum())

def route(plan):
    typography.defaults(plan)
    p=plan.get('production') or {}
    if p.get('editor')!='codex' or p.get('voice_provider')!='workbench' or p.get('music_provider')!='workbench':
        raise ValueError('本版由 Codex 主剪，配音和原创音乐需素材工作台实际回件')
    if p.get('voice_control') not in ('prompt','preset'):
        raise ValueError('记录工作台实际支持的音色控制方式')
    for k in ('voice_model','music_model','voice_direction','voice_ref','music_ref','music_prompt','transcript','raw_voice','raw_music'):
        if not isinstance(p.get(k),str) or not p[k].strip():raise ValueError('缺少 '+k)
    if p['voice_control']=='preset' and not str(p.get('speaker') or '').strip():raise ValueError('记录实际使用的 speaker')
    if p.get('audio_review') not in ('listened','asr_and_signal') or p.get('preflight_checked') is not True:
        raise ValueError('需先核对音频与开工环境，听感和识别结果分开记录')
    if p['voice_ref']==p['music_ref']:raise ValueError('配音和音乐应有独立的来源标识')
    if not norm(p['transcript']) or norm(p['transcript'])!=norm(''.join(c['text'] for c in plan['captions'])):
        raise ValueError('配音稿和字幕不一致')
    return p

def verify(plan,base,bind=False):
    p=route(plan)
    assets={k:plan.get(k) for k in ('voice','bgm','font','accent_font')}
    assets.update(raw_voice=p['raw_voice'],raw_music=p['raw_music'])
    digest={}
    for k,name in assets.items():
        if not name:raise ValueError('缺少 '+k)
        path=(base/name).resolve(strict=True)
        digest[k]=sha(path)
        if bind and k in ('voice','raw_voice','bgm','raw_music'):
            a=subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries','stream=codec_name','-of','csv=p=0',str(path)])
            if not a.strip():raise ValueError('没有音轨 '+k)
    if digest['raw_music']==digest['raw_voice'] or digest['voice']==digest['bgm']:raise ValueError('配音与音乐指向相同内容')
    typography.require(base/plan['font'],p['transcript'])
    digest['declaration']=hashlib.sha256(json.dumps({k:v for k,v in p.items() if k!='locked'},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    if not bind and digest!=p.get('locked'):raise ValueError('回件、音频、文稿或字体变更，复核再绑定')
    return digest

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('edit',type=Path);ap.add_argument('new_edit',type=Path)
    args=ap.parse_args()
    if args.edit.resolve().parent!=args.new_edit.resolve().parent:ap.error('输出必须和 edit 在同一目录')
    plan=json.loads(args.edit.read_text('utf-8-sig'))
    hashes=verify(plan,args.edit.parent,True)
    plan['production']['locked']=hashes
    with args.new_edit.open('x',encoding='utf8') as f:json.dump(plan,f,ensure_ascii=False,indent=2)
    print('已绑定本地文件及记录。哈希只核对变更，不能认证模型、授权或试听。')

