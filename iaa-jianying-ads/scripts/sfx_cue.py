"""Suggest a single 30 fps edit cue for an auditioned isolated transient."""
from pathlib import Path
import argparse,subprocess,json,math
import numpy as np
import workbench as wb

def locate(y):
    if not len(y) or not np.isfinite(y).all() or np.max(np.abs(y))<.001:
        raise ValueError('无有效音效')
    power=np.mean(np.pad(y*y,(0,(-len(y))%480)).reshape(-1,480),axis=1)
    hot=np.flatnonzero(power>=power.max()*.001)
    first=max(0,int(hot[0])-3)
    last=min(len(power),int(hot[-1])+11)
    peak=int(power.argmax())
    return first/100,math.ceil((last-first)*.3),int((peak-first)*.3)

def cue(root,num,at,db):
    j=wb.load_job(root,num)
    _,p,meta=wb.recorded(root,j,'sfx')
    if not meta.get('assetId') or meta.get('transport')!='dn-cli':raise ValueError('核对原单')
    if not 0<=at<50 or not -60<=db<=0:raise ValueError('检查秒数和增益')
    y=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-nostdin','-i',str(p),'-ac','1','-ar','48000','-f','f32le','-']),dtype='<f4')
    start,frames,peak=locate(y)
    if round(at*30)<peak or frames>240:raise ValueError('起音过早或音效太长，试听后手动选择片段')
    return dict(file=p.name,event=j['sfx']['event'],asset=meta['assetId'],at=at,frames=frames,
                peak_frame=peak,db=db,sha256=meta['sha256'],**{'in':start})

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('work',type=Path)
    a.add_argument('--id',required=True)
    a.add_argument('--at',type=float,required=True,help='接触时刻，单位秒')
    a.add_argument('--db',type=float,default=-12)
    a.add_argument('--listened',action='store_true',required=True)
    p=a.parse_args()
    print(json.dumps(cue(p.work,p.id,p.at,p.db),ensure_ascii=False))
