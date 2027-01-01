import io,tempfile,unittest,hashlib
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,PngImagePlugin
from judge import Demo
from judge_threads import create_thread,ThreadRejected
import judge_image_artifacts as im

class ImageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'test.db';self.d=Demo(self.path);self.a=self.d.session();self.b=self.d.session()
        out=io.BytesIO();meta=PngImagePlugin.PngInfo();meta.add_text('secret','test metadata');Image.new('RGB',(64,48),(30,120,80)).save(out,'PNG',pnginfo=meta);self.raw=out.getvalue()
    def tearDown(self):self.tmp.cleanup()
    def save(self,thread='main',raw=None,mime='image/png'):
        payload,w,h=im.normalize(raw or self.raw,mime)
        return im.save_image(self.d.db,self.a,thread,im.safe_name('file.png',mime),mime,payload,w,h)
    def test_restore_and_scope(self):
        with self.d.db() as db:t=create_thread(db,self.a)
        row=self.save(t);self.assertEqual(row['thread_id'],t)
        self.assertEqual(self.save(t)['id'],row['id'])
        d=Demo(self.path);self.assertEqual(d.state(self.a)['images'],[row]);self.assertEqual(d.state(self.b)['images'],[])
        m,data=im.read_image(d.db,self.a,row['id']);self.assertEqual(hashlib.sha256(data).hexdigest(),m['sha256']);self.assertNotIn(b'test metadata',data)
        with Image.open(io.BytesIO(data)) as p:self.assertEqual(p.getpixel((0,0)),(30,120,80,255))
        with self.assertRaises(im.ImageRefused):im.read_image(d.db,self.b,row['id'])
        with self.assertRaises(im.ImageRefused):im.remove_image(d.db,self.b,row['id'])
        with self.assertRaises(ThreadRejected):im.save_image(d.db,self.b,t,'a.png','image/png',data,64,48)
    def test_delete_and_cumulative_quota(self):
        row=self.save();im.remove_image(self.d.db,self.a,row['id']);im.remove_image(self.d.db,self.a,row['id'])
        self.assertEqual(self.d.state(self.a)['images'],[])
        with self.assertRaises(im.ImageRefused):im.read_image(self.d.db,self.a,row['id'])
        for _ in range(2):
            row=self.save();im.remove_image(self.d.db,self.a,row['id'])
        with self.assertRaises(im.ImageRefused):self.save()
    def test_invalid_and_jpeg(self):
        for bad,typ in [(self.raw[:35],'image/png'),(self.raw,'image/jpeg'),(b'x'*200,'image/png')]:
            with self.assertRaises(im.ImageRefused):im.normalize(bad,typ)
        b=io.BytesIO();Image.new('RGB',(64,48)).save(b,'JPEG');row=self.save(raw=b.getvalue(),mime='image/jpeg');self.assertEqual(row['name'],'file.jpg')
        self.assertEqual(im.safe_name('%22%0d%0a..%2Fdanger.svg','image/png'),'___.._danger.png')
    def test_global_and_concurrent_quota(self):
        payload,w,h=im.normalize(self.raw,'image/png')
        def attempt(sid):
            try:return im.save_image(self.d.db,sid,'main','fixture.png','image/png',payload,w,h)
            except im.ImageRefused as e:return e.status
        with patch.object(im,'MAX_GLOBAL_BYTES',len(payload)),ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(attempt,[self.a,self.b]))
        self.assertEqual(sum(isinstance(x,dict) for x in results),1);self.assertIn(429,results)
        with self.d.db() as db:
            r=db.execute("SELECT session,id FROM judge_image_artifacts").fetchone();sid,ident=r
        im.remove_image(self.d.db,sid,ident)
        with self.d.db() as db:
            self.assertEqual(db.execute("SELECT count(*),sum(size),sum(data IS NULL) FROM judge_image_artifacts").fetchone()[:],(1,len(payload),1))
        with patch.object(im,'MAX_GLOBAL_COUNT',1):self.assertEqual(attempt(self.b),429)
        with patch.object(im,'MAX_GLOBAL_BYTES',len(payload)):self.assertEqual(attempt(self.b),429)
    def test_hash_mismatch(self):
        row=self.save()
        with self.d.db() as db:db.execute("UPDATE judge_image_artifacts SET data=? WHERE id=?",(b'bad',row['id']))
        with self.assertRaises(im.ImageRefused) as e:im.read_image(self.d.db,self.a,row['id'])
        self.assertEqual(e.exception.status,409)
