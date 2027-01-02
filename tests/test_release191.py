import unittest,json,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'iaa-jianying-ads'/'scripts'))
import seed_cli as c,workbench as w,prepare_voice as v,onboard,copydesk,sfx_cue
import numpy as np
P='00000000-0000-0000-0000-000000000123'
class Team(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        self.r=Path(td.name)
        self.f=self.r/'dn.cjs';self.f.write_bytes(b'file')
        self.ack=dict(ok=True,action='asset.download',original=True,size=4,sha256=w.digest(self.f),
                      projectId=P,assetId='a',mime='audio/mpeg')
    def check(self,ack):
        c.verify_original(ack,P,'a',self.f)
    def test_flat(self):
        self.check(self.ack)
        for k in self.ack:
            with self.assertRaises(ValueError):self.check(dict(self.ack,**{k:None}))
    def test_desktop(self):
        self.check(dict(task=dict(action='asset.download',projectId=P,state='succeeded',result=dict(self.ack,state='succeeded'))))
    def test_damaged(self):
        self.f.write_bytes(b'xxxx')
        with self.assertRaises(ValueError):self.check(self.ack)
    def test_archive_no_worker(self):
        with patch('seed_cli.call',return_value=dict(device=dict(selected=P,readyToWork=True,id='ok'))) as f:
            self.assertEqual(c.ready(None,P,archive=True),'ok')
            f.assert_called_once_with(None,'info')
    def test_missing_client(self):
        with patch('seed_cli.call') as f:
            self.assertEqual(onboard.evaluate(self.r/'missing',True)['client'],'missing')
            f.assert_not_called()
    def test_pair_vs_worker(self):
        with patch.object(c,'CLIENT_HASH',w.digest(self.f)),patch('seed_cli.call',side_effect=[dict(device=dict(selected=P,readyToWork=True,permission='generate')),dict(state='awaiting_approval')]):
            result=onboard.evaluate(self.f,True,P)
            self.assertTrue(result['archive_access'])
            self.assertFalse(result['can_request_quote'])
    def test_four_samples(self):
        lines=[l[2:] for l in (Path(c.__file__).parents[1]/'references'/'first-draft.md').read_text('utf-8-sig').splitlines() if l.startswith('> ')]
        self.assertEqual(len(lines),4)
        self.assertEqual(copydesk.validate(lines)[1],[])
    def test_vacuous(self):
        line='我去！这也太好玩了吧！按住就能蓄力，松开跳到木箱上，下一跳跳上屋顶，还能吃金币！哈哈哈，太解压了，快来下载体验吧！'
        self.assertEqual(copydesk.validate([line])[1],[1])
    def test_joke(self):
        line='我跟你说今天我一定要把这条街拿下。按住蓄力，松手就能跳过去。哈哈哈！这一点距离对我来说那还不是小菜一碟，你们可得好好学着点。下载来比一比谁跳得远！'
        with self.assertRaisesRegex(ValueError,'语气词'):v.make([line],[dict(hook='我跟你说',play='按住蓄力',joke='哈哈哈',cta='下载来比一比谁跳得远！',music_prompt='鼓点')])
    def test_separation(self):
        line='快跑！一划就能飞，飞过头了！下载试试！'
        b=dict(hook='快跑！',play='一划就能飞',joke='飞过头了',cta='下载试试！',music_prompt='俏皮短音')
        self.assertNotIn('sfx',v.make([line],[b])[0])
        b.update(style='partner',sfx=dict(event='木门关上',texture='厚重'))
        j=v.make([line],[b])[0]
        self.assertIn(v.READS['partner'],j['speech']['prompt'])
        w.write(self.r/'jobs.json',[j])
        planned,_=w.batch_items(self.r,P,['01'],'sfx','dispatch')
        self.assertEqual(c.params(planned[0]['spec'])['subtitles'],'none')
        self.assertNotIn(line,planned[0]['spec']['prompt'])
        w.write(self.r/'01-sfx.request.json',planned[0])
        self.assertEqual(w.batch_items(self.r,P,['01'],'sfx','dispatch')[0],[])
        self.assertTrue(w.batch_items(self.r,P,['01'],'speech','dispatch')[0])
    def test_trim(self):
        y=np.zeros(48000);y[24000]=.5
        start,duration,peak=sfx_cue.locate(y)
        self.assertTrue(abs(start+peak/30-.5)<=1/30)
        self.assertTrue(peak<duration)
        with self.assertRaises(ValueError):sfx_cue.locate(y*0)
    def test_bad_effect(self):
        for obj in ({},dict(event='撞击',texture='木头',seconds=123)):
            with self.assertRaises(ValueError):v.effect(obj)
    def test_bad_backup(self):
        a=self.r/'old';a.mkdir()
        row=dict(id='01',track='speech',spec={},transport='dn-cli',project=P)
        w.write(self.r/'01-speech.request.json',row)
        w.write(a/'01-speech.request.json',dict(row,project='another'))
        with self.assertRaisesRegex(ValueError,'其他请求'):c.restore(self.r,row,a)
