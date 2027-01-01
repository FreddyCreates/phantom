"""Cross-workload shared budget, static artifact and no paid-to-free fallback."""
import tempfile,threading,time,unittest,json,urllib.request,urllib.error,io,zipfile
from pathlib import Path
from unittest.mock import patch
from judge import Demo,PREPARED,server
from judge_muse import CAP,RESERVE,BUILD_ID,BUILD_PROMPT,validate_response,ChatRejected
from test_judge_muse import raw
from project_artifact import canonical
class BuildTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"judge.sqlite";self.calls=[];self.free=[]
  def muse(messages):
   self.calls.append(messages);return validate_response(raw(canonical(PREPARED) if messages[-1]["content"]==BUILD_PROMPT else "Conversation reply."))
  def free(*args):
   self.free.append(args);return canonical(PREPARED),"fixture-free",{"route":"openrouter/free","reported_cost_usd":"0"}
  self.demo=Demo(self.path,model=free,chat_model=muse);self.a=self.demo.session();self.b=self.demo.session()
 def tearDown(self):self.tmp.cleanup()
 def wait(self,sid):
  for _ in range(100):
   r=self.demo.state(sid)["runs"].get("build",{})
   if r.get("state") in ("complete","unavailable","interrupted"):return r
   time.sleep(.02)
  self.fail("build timeout")
 def test_paid_artifact_same_ledger_and_no_duplicate_or_history(self):
  self.demo.submit(self.a,"build");self.demo.submit(self.a,"build");r=self.wait(self.a)
  self.assertEqual(r["state"],"complete");self.assertEqual(r["result"]["project"],PREPARED);self.assertEqual(r["result"]["receipt"]["model"],"muse-spark-1.3")
  self.assertEqual(len(self.calls),1);self.assertEqual(self.free,[])
  self.demo.run(self.a,"build");self.assertEqual(len(self.calls),1)
  self.assertEqual(self.demo.state(self.a)["chat_remaining"],5);self.assertEqual(self.demo.state(self.a)["chat_turns"],[])
  self.demo.chat.admit(self.a,"a"*32,"Chat",True);self.demo.chat.run(self.a,"a"*32);self.assertEqual(len(self.calls[-1]),2)
  with self.demo.db() as d:self.assertEqual(tuple(self.demo.chat.count(d)),(2,5042))
  reopened=Demo(self.path,model=self.demo.model,chat_model=self.demo.chat.model)
  self.assertEqual(reopened.state(self.a)["runs"]["build"]["result"]["manifest"],r["result"]["manifest"])
  # Actual downloadable artifact and integrity manifest via the existing endpoint.
  srv=server(reopened,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
  try:
   req=urllib.request.Request("http://127.0.0.1:"+str(srv.server_port)+"/api/build.zip",headers={"Cookie":"phantom_demo="+self.a})
   with urllib.request.urlopen(req) as response:z=zipfile.ZipFile(io.BytesIO(response.read()))
   self.assertEqual(z.read("index.html").decode(),PREPARED["files"]["index.html"]);self.assertIn("phantom-manifest.json",z.namelist())
  finally:srv.shutdown();srv.server_close()
 def test_global_reservation_serializes_chat_and_build(self):
  results=[];barrier=threading.Barrier(2);release=threading.Event()
  def blocking(messages):release.wait(5);return validate_response(raw(canonical(PREPARED)))
  self.demo.chat.model=blocking
  def build():
   barrier.wait()
   try:self.demo.submit(self.a,"build");results.append("build")
   except ChatRejected as e:results.append(e.status)
  def chat():
   barrier.wait()
   try:self.demo.chat.admit(self.b,"a"*32,"Chat",False);results.append("chat")
   except ChatRejected as e:results.append(e.status)
  with patch("judge_muse.CAP",RESERVE):
   ts=[threading.Thread(target=build),threading.Thread(target=chat)]
   for t in ts:t.start()
   for t in ts:t.join()
   self.assertIn(429,results);self.assertEqual(len(results),2)
   with self.demo.db() as d:self.assertEqual(tuple(self.demo.chat.count(d)),(1,RESERVE))
   release.set()
   if "build" in results:self.wait(self.a)
  self.assertEqual(self.free,[])
 def test_invalid_null_length_and_uncertain(self):
  for i,provider in enumerate([lambda m:validate_response(raw("not JSON")),lambda m:validate_response(raw(None,"length")),lambda m:validate_response(raw(canonical(PREPARED),"length")),lambda m:(_ for _ in ()).throw(TimeoutError())]):
   sid=self.demo.session();self.demo.chat.model=provider;self.demo.submit(sid,"build");r=self.wait(sid)
   self.assertEqual(r["state"],"unavailable");self.assertNotIn("project",r["result"])
   with self.demo.db() as d:
    row=d.execute("SELECT state,settled,reserve FROM judge_chat_turns WHERE session=? AND request_id=?",(sid,BUILD_ID)).fetchone()
    if i<3:self.assertEqual(row["settled"],2521);self.assertEqual(r["result"]["receipt"]["micro_usd"],2521)
    else:self.assertIsNone(row["settled"]);self.assertEqual(row["state"],"uncertain");self.assertEqual(row["reserve"],RESERVE)
  self.assertEqual(self.free,[])
 def test_restart_pending_shared_hold_and_no_fallback(self):
  with self.demo.db() as d:
   d.execute("BEGIN IMMEDIATE");self.demo.chat.reserve_build(d,self.a);d.execute("INSERT INTO runs VALUES(?,?,?,NULL)",(self.a,"build","pending"))
  reopened=Demo(self.path,model=self.demo.model,chat_model=self.demo.chat.model)
  self.assertEqual(reopened.state(self.a)["runs"]["build"]["state"],"interrupted");reopened.run(self.a,"build")
  with reopened.db() as d:self.assertEqual(tuple(reopened.chat.count(d)),(1,RESERVE))
  self.assertEqual(self.free,[]);self.assertEqual(self.calls,[])
 def test_additive_migration_preserves_old_chat_ledger(self):
  import sqlite3
  old=Path(self.tmp.name)/"old.sqlite";sid="1"*64
  with sqlite3.connect(old) as d:
   d.executescript("""CREATE TABLE sessions(id TEXT PRIMARY KEY,created INTEGER NOT NULL);
   CREATE TABLE judge_chat_turns(session TEXT NOT NULL,request_id TEXT NOT NULL,prompt TEXT NOT NULL,include_history INTEGER NOT NULL,messages TEXT NOT NULL,state TEXT NOT NULL,reserve INTEGER NOT NULL CHECK(reserve>0),settled INTEGER CHECK(settled>=0 AND settled<=reserve),answer TEXT,receipt TEXT,error TEXT,created INTEGER NOT NULL,PRIMARY KEY(session,request_id),FOREIGN KEY(session) REFERENCES sessions(id));""")
   d.execute("INSERT INTO sessions VALUES(?,0)",(sid,))
   d.execute("INSERT INTO judge_chat_turns VALUES(?,?,?,?,?,'complete',?,?,?, ?,NULL,0)",(sid,"a"*32,"Old prompt",0,"[]",RESERVE,2521,"Old answer",canonical(validate_response(raw())["receipt"])))
  migrated=Demo(old,chat_model=self.demo.chat.model)
  state=migrated.state(sid);self.assertEqual(state["chat_remaining"],4);self.assertEqual(state["chat_turns"][0]["answer"],"Old answer")
  with migrated.db() as d:self.assertEqual(tuple(migrated.chat.count(d)),(1,2521));self.assertEqual(d.execute("SELECT kind FROM judge_chat_turns").fetchone()[0],"chat")
 def test_free_only_without_muse(self):
  free=Demo(Path(self.tmp.name)/"free.sqlite",model=self.demo.model)
  sid=free.session();free.submit(sid,"build")
  for _ in range(100):
   r=free.state(sid)["runs"].get("build",{})
   if r.get("state")=="complete":break
   time.sleep(.02)
  self.assertEqual(r["result"]["receipt"]["route"],"openrouter/free")
  with free.db() as d:self.assertEqual(tuple(free.chat.count(d)),(0,0))
  self.assertEqual(len(self.free),1)
  with patch("judge_muse.CAP",0):
   with self.assertRaises(ChatRejected):self.demo.submit(self.a,"build")
  self.assertEqual(len(self.free),1)
if __name__=="__main__":unittest.main()
