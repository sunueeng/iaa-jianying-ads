"""Rebuild a local review copy from editable ASS and separate stems without any account."""
import json,subprocess as sp,argparse
from pathlib import Path
from check import inspect

def compose(folder,destination):
    folder=folder.resolve();dst=destination.resolve()
    d=json.loads((folder/'timeline.json').read_text('utf-8-sig'))
    if d.get('format')!='codex-iaa/1' or d.get('fps')!=30 or dst.exists():raise ValueError('需要 30 fps 工程和未占用的输出文件')
    def asset(name):
        p=(folder/name).resolve(strict=True)
        if not p.is_relative_to(folder) or not p.is_file():raise ValueError('仅限工程内本地文件')
        return str(p)
    cmd=['ffmpeg','-nostdin','-v','error','-n']
    v=[];a=[];filters=[];pos=0
    for j,s in enumerate(d['video']):
        if s['start']!=pos or int(s['frames'])<=0:raise ValueError('复核镜头起止时间')
        cmd+=['-threads','2','-i',asset(s['file'])]
        filters.append(f"[{j}:v]trim=end_frame={int(s['frames'])},setpts=PTS-STARTPTS[v{j}]")
        v.append(f'[v{j}]');pos+=s['frames']
    if pos!=d['frames']:raise ValueError('镜头与工程时长不符')
    filters.append(''.join(v)+f'concat=n={len(v)}:v=1:a=0,ass=subs.ass:fontsdir=fonts[v]')
    for i,s in enumerate(d['audio']):
        cmd+=['-i',asset(s['file'])]
        start=int(s['start']);n=int(s['frames']);db=float(s['db'])
        if start<0 or n<=0 or start+n>pos or not -100<=db<=12:raise ValueError('音轨范围或增益错误')
        filters.append(f'[{i+len(v)}:a]aresample=48000,atrim=end_sample={n*1600},volume={db}dB,adelay={start*1600}S:all=1[a{i}]')
        a.append(f'[a{i}]')
    filters.append(''.join(a)+f'amix=inputs={len(a)}:normalize=0,alimiter=limit=0.93:latency=1,atrim=end_sample={pos*1600}[a]')
    sp.run(cmd+['-filter_complex_threads','2','-filter_complex',';'.join(filters),'-map','[v]','-map','[a]','-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast','-crf','15','-threads','4','-r','30','-c:a','aac','-b:a','224k','-movflags','+faststart',str(dst)],cwd=folder,check=True)
    result=inspect(dst,'vertical' if d['height']>d['width'] else 'horizontal')
    if result['errors'] or result['frames']!=pos:raise ValueError(result)
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('project',type=Path);ap.add_argument('new_mp4',type=Path);args=ap.parse_args()
    print(compose(args.project,args.new_mp4))

