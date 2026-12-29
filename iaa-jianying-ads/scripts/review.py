"""Collect successful local versions for click-through review. Keep source folders intact."""
from pathlib import Path
import argparse,json,shutil
from batch import read,valid,save
from check import inspect

def main():
    from paired import collect,product,code
    ap=argparse.ArgumentParser()
    ap.add_argument('run',type=Path);ap.add_argument('folder',type=Path)
    ap.add_argument('--draft',action='store_true')
    ap.add_argument('--zip',action='store_true',help='在日期目录旁生成仅含双版成片的同名 ZIP')
    a=ap.parse_args();run=a.run.resolve();job=read(run/'resolved.json')
    game=product(job.get('product'))
    collect(run,a.folder.resolve()/game,code(job.get('operator')),game,a.draft,a.zip)

def page(target,records,run):
    save(target/'index.json',records)
    shutil.copyfile(run/'plan-check.json',target/'checks.json')
    html="""<!doctype html><html lang="zh"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>IAA 素材审片</title>
    <style>body{margin:4vh auto;max-width:1050px;display:grid;grid-template-columns:1.1fr 1fr;gap:28px;background:#10161b;color:#ecf6f4;font:16px/1.7 system-ui}video{width:100%;max-height:88vh;background:#000}section{padding:14px}button{font:inherit;color:inherit;padding:7px 12px;margin:4px;border:none;background:#27343e;border-radius:6px;cursor:pointer}button[aria-pressed=true]{background:#007362}a{color:#95efcd}small{color:#acd4c7}@media(max-width:720px){body{display:block}video{max-height:56vh}}</style>
    <video controls playsinline></video><section><small>IAA　/　内部审片</small><h2></h2><nav></nav><label><input checked type="checkbox"> 顺序连播</label>　<a>单独打开</a><p></p><aside></aside></section>
    <script>const data=__ROWS__,q=s=>document.querySelector(s),v=q('video');let now=0;
    function show(i,play){now=i;const r=data[i];v.src=r.file;q('h2').textContent=r.file.split('/').pop()+' · '+r.action;q('p').textContent=r.script;q('aside').textContent='♫ '+r.music+'　'+r.seconds+' 秒';q('a').href=r.file;document.querySelectorAll('button').forEach((b,j)=>b.setAttribute('aria-pressed',j===i));if(play)v.play().catch(()=>{});}
    data.forEach((r,i)=>{let b=document.createElement('button');b.textContent=r.id;b.onclick=()=>show(i,true);q('nav').append(b)});v.onended=()=>{if(q('input').checked&&now+1<data.length)show(now+1,true)};show(0,false)</script></html>"""
    (target/'审片.html').write_text(html.replace('__ROWS__',json.dumps(records,ensure_ascii=False).replace('<','\\u003c')),encoding='utf8')
    print(target/'审片.html')
if __name__=='__main__':main()
