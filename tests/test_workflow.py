import json,sys,subprocess,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
S=Path(__file__).resolve().parents[1]/'iaa-jianying-ads'/'scripts'
sys.path.insert(0,str(S))
from provenance import route, verify
from doctor import probe
from batch import build
from prepare_voice import prepare

class Workflow(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)
        self.plan=dict(voice='take',font='font',captions=[dict(text='测试')],production=dict(
            editor='codex',voice_provider='jianying_native',mode='existing_native',voice_name='游戏解说男',
            raw_voice='raw',font_name='兰亭圆',transcript='测试！',listened=True,font_checked=True,preflight_checked=True))
    def test_route(self):
        for key,value in [('editor','jianying_agent'),('mode','submit_task'),('voice_provider','other'),
                          ('listened',False),('font_checked',False),('preflight_checked',False),
                          ('voice_name','other'),('transcript','另一条')]:
            with self.subTest(key=key):
                bad=dict(self.plan,production={**self.plan['production'],key:value})
                with self.assertRaises(ValueError):route(bad)
        for mode in ['existing_native','native_ui','native_tts_only']:
            self.plan['production']['mode']=mode
            self.assertEqual(route(self.plan)['editor'],'codex')
    def test_evidence_changed(self):
        for f in ['raw','font','take']:(self.p/f).write_bytes(b'fixture')
        with patch('provenance.subprocess.check_output',return_value=b'audio'):
            self.plan['production']['locked']=verify(self.plan,self.p,True)
        verify(self.plan,self.p)
        for name in ['take','raw','font']:
            (self.p/name).write_bytes(b'changed')
            with self.assertRaises(ValueError):verify(self.plan,self.p)
            (self.p/name).write_bytes(b'fixture')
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
        p=prepare(['第一段','第二段'],self.p,None)
        draft=json.loads((p/'draft_content.json').read_text(encoding='utf8'))
        self.assertEqual([(x['type'],len(x['segments'])) for x in draft['tracks']],[('text',2)])
        self.assertFalse(list(self.p.rglob('*.mp4')))
if __name__=='__main__':unittest.main()
