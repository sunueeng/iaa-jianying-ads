import json,sys,subprocess,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
S=Path(__file__).resolve().parents[1]/'iaa-jianying-ads'/'scripts'
sys.path.insert(0,str(S))
from provenance import route, verify
from doctor import probe
from batch import build
from prepare_voice import make
from paired import first_serial
from workbench import project_id,load_job

class Workflow(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)
        self.plan=dict(voice='take',bgm='bed',captions=[dict(text='测试')],production=dict(
            editor='codex',voice_provider='workbench',music_provider='workbench',voice_control='prompt',
            voice_model='Seed Audio 1.5',music_model='Seed Audio 1.5',voice_ref='v',music_ref='m',
            voice_direction='演示',music_prompt='纯音乐',raw_voice='raw',raw_music='score',
            transcript='测试！',audio_review='listened',preflight_checked=True))
    def test_route(self):
        for key,value in [('editor','agent'),('voice_control','none'),('voice_provider','other'),
                          ('audio_review',''),('music_ref','v'),('preflight_checked',False),('transcript','另一条')]:
            with self.subTest(key=key):
                bad=dict(self.plan,production={**self.plan['production'],key:value})
                with self.assertRaises(ValueError):route(bad)
        self.assertEqual(route(self.plan)['editor'],'codex')
    def test_evidence_changed(self):
        for f in ['raw','score','bed','take']:(self.p/f).write_text(f)
        with patch('provenance.subprocess.check_output',return_value=b'audio'):
            self.plan['production']['locked']=verify(self.plan,self.p,True)
        verify(self.plan,self.p)
        for name in ['take','raw','score','bed']:
            (self.p/name).write_bytes(b'changed')
            with self.assertRaises(ValueError):verify(self.plan,self.p)
            (self.p/name).write_text(name)
    def test_old_plan_cannot_render(self):
        self.plan.pop('production')
        f=self.p/'edit.json';f.write_text(json.dumps(self.plan))
        with self.assertRaises(ValueError):build(f,self.p,False)
        proc=subprocess.run([sys.executable,str(S/'studio.py'),str(f),str(self.p/'output')],capture_output=True)
        self.assertNotEqual(proc.returncode,0)
        self.assertFalse((self.p/'output').exists())
    def test_missing_dependencies(self):
        with patch('doctor.shutil.which',return_value=None),patch('doctor.subprocess.run',side_effect=FileNotFoundError):
            result=probe(self.p,mp4_only=True)
        self.assertFalse(result['ready_for_production'])
        self.assertFalse(result['mcp_required'])
        self.assertFalse(result['local_checks']['ffmpeg'])
        self.assertFalse(result['local_checks']['ffprobe'])
    def test_prepare_only(self):
        line='快跑！一划就能飞，飞过头啦！下载试试！'
        b=dict(hook='快跑！',play='一划就能飞',joke='飞过头啦',cta='下载试试！',music_prompt='俏皮打击乐')
        jobs=make([line],[b])
        file=self.p/'jobs.json'
        file.write_text(json.dumps(jobs))
        entry=load_job(self.p,'01')
        self.assertTrue(entry['speech']['prompt'].endswith('【台词】'+line))
        self.assertTrue(entry['music']['is_instrumental'])
        self.assertNotIn(line,entry['music']['prompt'])
        self.assertNotEqual(entry['music']['subtitles'],entry['speech']['subtitles'])
        jobs[0]['speech']['input']='换稿'
        file.write_text(json.dumps(jobs))
        with self.assertRaises(ValueError):load_job(self.p,'01')
        self.assertFalse(list(self.p.glob('*.mp3')))
    def test_serial(self):
        self.assertEqual(first_serial({}),1)
        self.assertEqual(first_serial(dict(first_serial=21)),21)
        for value in (0,2,-1,True,'1'):
            with self.assertRaises(ValueError):first_serial(dict(first_serial=value))
        with self.assertRaises(ValueError):project_id('not-an-id')
if __name__=='__main__':unittest.main()
