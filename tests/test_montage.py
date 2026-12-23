from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'iaa-jianying-ads/scripts'))
from batch import creative_review,compare_creatives,montage
from studio import pacing

class Montage(unittest.TestCase):
    def test_reuse(self):
        clips=[dict(file='a',frames=90),dict(file='b',frames=90),dict(file='a',frames=90,reuse_reason='结尾回扣')]
        plan=dict(shots=clips,speech_spans=[[0,90],[90,180],[180,270]])
        self.assertEqual(pacing(plan),[])
        report=montage(plan)
        self.assertEqual(report['sources'],2)
        self.assertEqual(report['reuses'],[dict(shots=[1,3],seconds=3.,reason='结尾回扣')])
    def test_one_take(self):
        plan=dict(shots=[dict(file='shot',frames=900)],captions=[dict(start=0,text='先别急着合')])
        self.assertTrue(any('一份原片' in w for w in creative_review(plan)['flags']))
        plan['montage_reason']='一镜看清整段连消'
        self.assertFalse(any('一份原片' in w for w in creative_review(plan)['flags']))
    def test_recycled_body(self):
        parts=['同样的开头','完全不同的提问','同样的开头']
        body='我先给自己留一条退路然后再回过头来试一试能不能一次消掉最后一排'
        rows=[]
        for j,opening in enumerate(parts):
            caps=[dict(start=0,text=opening),dict(start=102,text=('不同'*16 if not j else body))]
            rows.append(dict(id=j,creative_review=creative_review(dict(shots=[],captions=caps))))
        self.assertTrue(any('1 和 2 中后段' in w for w in compare_creatives(rows)))
    def test_density(self):
        plan=dict(shots=[dict(frames=25,bridge_reason='换角度') for _ in range(5)],speech_spans=[[0,125]])
        self.assertTrue(any('密集' in w for w in pacing(plan)))
if __name__=='__main__':unittest.main()
