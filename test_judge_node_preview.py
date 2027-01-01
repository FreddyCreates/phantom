"""Portable Node runtime: actual extracted kit and loopback HTTP, no provider."""
import io,json,tempfile,subprocess,socket,unittest,urllib.request,urllib.error,zipfile,hashlib,select,os
from pathlib import Path
from judge_site_ast import compile_site,site_archive,node_preview_archive,site_manifest
from test_judge_site_ast import SITE
from project_artifact import canonical
def port():
 with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def start(directory,chosen=None):
 chosen=chosen or port();p=subprocess.Popen(['node','preview.mjs','--port',str(chosen)],cwd=directory,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 if not select.select([p.stdout,p.stderr],[],[],5)[0]:p.kill();p.wait();raise AssertionError('Node startup timeout')
 if p.poll() is not None:raise AssertionError(p.stderr.read())
 line=p.stdout.readline()
 if 'Phantom local preview:' not in line:p.kill();p.wait();raise AssertionError(line)
 return p,'http://127.0.0.1:'+str(chosen)
def fetch(base,path,method='GET',headers=None):
 try:
  with urllib.request.urlopen(urllib.request.Request(base+path,method=method,headers=headers or {}),timeout=4) as r:return r.status,r.read(),dict(r.headers)
 except urllib.error.HTTPError as e:return e.code,e.read(),dict(e.headers)
class NodePreviewTests(unittest.TestCase):
 def test_exact_unchanged_source_and_runtime_contract(self):
  project,g=compile_site(canonical(SITE));original=site_archive(project,g);kit=node_preview_archive(project,g)
  self.assertEqual(kit,node_preview_archive(project,g))
  with zipfile.ZipFile(io.BytesIO(original)) as src,zipfile.ZipFile(io.BytesIO(kit)) as z:
   m=json.loads(z.read('phantom-manifest.json'))
   self.assertEqual(m,site_manifest(project,g))
   self.assertEqual(set(z.namelist()),set(project['files'])|{'phantom-manifest.json','preview.mjs','PREVIEW.txt'})
   for f in project['files']:self.assertEqual(z.read(f),src.read(f))
   self.assertEqual(src.read('phantom-manifest.json'),z.read('phantom-manifest.json'))
   with tempfile.TemporaryDirectory() as tmp:
    z.extractall(tmp);p,base=start(tmp)
    try:
     for path in ['index.html','services.html','about.html','style.css','brand.svg']:
      status,body,h=fetch(base,'/'+path);self.assertEqual(status,200);self.assertEqual(body,z.read(path));self.assertIn("script-src 'none'",h['Content-Security-Policy'])
     self.assertEqual(fetch(base,'/')[0],200);self.assertEqual(fetch(base,'/index.html','HEAD')[1],b'')
     for bad in ('/preview.mjs','/phantom-manifest.json','/../PREVIEW.txt','/%2e%2e/PREVIEW.txt','/index.html?x=1','/api/chat','//index.html'):
      self.assertEqual(fetch(base,bad)[0],404,bad)
     self.assertEqual(fetch(base,'/','POST')[0],405);self.assertEqual(fetch(base,'/',headers={'Host':'example.com'})[0],403);self.assertEqual(fetch(base,'/',headers={'Origin':'https://example.com'})[0],403)
    finally:p.terminate();p.wait(5);p.stdout.close();p.stderr.close()
    # Tampered file cannot start even if it has an admitted filename.
    path=Path(tmp)/'index.html';path.write_text(path.read_text()+'<!--changed-->')
    bad=subprocess.run(['node','preview.mjs'],cwd=tmp,capture_output=True,text=True,timeout=5)
    self.assertNotEqual(bad.returncode,0);self.assertIn('Preview refused',bad.stderr)
 def test_rate_limit_and_port_collision(self):
  p,g=compile_site(canonical(SITE));kit=node_preview_archive(p,g)
  with tempfile.TemporaryDirectory() as tmp:
   with zipfile.ZipFile(io.BytesIO(kit)) as z:z.extractall(tmp)
   chosen=port();proc,base=start(tmp,chosen)
   try:
    for _ in range(120):self.assertEqual(fetch(base,'/','HEAD')[0],200)
    self.assertEqual(fetch(base,'/','HEAD')[0],429)
    collision=subprocess.run(['node','preview.mjs','--port',str(chosen)],cwd=tmp,capture_output=True,text=True,timeout=5)
    self.assertNotEqual(collision.returncode,0);self.assertIn('could not start',collision.stderr)
   finally:proc.terminate();proc.wait(5);proc.stdout.close();proc.stderr.close()
 def test_manifest_and_symlink_refusal(self):
  p,g=compile_site(canonical(SITE));kit=node_preview_archive(p,g)
  with tempfile.TemporaryDirectory() as tmp:
   with zipfile.ZipFile(io.BytesIO(kit)) as z:z.extractall(tmp)
   manifest=Path(tmp)/'phantom-manifest.json';manifest.write_bytes(manifest.read_bytes()+b' ')
   bad=subprocess.run(['node','preview.mjs'],cwd=tmp,capture_output=True,text=True,timeout=5);self.assertNotEqual(bad.returncode,0);self.assertIn('Manifest does not match',bad.stderr)
   with zipfile.ZipFile(io.BytesIO(kit)) as z:z.extractall(tmp)
   if hasattr(os,'O_NOFOLLOW'):
    path=Path(tmp)/'index.html';other=Path(tmp)/'clone.html';other.write_bytes(path.read_bytes());path.unlink();path.symlink_to(other)
    bad=subprocess.run(['node','preview.mjs'],cwd=tmp,capture_output=True,text=True,timeout=5);self.assertNotEqual(bad.returncode,0)
