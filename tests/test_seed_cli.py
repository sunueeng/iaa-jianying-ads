from pathlib import Path
import sys,unittest,tempfile,json
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'iaa-jianying-ads'/'scripts'))
import seed_cli as cli
from prepare_voice import make

class Seed(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        self.pr='00000000-0000-0000-0000-000000000123'
        brief=dict(hook='快跑！',play='一划就能飞',joke='飞过头了',cta='下载试试！',music_prompt='俏皮短音')
        jobs=make(['快跑！一划就能飞，飞过头了！下载试试！'],[brief])
        cli.write(self.root/'jobs.json',jobs)
        self.a=SimpleNamespace(work=self.root,project=self.pr,client=self.root/'dn.cjs',action='dispatch',ids=['01'],track='speech',authorized=False,accept_unpriced=False)
        self.item=dict(id='01',track='speech',project=self.pr,transport='dn-cli',spec=cli.wb.spec_for(jobs[0],'speech'),requestId='test')
    def test_no_fee_plan(self):
        with patch('seed_cli.call') as call,patch('builtins.print'):cli.run(self.a);call.assert_not_called()
    def test_unknown_order_never_retried(self):
        cli.write(self.root/'01-speech.request.json',self.item)
        self.a.authorized=True
        with patch('seed_cli.call') as call,patch('builtins.print'):cli.run(self.a);call.assert_not_called()
    def test_denies_unpriced(self):
        self.a.authorized=True
        with patch('seed_cli.ready',return_value='d'),patch('seed_cli.quote',return_value={'state':'succeeded','result':{'state':'succeeded','priced':False},'deviceId':'d'}),patch('seed_cli.submit') as submit,patch('builtins.print'):
            with self.assertRaisesRegex(ValueError,'费用待确认'):cli.run(self.a)
            submit.assert_not_called()
    def test_no_worker(self):
        with patch('seed_cli.call',side_effect=[dict(device=dict(readyToWork=True,selected=self.pr,permission='generate')),dict(state='login_required')]):
            with self.assertRaisesRegex(ValueError,'桌面执行器'):cli.ready(None,self.pr,True)
    def test_quote_uses_original_request(self):
        cli.write(self.root/'01-speech.quote.json',self.item)
        with patch('seed_cli.call',return_value={}) as call:
            with self.assertRaises(ValueError):cli.quote(None,self.root,self.item,True)
            call.assert_called_once_with(None,'status','test')
    def test_mismatch_and_no_bound_asset(self):
        s=self.item['spec'];args=dict(kind='voice',model=cli.MODEL,count=1,prompt=s['prompt'],params=cli.params(s))
        t=dict(id='t',projectId=self.pr,requestId='test',action='generate',args=args,state='succeeded',result=dict(kind='voice',state='succeeded',model=cli.MODEL,nodeId='n',requestIds=['g'],results=[dict(state='succeeded',assetId='a',requestId='g')]))
        with self.assertRaises(ValueError):cli.asset_for(dict(task=t),self.item)
        response=dict(task=t,summary=dict(originalBound=True))
        self.assertEqual(cli.asset_for(response,self.item)['assetId'],'a')
        t['projectId']='other'
        with self.assertRaises(ValueError):cli.asset_for(response,self.item)
    def test_web_ledger_blocked(self):
        cli.write(self.root/'01-speech.request.json',dict(self.item,transport='browser'))
        with self.assertRaisesRegex(ValueError,'网页原单'):cli.run(self.a)
    def test_foreign_client(self):
        x=self.root/'dn.cjs';x.write_text('bad')
        with self.assertRaisesRegex(ValueError,'客户端版本'):cli.call(x,'info')
