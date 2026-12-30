"""Exercise local submission planning without a live service."""
import json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'iaa-jianying-ads'/'scripts'))
import workbench as wb
from prepare_voice import make

class Dispatch(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.project='00000000-0000-0000-0000-000000000123'
        self.ids=[f'{i:02}' for i in range(1,11)]
        self.jobs=[]
        for num in self.ids:
            line='谁能过？手指一划就能跳，跳过头了！下载试试！'
            b=dict(hook='谁能过？',play='手指一划就能跳',joke='跳过头了',cta='下载试试！',music_prompt='轻快 '+num)
            job=make([line.replace('谁能过',num+'谁能过')],[dict(b,hook=num+'谁能过？')])[0]
            job['id']=num
            self.jobs.append(job)
        wb.write(self.root/'jobs.json',self.jobs)
    def args(self):
        return SimpleNamespace(work=self.root,page='p2',id=None,node=None,project=self.project,ids=self.ids,
                               track='speech',authorized=False,action='dispatch')
    def plan(self,action='dispatch',tr='speech'):
        return wb.batch_items(self.root,self.project,self.ids,tr,action)
    def test_plan_only_by_default(self):
        with patch('workbench.subprocess.run') as call,patch('workbench.shutil.which') as exe,patch('builtins.print'):
            wb.run(self.args())
            call.assert_not_called();exe.assert_not_called()
        self.assertEqual(len(list(self.root.iterdir())),1)
    def test_one_browser_round_one_track(self):
        a=self.args();a.authorized=True
        with patch('workbench.subprocess.run',return_value=SimpleNamespace(returncode=0)) as call,patch('workbench.shutil.which',return_value='offline'),patch('builtins.print'):
            wb.run(a)
            call.assert_called_once()
        first=next((self.root/'.rounds').glob('*.mjs')).read_text('utf8').splitlines()[0]
        cfg=json.loads(first.split('=',1)[1].rstrip(';'))
        self.assertEqual(Path(cfg['pacingDir']),Path.home()/'.cache'/'iaa-jianying-ads'/'audio-pacing')
        self.assertGreaterEqual(call.call_args.kwargs['timeout'],460+10*10)
        self.assertEqual([v['id'] for v in cfg['items']],self.ids)
        self.assertTrue(all(v['track']=='speech' for v in cfg['items']))
    def test_resume_does_not_duplicate(self):
        first=self.plan()[0][0]
        wb.write(Path(first['request']),dict(first,node='node1'))
        wb.write(self.root/'02-speech.filled.json',{})
        (self.root/'03-speech.mp3').write_bytes(b'unverified')
        wb.write(self.root/'04-speech.ack.json',{})
        wb.write(self.root/'05.receipt.json',{})
        remaining,skip=self.plan()
        self.assertEqual([v['id'] for v in remaining],self.ids[5:])
        self.assertEqual(skip['01'],'check_original_no_resubmit')
        to_collect=self.plan('collect')[0]
        self.assertEqual([v['node'] for v in to_collect],['node1'])
        self.assertEqual(len(self.plan(tr='music')[0]),9)
    def test_input_guards(self):
        for ids in [[],['01','01'],self.ids+['11'],['17']]:
            with self.assertRaises(ValueError):wb.batch_items(self.root,self.project,ids,'speech','dispatch')
        with self.assertRaises(ValueError):self.plan(tr='both')
        wb.write(self.root/'created-project.json.id',dict(project='other'))
        with self.assertRaises(ValueError):self.plan()
    def test_unknown_project_is_never_submitted(self):
        wb.write(self.root/'01-speech.request.json',{'project':'other'})
        with self.assertRaises(ValueError):self.plan()
