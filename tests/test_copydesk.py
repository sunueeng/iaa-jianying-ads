"""Synthetic commentary checks. No login, UI or text-to-speech."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

S = Path(__file__).resolve().parents[1] / 'iaa-jianying-ads' / 'scripts'
sys.path.insert(0, str(S))
from copydesk import analyze, validate, adjacent_events, order_risk
from prepare_voice import make
from batch import creative_review

BAD = '大家好，首先点击按钮，然后点击木板，接着把木板移到右上角，最后点击退出。'
EVENTS = [{'id':'S1', 'events':[['白车离开','小白开走'],['大巴被挡'],['挪走红车','红车让路'],['大巴出门'],['橙车留下']]}]
ORDERED = '小白开走，大巴被挡，红车让路，大巴出门，橙车留下。'
GOOD = '你说咱这手指头，干点什么不好，非要去给人指挥交通。就这么轻轻一点，车就跟着车头往前开。我这瘾还挺大，小区门口要是也这么好使，我能站一上午！下载试试，今天你值班。'

class CopyDesk(unittest.TestCase):
    def test_obvious_callout(self):
        self.assertEqual(validate([BAD])[1],[1])
        self.assertEqual(validate([GOOD])[1],[])
        self.assertTrue(analyze(['画面1：主角上场。旁白：走吧。'])[0]['revise'])
        self.assertTrue(analyze(['我去，哈哈哈，兄弟们！'])[0]['revise'])
        self.assertFalse(analyze(['来，我试试。我以为这里能过，结果还是差一步，换你来。'])[0]['revise'])

    def test_short_copy_is_only_a_timing_note(self):
        text='我这手怎么一到关键时候就想多点一下？'
        report,pending=validate([text])
        self.assertFalse(pending)
        self.assertEqual(report[0]['han'],len(text)-1)
        self.assertTrue(any('实测' in x for x in report[0]['listen']))

    def test_middle_copy(self):
        shared='别看我嘴上说着不着急。我手里的勺子都伸到隔壁桌了。好家伙，别人开店赚钱，我干了一上午还在洗盘子。'
        a='这店今天谁开？'+shared+'你也来。'
        b='排队的别挤了！'+shared+'我下班了。'
        self.assertEqual(validate([a,b])[1],[2])
        self.assertEqual(validate([GOOD, GOOD.replace('！','。')])[1],[2])

    def test_order_and_nonoverlap(self):
        self.assertEqual(order_risk(ORDERED, EVENTS)['matched'],5)
        self.assertEqual(validate([ORDERED],sources=EVENTS)[1],[1])
        self.assertEqual(validate(['橙车留下，大巴出门，红车让路，大巴被挡，小白开走。'],sources=EVENTS)[1],[])
        self.assertEqual(order_risk('红车让路',[{'id':'s','events':[['红车'],['红车让路'],['车让']]}])['matched'],1)
        self.assertFalse(analyze(['你替我把红车让路就行，剩下的我来。'],EVENTS)[0]['revise'])

    def test_keep_specific_user_copy(self):
        review={'1':dict(sha256=analyze([BAD])[0]['sha256'],reason='本条是用户要求原文保留的完整操作教学')}
        self.assertEqual(validate([BAD],review)[1],[])
        self.assertEqual(validate([BAD+'换一关。'],review)[1],[1])
        review['1']['reason']='通过'
        self.assertEqual(validate([BAD],review)[1],[1])

    def test_native_preparation_stops_before_writing(self):
        with tempfile.TemporaryDirectory() as td:
            work=Path(td)/'draft'
            with self.assertRaises(ValueError):make([BAD],[{}])
            self.assertFalse(work.exists())
            inp=Path(td)/'voice.txt'
            inp.write_text(ORDERED,encoding='utf-8-sig')
            inp.with_suffix('.events.json').write_text(json.dumps(EVENTS),encoding='utf8')
            self.assertEqual(adjacent_events(inp),EVENTS)
            (Path(td)/'brief.json').write_text('[{}]',encoding='utf8')
            for script,args in [('copydesk.py',[]),('prepare_voice.py',[str(Path(td)/'brief.json'),str(work)])]:
                r=subprocess.run([sys.executable,'-X','utf8',str(S/script),str(inp),*args],capture_output=True)
                self.assertNotEqual(r.returncode,0)
                if not args:self.assertEqual(json.loads(r.stdout)['pending'],[1])
                self.assertFalse(work.exists())

    def test_final_check_prefers_approved_audio_text(self):
        result=creative_review(dict(shots=[dict(frames=90)],captions=[dict(text='字幕',start=0)],production=dict(transcript=BAD)))
        self.assertGreaterEqual(result['copy_signals']['longest_chain'],4)

    def test_clean_room_samples(self):
        p=S.parent/'references'/'creative.md'
        demo=[x for x in p.read_text(encoding='utf8').splitlines() if len(x)>90 and '下载' in x and not x.startswith(('-', '先', '开头'))]
        self.assertTrue(demo)
        self.assertFalse([x for x in demo if analyze([x])[0]['revise']])

if __name__=='__main__':
    unittest.main()
