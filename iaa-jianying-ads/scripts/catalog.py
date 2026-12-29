"""List local candidate sounds from an explicitly chosen directory. No copies or network."""
import sys,subprocess as sp,json,hashlib,argparse
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('directory',type=Path)
p.add_argument('--history',type=Path,help='Earlier batch plan JSON with source_id or original file')
args=p.parse_args()
root=args.directory.resolve(strict=True)
if not root.is_dir() or root==Path(root.anchor):p.error('choose one audio folder')
counts={}
def digest(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
if args.history:
    for row in json.loads(args.history.read_text(encoding='utf-8-sig'))['items']:
        info=row['music']
        keys={str(info.get(k,'')).lower() for k in ['source_id','sha256']}
        if info.get('original'):
            source=args.history.parent/info['original']
            if source.is_file():keys.add(digest(source))
        for key in keys:
            if key:counts.setdefault(key,set()).add(str(row['id']))
rows=[];skipped=[]
for f in root.rglob('*'):
    if f.suffix.lower() not in ('.wav','.mp3','.flac','.m4a','.aac','.ogg','.opus','.aif','.aiff') or not f.is_file():continue
    if not f.resolve().is_relative_to(root):continue
    try:
        meta=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries','stream=codec_name:format=duration:format_tags=title,artist','-of','json',str(f)],timeout=20))
        if not meta['streams']:raise ValueError('missing audio stream')
        fmt=meta['format'];d=round(float(fmt['duration']),3)
        sha=digest(f);tags=fmt.get('tags',{})
        rows.append(dict(file=str(f),sha256=sha,seconds=d,title=tags.get('title'),artist=tags.get('artist'),
            audition='先听短音效' if d<12 else '先听乐句或长音效',
            previous=sorted(counts.get(sha,set())|counts.get(f.stem.lower(),set())),rights_confirmed=False))
    except (ValueError,sp.SubprocessError,KeyError,OSError) as err:skipped.append([str(f),str(err)])
rows.sort(key=lambda r:(len(r['previous']),r['seconds'],r['file']))
print(json.dumps(dict(files=rows,unreadable=skipped),ensure_ascii=False,indent=2))
if not rows:sys.exit(1)

