"""Bind an authorized workbench download to its prepared script and local edit."""
from pathlib import Path
import argparse,json,hashlib
from provenance import norm,verify

def read(f):return json.loads(f.read_text('utf-8-sig'))

def attach(jobs,receipt,plan,base):
    if receipt.get('status')!='completed':raise ValueError('回件状态未确认，按原单查询，不重发')
    found=[j for j in jobs if j['id']==receipt['id']]
    if len(found)!=1:raise ValueError('回件稿号缺失或重复')
    item=found[0]
    text=item['speech']['input']
    if hashlib.sha256(text.encode('utf8')).hexdigest()!=item['text_sha256'] or receipt['text_sha256']!=item['text_sha256']:raise ValueError('文稿已变化或回件不匹配')
    if norm(text)!=norm(receipt['transcript']):raise ValueError('实际配音和备稿不一致，请核对原单与录音')
    if receipt['voice_control']=='prompt' and receipt.get('applied_direction')!=item['speech']['direction']:
        raise ValueError('请核对实际传给音色控制栏的描述')
    if receipt.get('music_prompt')!=item['music']['prompt']:raise ValueError('配乐描述与备稿不一致')
    proof={k:receipt[k] for k in ['voice_model','music_model','voice_ref','music_ref','voice_control','raw_voice','raw_music','transcript','preflight_checked','audio_review']}
    proof.update(editor='codex',voice_provider='workbench',music_provider='workbench',voice_direction=item['speech']['direction'],speaker=receipt.get('speaker'),music_prompt=item['music']['prompt'],creative_id=item['id'],text_sha256=item['text_sha256'])
    if item.get('speech',{}).get('model')=='Seed Audio 1.5' and not all(receipt.get(x) for x in ('voice_sha256','music_sha256')):
        raise ValueError('先完成 Seed 双轨下载验证和试听回执')
    if 'voice_sha256' in receipt or 'music_sha256' in receipt:
        from provenance import sha
        for track in ('voice','music'):
            if sha((base/receipt['raw_'+track]).resolve())!=receipt.get(track+'_sha256'):raise ValueError('原件与已试听回执不一致')
        if receipt['voice_model']!='Seed Audio 1.5' or receipt['music_model']!='Seed Audio 1.5':raise ValueError('模型与工作台记录不一致')
    plan['production']=proof
    proof['locked']=verify(plan,base,True)
    return plan
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('jobs','receipt','plan','output'):p.add_argument(name,type=Path)
    a=p.parse_args()
    if a.plan.resolve().parent!=a.output.resolve().parent:p.error('新清单保持在源清单目录')
    result=attach(read(a.jobs),read(a.receipt),read(a.plan),a.plan.resolve().parent)
    with a.output.open('x',encoding='utf8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print('完成文件绑定，来源依据工作台回执，尚需双版复核。')

