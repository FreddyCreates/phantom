"""Actual app API + durable SQLite version history; fixture model only."""
import copy,hashlib,io,zipfile,time,tempfile,unittest,threading
from pathlib import Path
from judge import Demo
from judge_muse import validate_response
from test_judge_muse import raw
from test_judge_site_ast import SITE,BRIEF
from test_judge_admission import LocalHttp
from project_artifact import canonical
SINGLE={"title":"Harbor Studio","summary":"A fictional repair studio","theme":"ocean","layout":"editorial","hero_heading":"Ride confidently","hero_body":"A fictional coastal workshop","sections":[{"heading":"Care","body":"Everyday bicycle care","cards":[]}]}
class ProjectRevisionTests(unittest.TestCase):
 def test_native_completion_revisions_package_reopen_cas_and_account(self):
  for multi,design in ((False,SINGLE),(True,SITE)):
   with self.subTest(multipage=multi),tempfile.TemporaryDirectory() as t:
    calls=[];path=Path(t)/"fixture.sqlite"
    def model(m):calls.append(m);return validate_response(raw(canonical(design)),described=True)
    d=Demo(path,chat_model=model);http=LocalHttp(d)
    try:
     a=http.guest();b=http.guest();sid=a.split("=")[1];tid=http.request("/api/threads",{},a)[3]["thread_id"];other=http.request("/api/threads",{},a)[3]["thread_id"]
     send={"description":BRIEF if multi else "Build a static bicycle shop page with a simple headline.", "consent":True,"thread_id":tid}
     if multi:send["mode"]="multipage"
     self.assertEqual(http.request("/api/build",send,a)[0],202)
     for _ in range(200):
      run=http.request("/api/state",cookie=a)[3]["runs"].get("build",{})
      if run.get("state") in ("complete","unavailable","interrupted"):break
      time.sleep(.025)
     self.assertEqual(run["state"],"complete",run)
     original=run["result"];meta=original["project_revision"];self.assertEqual(meta["version"],0)
     body={"request_id":"a"*32,"thread_id":tid,"consent":True,"base_version":0,"base_sha256":meta["source_sha256"],"note":"Refresh headline","design":copy.deepcopy(design)}
     body["design"]["title"]="Updated Harbor Studio"
     body["design"]["theme"]="garden"
     if multi:body["design"]["pages"][0]["heading"]="Ride with renewed confidence"
     else:body["design"]["hero_heading"]="Ride with renewed confidence"
     original_zip=http.request(meta["download"],cookie=a)[3];self.assertEqual(hashlib.sha256(original_zip).hexdigest(),meta["zip_sha256"])
     self.assertEqual(http.request("/api/build/revise",{**body,"thread_id":other},a)[0],409)
     self.assertIn(http.request("/api/build/revise",body,b)[0],(404,409))
     self.assertEqual(http.request("/api/build/revise",{**body,"consent":False},a)[0],400)
     corrupt=copy.deepcopy(body);corrupt["design"]["title"]="Visit https://example.org";self.assertEqual(http.request("/api/build/revise",corrupt,a)[0],400)
     same=copy.deepcopy(body);same["design"]=design;self.assertEqual(http.request("/api/build/revise",same,a)[0],400)
     code,_,_,result=http.request("/api/build/revise",body,a);self.assertEqual(code,200,result)
     self.assertFalse(result["replayed"]);rev=result["revision"];self.assertEqual(rev["version"],1);self.assertNotEqual(meta["source_sha256"],rev["source_sha256"])
     self.assertTrue(http.request("/api/build/revise",body,a)[3]["replayed"])
     self.assertEqual(http.request("/api/build/revise",{**body,"note":"Different replay"},a)[0],409)
     self.assertEqual(http.request("/api/build/revise",{**body,"request_id":"b"*32},a)[0],409)
     fresh=http.request("/api/state",cookie=a)[3]["runs"]["build"]["result"]
     self.assertEqual(fresh["project_revision"],rev);self.assertEqual(fresh["revision_history"],[meta,rev]);self.assertIn("Ride with renewed confidence",fresh["preview"])
     self.assertNotIn("model",fresh);self.assertEqual(fresh["original_model_receipt"],original["receipt"])
     zipdata=http.request(rev["download"],cookie=a)[3];self.assertEqual(hashlib.sha256(zipdata).hexdigest(),rev["zip_sha256"])
     self.assertEqual(http.request(rev["download"],cookie=b)[0],404)
     self.assertEqual(http.request(meta["download"],cookie=a)[3],original_zip)
     with zipfile.ZipFile(io.BytesIO(zipdata)) as z:
      import json
      self.assertIn("Ride with renewed confidence",z.read("index.html").decode())
      handoff=json.loads(z.read("PHANTOM-REVISION.json"));self.assertEqual(handoff["deployment"],"not deployed");self.assertEqual(handoff["source_sha256"],rev["source_sha256"]);self.assertEqual(handoff["build_command"],None);self.assertEqual(set(handoff["publish_files"]),set(fresh["project"]["files"]));self.assertNotIn("PHANTOM-REVISION.json",handoff["publish_files"])
     with d.db() as db:
      self.assertEqual(db.execute("SELECT count(*) FROM judge_project_revisions").fetchone()[0],1)
      self.assertEqual(db.execute("SELECT count(*) FROM judge_chat_turns").fetchone()[0],1)
      # Original run/model receipt was not rewritten.
      self.assertIn('"title":"'+design["title"]+'"',db.execute("SELECT result FROM runs WHERE session=? AND kind='build'",(sid,)).fetchone()[0])
     self.assertEqual(len(calls),1)
    finally:http.close()
    restored=Demo(path,chat_model=lambda _:self.fail("Unexpected provider replay"))
    restored_state=restored.state(sid);result=restored_state["runs"]["build"]["result"];self.assertEqual(result,fresh)
    # The user brief never contained this page fact. Ordinary prompt recovery
    # would not identify it; structured resume retains the actual source fact,
    # decision, verified digest and the next human review action.
    self.assertNotIn("Ride with renewed confidence",restored_state["build_request"]["description"])
    resume=result["project_resume"];self.assertEqual(resume["decision"],"Refresh headline")
    self.assertEqual(resume["thread_id"],tid);self.assertEqual(resume["version"],1);self.assertEqual(resume["source_sha256"],rev["source_sha256"])
    self.assertEqual(resume["package_sha256"],rev["zip_sha256"]);self.assertEqual(resume["deployment"],"not deployed");self.assertEqual(resume["external_action"],"none")
    fact=resume["page_facts"][0];self.assertEqual(fact["heading"],"Ride with renewed confidence");self.assertEqual(fact["sha256"],hashlib.sha256(result["project"]["files"][fact["path"]].encode()).hexdigest())
    self.assertIn("Review the exact source package",resume["next_action"]);self.assertEqual(resume["validation_receipt"]["code_execution"],"none")
    self.assertEqual(resume["sha256"],hashlib.sha256(canonical({k:v for k,v in resume.items() if k!="sha256"}).encode()).hexdigest())
    self.assertEqual(len(calls),1)
 def test_competing_revisions_one_commits_and_chain_corruption_fails(self):
  from judge_project_revisions import revise,RevisionRejected
  with tempfile.TemporaryDirectory() as t:
   d=Demo(Path(t)/"f.sqlite",chat_model=lambda _:validate_response(raw(canonical(SINGLE)),described=True));sid=d.session();d.submit(sid,"build","Build a static bicycle workshop.")
   for _ in range(200):
    r=d.state(sid)["runs"].get("build",{})
    if r.get("state")=="complete":break
    time.sleep(.02)
   m=r["result"]["project_revision"];bar=threading.Barrier(2);results=[]
   def work(i):
    design=copy.deepcopy(SINGLE);design["title"]="Studio edition "+str(i);body={"request_id":str(i)*32,"thread_id":"main","base_version":0,"base_sha256":m["source_sha256"],"design":design,"note":"Update studio title","consent":True};bar.wait()
    try:results.append(revise(d.db,sid,body)["revision"]["version"])
    except RevisionRejected as e:results.append(e.status)
   workers=[threading.Thread(target=work,args=(i,)) for i in (1,2)]
   for x in workers:x.start()
   for x in workers:x.join()
   self.assertEqual(sorted(results),[1,409])
   with d.db() as db:db.execute("UPDATE judge_project_revisions SET project_sha256=? WHERE session=?",("0"*64,sid))
   with self.assertRaises(RevisionRejected):d.state(sid)
if __name__=="__main__":unittest.main()
