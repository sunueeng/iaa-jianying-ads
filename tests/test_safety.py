import sys, tempfile, unittest, json, wave, subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'iaa-jianying-ads'/'scripts'))
from PIL import Image,ImageDraw
import numpy as np
import safety,studio,effects

def shot(kind='silent',keep=False):
    return dict(file='test.mp4',**{'in':0},frames=30,source_audio=dict(kind=kind,keep=keep,listened=True),
                screen={k:[] for k in safety.TARGETS})

def testplan(*clips):
    return dict(shots=list(clips),orientation='vertical',sfx=[])

class Safety(unittest.TestCase):
    def test_unchecked(self):
        for key in safety.TARGETS:
            s=shot()
            s['screen'][key]=None
            with self.assertRaises(ValueError):safety.validate(testplan(s))
        with self.assertRaises(ValueError):safety.validate(testplan(dict(frames=30)))
        s=shot()
        s['screen']['flag']=[dict(start=0,end=30,x=0,y=0,w=60,h=60,feather=0)]
        with self.assertRaises(ValueError):safety.validate(testplan(s))

    def test_motion_and_layering(self):
        s=shot()
        box=dict(start=0,end=30,path=[[0,0,12],[29,120,12]],w=34,h=24,feather=14)
        s['screen']['flag']=[box]
        s['screen']['english_title']=[dict(start=0,end=30,x=32,y=30,w=120,h=32)]
        s['screen']['english_subtitle']=[dict(start=0,end=30,x=9,y=119,w=155,h=18)]
        events=safety.masks(s,200,150)
        for f in range(30):
            clean=Image.new('RGB',(200,150),(45,88,127))
            target=clean.copy()
            for e in events:
                x,y=effects.center(e,f)
                target.paste((210,10,30),(x,y,x+e['w'],y+e['h']))
            overlays=[dict(kind='push',x=80,y=70,start=0,end=30)]+events
            self.assertEqual(effects.apply(target,f,overlays).tobytes(),effects.apply(clean,f,overlays).tobytes())
        box['path'][-1][0]=26
        with self.assertRaises(ValueError):safety.masks(s,200,150)
        box['path'][-1]=[29,191,12]
        with self.assertRaises(ValueError):safety.masks(s,200,150)

    def test_feather(self):
        m=effects.feather_mask(120,100,30,30,60,40,20)
        self.assertEqual(m.getpixel((30,30)),255)
        self.assertEqual(m.getpixel((89,69)),255)
        self.assertTrue(0<m.getpixel((20,33))<255)
        self.assertEqual(m.getpixel((10,34)),0)

    def test_audio_policy(self):
        self.assertFalse(safety.sound(shot('sfx_only')))
        for k in ('unknown','speech','music','mixed','silent'):
            self.assertFalse(safety.sound(shot(k)))
            with self.assertRaises(ValueError):safety.sound(shot(k,True))
        s=shot('sfx_only',True)
        s['source_audio']['listened']=False
        with self.assertRaises(ValueError):safety.sound(s)
        with self.assertRaises(ValueError):safety.validate(testplan(shot('mixed'),shot('sfx_only',True)),Path('.'),lambda _:1)
        with self.assertRaises(ValueError):safety.sound_review(testplan(shot()))
        self.assertEqual(safety.sound_review(testplan(shot('sfx_only',True))),[])

    def test_effect_event(self):
        p=testplan(shot('sfx_only',True))
        p['sfx']=[dict(at=.25,asset='glass')]
        with self.assertRaises(ValueError):safety.sound_review(p)
        p['sfx'][0]['event']='玻璃落地'
        self.assertTrue(safety.sound_review(p))
        p['sfx'][0]['layer_reason']='补充原片缺少的碎片尾音'
        self.assertFalse(safety.sound_review(p))

    def test_audio_timeline(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            for name,hz in [('test.mp4',880),('mixed.mp4',440)]:
                studio.run('-f','lavfi','-i','color=s=160x90:r=30:d=2','-f','lavfi','-i',f'sine=frequency={hz}:duration=2','-shortest','-c:a','aac',p/name)
            studio.run('-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000','-t',2,p/'quiet.wav')
            a,b=shot('mixed'),shot('sfx_only',True)
            a['file']='mixed.mp4'
            b['speed']=1.25;b['in']=.4
            plan=dict(testplan(a,b),voice='quiet.wav',bgm='quiet.wav')
            tracks=studio.mix(plan,p,p,60)
            self.assertFalse((p/'original0.wav').exists())
            self.assertEqual(tracks[-1][2:4],(30,30))
            with wave.open(str(p/'mix.wav'),'rb') as w:
                y=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')[::2]
            self.assertEqual(abs(y[:47000]).max(),0)
            self.assertGreater(abs(y[49000:90000]).max(),100)

    def test_no_unreviewed_delivery(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            with self.assertRaises(ValueError):safety.verify_review(p)
            for name in ['one','two']:
                (p/name).mkdir();(p/name/'review.mp4').write_bytes(b'fixture')
            (p/'one'/'plan.json').write_text(json.dumps(testplan(shot())))
            (p/'results.json').write_text(json.dumps([dict(id='a',output=str(p/'one'),opposite=str(p/'two'))]))
            rows=safety.checklist(p)
            def save():(p/'final-review.json').write_text(json.dumps(rows))
            for r in rows:r.update(no_flags=True,no_english_overlays=True,no_branding=True,sound_ok=True)
            rows[1]['no_flags']=False;save()
            with self.assertRaises(ValueError):safety.verify_review(p)
            rows[1]['no_flags']=True;save()
            safety.verify_review(p)
            (p/'two'/'review.mp4').write_bytes(b'changed')
            with self.assertRaises(ValueError):safety.verify_review(p)
