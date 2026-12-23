"""Validate declared production route and lock listened-to resources to a specific edit."""
import argparse,json,hashlib,subprocess,re,unicodedata
from pathlib import Path

def sha(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKC',s).casefold() if c.isalnum())

def route(plan):
    proof=plan.get('production') or {}
    if proof.get('editor')!='codex' or proof.get('voice_provider')!='jianying_native':
        raise ValueError('仅接受 Codex 主剪和剪映原生朗读。请先运行 doctor.py，再获取原生配音，禁止委派剪映 AI。')
    if proof.get('mode') not in ('native_ui','existing_native','native_tts_only'):
        raise ValueError('必须使用独立原生朗读或已核实的剪映原声')
    if not isinstance(proof.get('voice_name'),str) or not proof['voice_name'].strip() or proof.get('listened') is not True:
        raise ValueError('缺少音色名称或未逐条试听核稿')
    if proof.get('voice_name') not in ('游戏解说男','娱记妹') and proof.get('user_selected_native_voice') is not True:
        raise ValueError('非默认剪映音色须本轮用户明确指定')
    if proof.get('font_checked') is not True or not str(proof.get('font_name') or '').strip():
        raise ValueError('请先确认剪映字体及字效方案')
    if proof.get('preflight_checked') is not True:
        raise ValueError('请先完成首次使用/本轮环境核对')
    if proof.get('font_name')!=plan.get('draft_font','兰亭圆'):
        raise ValueError('核对的字体与剪映草稿字体不一致')
    if not isinstance(proof.get('transcript'),str):raise ValueError('需要实听文稿')
    text=norm(''.join(c['text'] for c in plan['captions']))
    if not text or text!=norm(proof.get('transcript','')):
        raise ValueError('实听文稿与字幕不一致，先纠错、对齐数字和读法')
    return proof

def verify(plan,base,bind=False):
    proof=route(plan)
    assets={'raw_voice':proof.get('raw_voice'),'voice':plan.get('voice'),'font':plan.get('font')}
    if plan.get('accent_font'):assets['accent_font']=plan['accent_font']
    hashes={}
    for key,name in assets.items():
        if not name:raise ValueError('缺少 '+key)
        path=(base/name).resolve(strict=True)
        hashes[key]=sha(path)
        if bind and key in ('raw_voice','voice'):
            result=subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries','stream=codec_name','-of','csv=p=0',str(path)])
            if not result.strip():raise ValueError('未找到音轨 '+key)
    record={k:proof[k] for k in ('editor','voice_provider','mode','voice_name','font_name','transcript')}
    hashes['declaration']=hashlib.sha256(json.dumps(record,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    if not bind and hashes!=proof.get('locked'):
        raise ValueError('原声、配音、文稿或字体未绑定或已变更；复核后运行 provenance.py')
    return hashes

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('edit',type=Path);ap.add_argument('new_edit',type=Path)
    args=ap.parse_args()
    if args.edit.resolve().parent!=args.new_edit.resolve().parent:ap.error('输出必须和 edit 在同一目录，避免相对路径失效')
    plan=json.loads(args.edit.read_text(encoding='utf-8-sig'))
    hashes=verify(plan,args.edit.parent,True)
    plan['production']['locked']=hashes
    with args.new_edit.open('x',encoding='utf8') as f:json.dump(plan,f,ensure_ascii=False,indent=2)
    print('已绑定文件与试听声明。哈希只能检查是否换件，不能认证声音来源。')
