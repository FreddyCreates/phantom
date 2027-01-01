"""Actual SQLite/loopback HTTP integration with injected model only."""
import tempfile,threading,time,unittest,json,urllib.request,urllib.error,copy
from pathlib import Path
from unittest.mock import patch
from judge import Demo,server,Rejected
from judge_muse import BUILD_ID,BUILD_PROMPT,RESERVE,ChatRejected,validate_response
from judge_described_build import EMPTY_JS,DESCRIBED_DEVELOPER,validate_described_project
from judge_design_ast import DESIGN_DEVELOPER,compile_design
from project_artifact import canonical,InvalidProject
from test_judge_muse import raw
PROJECT={"title":"Garden Studio","summary":"Local garden design portfolio","files":{
 "index.html":"<!doctype html><html lang='en'><head><link rel='stylesheet' href='style.css'></head><body><main><h1>Garden Studio</h1><section><p>Three landscape concepts.</p></section></main></body></html>",
 "style.css":"body{color:#173a22;background:#edf4ec}main{max-width:700px;margin:auto}",
 "app.js":EMPTY_JS}}
AST={"title":"Garden Studio","summary":"Local garden design portfolio","hero_heading":"Garden Studio","hero_body":"Design beautiful outdoor rooms.","theme":"garden","layout":"editorial","sections":[{"heading":"Concepts","body":"Three landscape concepts.","cards":[{"heading":"Meadow","body":"Native flowers and gentle paths."}]}]}
BRIEF="Design a green portfolio for a fictional garden design studio, with three landscape concepts."
class Described(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.path=Path(self.t.name)/"judge.sqlite";self.calls=[]
  def muse(messages):
   self.calls.append(messages);return validate_response(raw(canonical(AST if messages[0]["content"]==DESIGN_DEVELOPER else PROJECT)))
  self.demo=Demo(self.path,chat_model=muse);self.a=self.demo.session();self.b=self.demo.session()
 def tearDown(self):self.t.cleanup()
 def wait(self,sid):
  for _ in range(100):
   r=self.demo.state(sid)["runs"].get("build",{})
   if r.get("state") in ("complete","unavailable","interrupted"):return r
   time.sleep(.02)
  self.fail("timeout")
 def test_real_session_description_receipt_and_restart(self):
  self.demo.submit(self.a,"build",BRIEF);self.demo.submit(self.a,"build",BRIEF)
  r=self.wait(self.a);self.assertEqual(r["state"],"complete")
  self.assertEqual(r["result"]["project"],compile_design(canonical(AST))[0])
  self.assertEqual(self.calls,[[{"role":"developer","content":DESIGN_DEVELOPER},{"role":"user","content":BRIEF}]])
  self.assertEqual(self.demo.state(self.a)["build_request"],{"description":BRIEF,"mode":"described"})
  self.assertEqual(self.demo.state(self.b)["runs"],{});self.assertIsNone(self.demo.state(self.b)["build_request"])
  with self.demo.db() as d:self.assertEqual(tuple(self.demo.chat.count(d)),(1,2521))
  reopened=Demo(self.path,chat_model=self.demo.chat.model)
  self.assertEqual(reopened.state(self.a)["runs"]["build"],r)
  with self.assertRaises(Rejected):reopened.submit(self.a,"build")
  with self.assertRaises(Rejected):reopened.submit(self.a,"build","A bakery brochure")
  self.assertEqual(len(self.calls),1)
 def test_review_and_exact_http_consent(self):
  srv=server(self.demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
  try:
   url="http://127.0.0.1:"+str(srv.server_port)+"/api/build"
   def send(body,cookie=None):
    headers={"Content-Type":"application/json","Origin":url[:-10]}
    if cookie:headers["Cookie"]="phantom_demo="+cookie
    try:
     with urllib.request.urlopen(urllib.request.Request(url,data=json.dumps(body).encode(),headers=headers)) as r:return r.status
    except urllib.error.HTTPError as e:return e.code
   self.assertEqual(send({"description":BRIEF,"consent":False},self.a),400)
   self.assertEqual(send({"description":BRIEF,"consent":True,"url":"https://example.org"},self.a),400)
   self.assertEqual(send({"description":BRIEF,"consent":True}),401)
   self.assertEqual(send({"description":BRIEF,"consent":True},self.a),202)
   self.assertEqual(self.wait(self.a)["state"],"complete")
  finally:srv.shutdown();srv.server_close()
 def test_unsupported_inputs_and_no_fallback(self):
  for b in ("Build a payment checkout", "Create a web scraper", "Build a login page", "Use API key X", "Run JavaScript", "Visit https://example.org","x"*1601,""):
   with self.assertRaises(Rejected):self.demo.submit(self.a,"build",b)
  self.assertEqual(self.calls,[])
  free=Demo(Path(self.t.name)/"free.sqlite",model=lambda m:None)
  with self.assertRaises(Rejected):free.submit(free.session(),"build",BRIEF)
 def test_source_inert_contract(self):
  for field,val in (("app.js","fetch('/secret')"),("index.html","<main><img src=x></main>"),("index.html","<main onclick='x()'>x</main>"),("index.html","<main><script src='app.js'></script></main>"),("index.html","<main><form></form></main>"),("index.html","<main><link rel='stylesheet' href='//foo.example'></main>"),("style.css","body{background:u\\72l(foo)}"),("style.css","@font-face {font-family:x;}")):
   q=copy.deepcopy(PROJECT);q["files"][field]=val
   with self.assertRaises(InvalidProject):validate_described_project(canonical(q))
  self.assertEqual(validate_described_project(canonical(PROJECT)),PROJECT)
 def test_invalid_output_settles_and_never_fabricates(self):
  q=copy.deepcopy(PROJECT);q["files"]["app.js"]="alert(1)"
  self.demo.chat.model=lambda m:validate_response(raw(canonical(q)))
  self.demo.submit(self.a,"build",BRIEF);r=self.wait(self.a)
  self.assertEqual(r["state"],"unavailable");self.assertNotIn("project",r["result"])
  with self.demo.db() as d:self.assertEqual(tuple(self.demo.chat.count(d)),(1,2521))
 def test_existing_cap_and_fixed_mode_share_slot(self):
  with patch("judge_muse.CAP",0):
   with self.assertRaises(ChatRejected):self.demo.submit(self.a,"build",BRIEF)
  self.demo.submit(self.a,"build")
  self.assertEqual(self.wait(self.a)["state"],"complete")
  with self.assertRaises(Rejected):self.demo.submit(self.a,"build",BRIEF)
  self.assertEqual(len(self.calls),1)
if __name__=="__main__":unittest.main()
