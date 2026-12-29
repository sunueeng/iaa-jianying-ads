"""Project-local typefaces. No installs, cache directories or platform font discovery."""
from pathlib import Path
from functools import lru_cache
from PIL import ImageFont
import json,shutil,hashlib
FOLDER=Path(__file__).resolve().parents[1]/'assets'/'fonts'
BODY=FOLDER/'ResourceHanRoundedCN-Bold.ttf'
ACCENT=FOLDER/'ZCOOLKuaiLe-Regular.ttf'

@lru_cache(maxsize=16)
def table(path,size,stamp):
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    bundled=json.loads((FOLDER/'coverage.json').read_text('utf8'))
    if digest in bundled:return frozenset(bundled[digest])
    if path in (BODY,ACCENT):raise ValueError('内置字体与字库清单不一致，请恢复同一版本的字体文件')
    try:from fontTools.ttLib import TTFont
    except ImportError:raise ValueError('自选授权字体需先安装 fonttools 检查字库，内置字体不需要')
    with TTFont(str(path),lazy=True) as tt:
        return frozenset(map(chr,(tt.getBestCmap() or {}).keys()))

def charset(path):
    stat=path.stat()
    return table(path,stat.st_size,stat.st_mtime_ns)

def unsupported(path,text):
    chars=charset(path)
    return ''.join(sorted({c for c in text if not c.isspace() and c not in chars}))

def require(path,text):
    missing=unsupported(path,text)
    if missing:raise ValueError(f'{path.name} 缺字 {missing}，选择已授权且覆盖这些字的本地字体后重排')
    return ImageFont.truetype(str(path),48).getname()[0]

def defaults(plan):
    plan.setdefault('font',str(BODY))
    plan.setdefault('accent_font',str(ACCENT))
    return plan

def licenses(fonts):
    for f in FOLDER.glob('*-OFL.txt'):
        shutil.copyfile(f,fonts/f.name)

def inspect():
    sample='开局烤肠夹面包，谁敢半夜开门？下载试试！相关场景需达到一定关卡/条件，触发相关支线/奖励玩法'
    info={}
    for f in (BODY,ACCENT):
        info[f.name]=dict(family=ImageFont.truetype(str(f),48).getname(),coverage=len(charset(f)),missing=unsupported(f,sample),sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    require(BODY,sample)
    if not all((FOLDER/n).is_file() for n in ('ZCOOL-OFL.txt','RHR-OFL.txt')):raise ValueError('缺少字体授权文件')
    return info
if __name__=='__main__':print(json.dumps(inspect(),ensure_ascii=False,indent=2))

