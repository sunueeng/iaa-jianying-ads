"""Verify dated final-only exports without rendering or using network services."""
import tempfile,unittest,sys,zipfile
from pathlib import Path
from unittest.mock import patch
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'iaa-jianying-ads'/'scripts'))
from paired import date_stamp,publish_files
class Delivery(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.out=self.root/'样片'
        self.day='270101'
        self.rows=[]
        for index,dim in enumerate(['720x1280','1280x720'],1):
            src=self.root/dim
            src.mkdir()
            (src/'review.mp4').write_bytes(dim.encode())
            (src/'mix.wav').write_bytes(b'not for export')
            self.rows.append(dict(file=f'{self.day}/{dim}/X-261231{index:02}.mp4',version=str(src)))
    def test_beijing_midnight(self):
        with patch('paired.datetime') as dt:
            dt.now.side_effect=lambda tz:datetime(2026,12,31,16,0,tzinfo=timezone.utc).astimezone(tz)
            self.assertEqual(date_stamp(),'270101')
    def test_clean_directory_and_zip(self):
        publish_files(self.out,self.rows,self.day,True)
        sub=self.out/self.day
        self.assertEqual({p.name for p in sub.iterdir()},{'1280x720','720x1280'})
        with zipfile.ZipFile(self.out/'270101.zip') as z:
            self.assertEqual(set(z.namelist()),{r['file'] for r in self.rows})
            for r in self.rows:
                f=self.out/r['file']
                self.assertEqual(f.read_bytes(),f.parent.name.encode())
                self.assertEqual(z.read(r['file']),f.read_bytes())
                self.assertEqual(len(list(f.parent.iterdir())),1)
    def test_preserve_existing(self):
        old=self.out/self.day
        old.mkdir(parents=True)
        (old/'keep.txt').write_bytes(b'keep')
        with self.assertRaises(FileExistsError):publish_files(self.out,self.rows,self.day)
        self.assertEqual((old/'keep.txt').read_bytes(),b'keep')
    def test_invalid_batch(self):
        for records in [self.rows[:1],self.rows+self.rows,[],[dict(self.rows[0],file='../720x1280/X-26123101.mp4'),self.rows[1]]]:
            with self.assertRaises(ValueError):publish_files(self.out,records,self.day)
        self.assertFalse(self.out.exists())
    def test_copy_error_leaves_no_completed_folder(self):
        self.rows[-1]['version']=str(self.root/'absent')
        with self.assertRaises(OSError):publish_files(self.out,self.rows,self.day,True)
        self.assertFalse((self.out/self.day).exists())
        self.assertFalse((self.out/'270101.zip').exists())
