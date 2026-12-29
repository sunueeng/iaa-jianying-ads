"""Prepare the two verified Seed audio stems locally, preserving the original narration."""
from pathlib import Path
from workbench import read,recorded,load_job,write
import argparse, subprocess as sp, math, tempfile
def prepare(root,num):
    job=load_job(root,num)
    receipt=read(root/(num+'.receipt.json'))
    if receipt.get('audio_review')!='listened' or receipt.get('status')!='completed' or receipt['id']!=num:
        raise ValueError('请先逐轨试听，完成回执')
    v=recorded(root,job,'speech');b=recorded(root,job,'music')
    if v[0]!=b[0] or v[2]['sha256']!=receipt['voice_sha256'] or b[2]['sha256']!=receipt['music_sha256']:
        raise ValueError('原件或画布与试听记录不一致')
    duration=v[2]['seconds']
    frames=math.ceil((duration+.1)*30)
    seconds=frames/30
    if seconds>50:raise ValueError('旁白超过片长上限，请复核原稿，不能直接截断')
    # Align a short original score without stretching the gameplay or truncating the voice.
    scale=b[2]['seconds']/(seconds+.14)
    if scale<.94:raise ValueError('配乐过短，请按乐句另做过渡并复听，禁止补空白或自动重发')
    tempo=round(min(scale,1.05),5) if scale<=1.08 else 1.0
    bed_length=seconds+.12
    dst=Path(tempfile.mkdtemp(dir=root,prefix=num+'-mix-'))
    for stem,item,fx,limit in [('voice',v,'highpass=f=65,loudnorm=I=-16:TP=-2.5:LRA=8',seconds),
                                ('music',b,f'atempo={tempo},loudnorm=I=-18.5:TP=-2:LRA=9',bed_length)]:
        sp.run(['ffmpeg','-nostdin','-v','error','-n','-i',str(item[1]),'-vn','-af',fx+',aresample=48000,apad',
                '-t',str(limit),'-ac','2',str(dst/(stem+'.wav'))],check=True)
    settings=dict(voice=str(dst/'voice.wav'),bgm=str(dst/'music.wav'),frames=frames,seconds=seconds,bed_tempo=tempo)
    write(dst/'settings.json',settings)
    return settings
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('work',type=Path);a.add_argument('--id',required=True);args=a.parse_args()
    print(prepare(args.work.resolve(),args.id))

