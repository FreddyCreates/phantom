import json,tempfile,threading,time,unittest,urllib.request,urllib.error,zipfile,io
from unittest.mock import patch
from pathlib import Path
from judge import Demo,Rejected,server,QUERY,PREPARED
from project_artifact import canonical
from test_phantom import evidence

class TestJudge(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"demo.sqlite";self.calls=[]
  def search(q):self.calls.append(q);return evidence(q)
  self.demo=Demo(self.path,search=search)
  self.srv=server(self.demo,0);self.base="http://127.0.0.1:"+str(self.srv.server_port)
  threading.Thread(target=self.srv.serve_forever,daemon=True).start()
 def tearDown(self):self.srv.shutdown();self.srv.server_close();self.tmp.cleanup()
 def req(self,path,body=None,cookie=None,origin=True):
  h={}
  if cookie:h["Cookie"]=cookie
  if body is not None:
   h["Content-Type"]="application/json"
   if origin:h["Origin"]=self.base
  r=urllib.request.Request(self.base+path,data=None if body is None else json.dumps(body).encode(),headers=h)
  try:
   with urllib.request.urlopen(r,timeout=3) as response:return response.status,response.headers,response.read()
  except urllib.error.HTTPError as e:return e.code,e.headers,e.read()
 def session(self):
  code,h,_=self.req("/api/session",{});self.assertEqual(code,200);return h["Set-Cookie"].split(";")[0]
 def wait(self,cookie,kind):
  for _ in range(100):
   code,h,b=self.req("/api/state",cookie=cookie);self.assertEqual(code,200);r=json.loads(b)["runs"].get(kind,{})
   if r.get("state") in ("complete","unavailable"):return r
   time.sleep(.02)
  self.fail("work did not resolve")
 def test_real_fixture_retrieval_session_isolation_receipt_and_duplicate(self):
  a,b=self.session(),self.session()
  self.assertEqual(self.req("/api/run",{"kind":"research","consent":True},a)[0],202)
  self.assertEqual(self.req("/api/run",{"kind":"research","consent":True},a)[0],202)
  r=self.wait(a,"research");self.assertEqual(r["state"],"complete");self.assertEqual(self.calls,[QUERY])
  self.assertEqual(json.loads(self.req("/api/state",cookie=b)[2])["runs"],{})
  self.assertEqual(self.req("/api/research.md",cookie=b)[0],404)
  self.assertEqual(self.req("/api/research.md",cookie=a)[0],200)
 def test_allowlist_consent_sample_and_no_owner_paths(self):
  a=self.session()
  self.assertEqual(self.req("/api/run",{"kind":"research","consent":True,"query":"secret"},a)[0],400)
  self.assertEqual(self.req("/api/run",{"kind":"research","consent":False},a)[0],400)
  self.assertEqual(self.req("/api/run",{"kind":"research","consent":True},a,False)[0],403)
  self.assertEqual(self.req("/api/run",{"kind":"build","consent":True},a)[0],503)
  self.assertEqual(self.req("/api/file/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",cookie=a)[0],404)
  code,_,data=self.req("/api/sample");self.assertEqual(code,200);self.assertIn("Prepared sample",json.loads(data)["label"])
  code,_,data=self.req("/api/sample.zip");self.assertEqual(code,200)
  self.assertIn("phantom-manifest.json",zipfile.ZipFile(io.BytesIO(data)).namelist())
  self.assertEqual(self.calls,[])
 def test_lifetime_budgets_and_restart(self):
  with patch("judge.MAX_SESSIONS",1):
   a=self.session();self.assertEqual(self.req("/api/session",{})[0],429)
  with patch("judge.MAX_RESEARCH",1):
   self.assertEqual(self.req("/api/run",{"kind":"research","consent":True},a)[0],202);self.wait(a,"research")
   b=self.session();self.assertEqual(self.req("/api/run",{"kind":"research","consent":True},b)[0],429)
  reopened=Demo(self.path,search=lambda q:None)
  self.assertEqual(reopened.state(a.split("=")[1])["runs"]["research"]["state"],"complete")
 def test_zero_cost_model_fixture(self):
  def model(mode,msg,memory,source):
   self.assertEqual(mode,"build");self.assertEqual(memory,[]);self.assertIsNone(source)
   return canonical(PREPARED),"fixture-model",{"reported_cost_usd":"0","route":"openrouter/free"}
  self.demo.model=model;a=self.session()
  self.assertEqual(self.req("/api/run",{"kind":"build","consent":True},a)[0],202)
  r=self.wait(a,"build");self.assertEqual(r["state"],"complete");self.assertEqual(r["result"]["model"],"fixture-model")
  self.assertEqual(self.req("/api/build.zip",cookie=a)[0],200)
if __name__=="__main__":unittest.main()
