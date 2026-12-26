"""Prepare only a standalone Jianying text-reading draft. Never control or start the editor."""
from pathlib import Path
import json,sys,time,uuid,argparse,shutil

def prepare(lines,work,drafts,review=None,sources=()):
    from copydesk import guard
    guard(lines,review,sources)
    import pyJianYingDraft as d
    if not lines or any(not x.strip() for x in lines):raise ValueError('每行一份完整口播稿')
    name='IAA-朗读-'+uuid.uuid4().hex[:10]
    work=work.resolve();work.mkdir(exist_ok=True,parents=True)
    parent=drafts.resolve() if drafts else work
    if not parent.is_dir():raise ValueError('未确认有效剪映草稿根目录')
    if (parent/name).exists():raise FileExistsError(name)
    project=d.DraftFolder(str(work)).create_draft(name,720,1280,allow_replace=False)
    project.append_track(d.TrackSpec(d.TrackType.text,'原生朗读'))
    positions=[];start=0
    for j,line in enumerate(lines,1):
        seconds=max(45,len(line)//3+15)
        project.add_segment(d.TextSegment(line,d.Timerange(start*1000000,(seconds-2)*1000000),style=d.TextStyle(size=6,align=1,auto_wrapping=True)),'原生朗读')
        positions.append(dict(number=j,start=start,text=line))
        start+=seconds
    project.save()
    folder=work/name
    content=folder/'draft_content.json';data=json.loads(content.read_text(encoding='utf8'))
    data['id']=str(uuid.uuid4()).upper()
    content.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    meta=folder/'draft_meta_info.json';obj=json.loads(meta.read_text(encoding='utf8'))
    now=int(time.time()*1e6)
    obj.update(draft_id=data['id'],draft_name=name,draft_root_path=parent.as_posix(),draft_fold_path=(parent/name).as_posix(),tm_duration=data['duration'],tm_draft_create=now,tm_draft_modified=now)
    meta.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf8')
    (work/(name+'.json')).write_text(json.dumps(positions,ensure_ascii=False,indent=2),encoding='utf8')
    if parent!=work:shutil.copytree(folder,parent/name)
    return parent/name

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('scripts',type=Path);p.add_argument('work',type=Path)
    p.add_argument('--drafts',type=Path,help='已核实的剪映草稿根目录；省略则只在工作区生成')
    p.add_argument('--events',type=Path)
    p.add_argument('--review',type=Path)
    a=p.parse_args()
    from copydesk import lines_from,adjacent_events
    try:
        review=json.loads(a.review.read_text(encoding='utf-8-sig')) if a.review else None
        print(prepare(lines_from(a.scripts),a.work,a.drafts,review,adjacent_events(a.scripts,a.events)))
    except (ValueError,OSError) as exc:
        p.error(str(exc))
