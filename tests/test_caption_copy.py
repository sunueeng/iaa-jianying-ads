"""Rendered typography and pre-recording editorial checks with synthetic examples."""
import unittest,sys,tempfile,subprocess,re,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'iaa-jianying-ads'/'scripts'))
from PIL import Image
from copydesk import inspect_text,validate
from prepare_voice import make
from studio import caption_file,WARN
import typography

class Captions(unittest.TestCase):
    def render(self,vertical,text,role='body',word=None,narrow=False):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder=Path(tmp.name)
        w,h=(720,1280) if vertical else (1280,720)
        plan={'captions':[dict(text=text,role=role,emphasis=word,start=0,end=60)]}
        if narrow:plan['_game_width']=405
        caption_file(plan,folder,folder,w,h,60)
        ass=(folder/'subs.ass').read_text('utf8')
        self.assertEqual(ass.count(WARN),int(vertical))
        return ass,folder,w,h

    def test_sizes(self):
        for vertical,expected in [(False,68),(True,72)]:
            ass,*_=self.render(vertical,'谁来试试')
            self.assertIn('\\fs'+str(expected),ass)
            self.assertNotIn(r'\N',ass)
    def test_narrow_avoids_tiny_type(self):
        ass,*_=self.render(False,'你敢不敢亲自来试试？','smash','亲自',True)
        self.assertIn(r'\N',ass)
        self.assertNotIn(r'亲\N自',ass)
        self.assertGreaterEqual(min(map(int,re.findall(r'\\fs(\d+)',ass))),54)
    def test_bad_caption(self):
        for s in ('字'*90,r'看\N这里',r'{\fs17}小字'):
            with self.assertRaises(ValueError):self.render(False,s)
    @unittest.skipUnless(shutil.which('ffmpeg'),'requires FFmpeg')
    def test_actual_pixels(self):
        for vert,narrow in [(True,False),(False,False),(False,True)]:
            ass,path,w,h=self.render(vert,'这下可有意思了',narrow=narrow)
            data=subprocess.check_output(['ffmpeg','-loglevel','error','-f','lavfi','-i',f'color=black:size={w}x{h}:d=1','-vf','ass=subs.ass:fontsdir=fonts','-frames:v','1','-pix_fmt','gray','-f','rawvideo','-'],cwd=path)
            img=Image.frombytes('L',(w,h),data).crop((0,0,w,h-60))
            x,y,r,b=img.point(lambda v:255 if v>150 else 0).getbbox()
            self.assertGreaterEqual(b-y,34 if narrow else 40)
            self.assertGreaterEqual(x,442 if narrow else 16)
            self.assertLessEqual(r,838 if narrow else w-16)

class Copy(unittest.TestCase):
    def test_anchors_without_literal_event_match(self):
        for t in ['黄帽子、红围巾、蓝手套。你看这顶帽子！','顺着柜台走，贴着墙角找，找到一个再捡一个。','小狗露个脑袋，小猫跑到脚边，我把它们摆齐。','你看这边，左边一块，右边一块。']:
            result=inspect_text(t)
            self.assertTrue(result['revise'],t)
            self.assertTrue(result['scene_evidence'],t)
    def test_one_action_or_joke_is_fine(self):
        for line in ['这游戏简直是照着我做的！从这堆里挑出同款，找齐了！','看见红色了？我还以为自己要赢了！','把一样的收齐送回架子，我就爱听归位的那一声。','见过恐怖游戏里打鬼的，你见过给鬼做饭的吗？烤个香肠，夹个面包，再来一杯冰镇饮料！']:
            self.assertFalse(inspect_text(line)['revise'])
    def test_repeated_middle(self):
        a='玩游戏也得上班？我想了半天才知道是我自己不愿意放下。把同款的东西一个一个放回架子上，整齐了可真舒服。来，下载试试！'
        b='哎呀你别催！我原本想考验一下自己，结果看人家留下个空位，实在忍不住要去帮他。把同款的东西一个一个放回架子上，害我又多玩了一局。下载挑战我！'
        self.assertTrue(any('中段重复' in msg for msg in validate([a,b])[0][1]['listen']))
    def test_play_cannot_double_as_joke(self):
        line='我今天就不信这个邪了！谁说我的东西永远找不到？这回就让你们见识见识，我把同款收齐，刚想走又看见那一格空着。算了你来，下载试试！'
        b=dict(hook='我今天就不信这个邪了！',cta='下载试试！',play='我把同款收齐',joke='我把同款收齐',music_prompt='俏皮')
        with self.assertRaisesRegex(ValueError,'包袱'):make([line],[b])
