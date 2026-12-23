import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'iaa-jianying-ads'/'scripts'))
import footage
from studio import pacing

class Checks(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work=Path(temp.name)

    def sample(self,name,source):
        p=self.work/name
        subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',source,'-c:v','libx264','-threads','2',str(p)],check=True)
        return p

    def test_shifted(self):
        a=self.sample('a.mp4','testsrc2=size=320x180:duration=7:rate=30')
        b=self.work/'b.mp4'
        subprocess.run(['ffmpeg','-v','error','-ss','2','-i',str(a),'-t','4','-vf','scale=256:144','-c:v','libx264',str(b)],check=True)
        match=footage.rendered([('a',a),('b',b)],self.work)[0]
        self.assertGreaterEqual(match['longest'],3)
        self.assertAlmostEqual(match['examples'][0][0],2,delta=.34)
        self.assertEqual(footage.rendered([('a',a),('b',b)],self.work)[0],match)
        self.assertEqual(len(list((self.work/'visual-cache').glob('*.npz'))),2)
        different=self.sample('c.mp4','smptebars=size=320x180:duration=4:rate=30')
        self.assertEqual(footage.rendered([('a',a),('c',different)],self.work),[])

    def test_source_and_index(self):
        a=self.sample('a.mp4','testsrc2=size=320x180:duration=5:rate=30')
        b=self.work/'copy.mp4'
        shutil.copyfile(a,b)
        self.assertEqual(footage.rendered([('a',a),('b',b)],self.work)[0]['coverage'],1)
        folder,count=footage.index([a,b],self.work,2)
        self.assertEqual(count,1)
        self.assertTrue((folder/'openings.jpg').exists())
        items=[dict(id=i,edit=str(i)) for i in range(3)]
        def reader(f):
            j=int(f.name)
            return dict(shots=[{'file':'x','frames':90,'origin':{'file':b.name if j else a.name,'in':[0,1,3][j],'out':[2,3,4][j]}}])
        pairs=footage.overlap(dict(items=items),self.work,reader,footage.digest)
        self.assertEqual(len(pairs),1)
        self.assertEqual(pairs[0]['matches'][0]['source_seconds'],[1.,2.])

    def test_pacing(self):
        plan=dict(shots=[dict(frames=60),dict(frames=30)],speech_spans=[[0,80]])
        self.assertTrue(pacing(plan))
        plan['shots'][1]['bridge_reason']='同一段旁白延续到下一轮'
        self.assertEqual(pacing(plan),[])
        plan['action_spans']=[[40,70]]
        with self.assertRaises(ValueError):pacing(plan)
        with self.assertRaises(ValueError):pacing(dict(shots=[dict(frames=60,speed=.65)]))
if __name__=='__main__':unittest.main()
