"""Offline fixtures. Never operate a browser or ask a provider for audio."""
import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'iaa-jianying-ads'/'scripts'))
import align,workbench
from prepare_voice import make

class Alignment(unittest.TestCase):
    def test_srt_multiline(self):
        data='1\r\n00:00:00,200 --> 00:00:01,500\r\n开门\r\n啦！\r\n\r\n2\r\n00:00:01,700 --> 00:00:03,000\r\n别跑！'
        self.assertEqual(align.parse_srt(data,'开门啦，别跑！'),[(.2,1.5,'开门啦'),(1.7,3.,'别跑')])
        with self.assertRaises(ValueError):align.parse_srt(data,'别跑')
        with self.assertRaises(ValueError):align.parse_srt(data.replace('01,700','00,900'),'开门啦，别跑！')

    def test_trim_and_remap(self):
        x=np.full(34*48000,.05,dtype=np.float32)
        x[14*48000:16*48000]=0
        parts=[(0,14,'开门'),(16,34,'别跑')]
        trimmed,s=align.align(x,parts,['开门','别跑'],36)
        self.assertEqual(np.count_nonzero(x),np.count_nonzero(trimmed))
        self.assertAlmostEqual(s['removed_quiet_seconds'],1.67,places=2)
        self.assertLess(s['captions'][1]['start'],16*30)
        self.assertEqual(s['captions'][-1]['end'],s['frames'])
        self.assertEqual(align.align(x,parts,['开门','别跑'],36,True)[1]['removed_quiet_seconds'],0)
        with self.assertRaises(ValueError):align.align(x,parts,['少了字'],36)
        with self.assertRaises(ValueError):align.align(x,parts,['开门','别跑'],10)

    def test_status_cannot_spend(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            job=make(['快跑！一划就能飞，飞过头啦！下载试试！'],[dict(hook='快跑！',play='一划就能飞',joke='飞过头啦',cta='下载试试！',music_prompt='轻快鼓点')])
            workbench.write(root/'jobs.json',job)
            workbench.write(root/'01-music.request.json',{'node':'demo'})
            args=SimpleNamespace(work=root,action='status',id=None,page='p1')
            with patch('workbench.subprocess.run') as proc,patch('builtins.print') as output:
                workbench.run(args)
                self.assertTrue(any('check_original_no_resubmit' in str(x) for x in output.call_args_list))
                args.action='submit';args.id='01';args.track='music';args.authorized=True
                with self.assertRaises(ValueError):workbench.run(args)
                proc.assert_not_called()
if __name__=='__main__':unittest.main()
