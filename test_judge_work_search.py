"""Actual local HTTP saved work and pure client index through Node, no provider calls."""
import io,json,hashlib,subprocess,tempfile,time,unittest,zipfile
from pathlib import Path
from PIL import Image
from judge import Demo,PREPARED
from project_artifact import canonical
from test_judge_research_report import Report
from test_judge_admission import LocalHttp
from judge_image_artifacts import normalize,save_image
class SavedWorkSearch(unittest.TestCase):
 def client(self,state,query,scope):
  script="const p=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(require('./judge-work-search.js').search(p.state,p.query,p.scope)))"
  proc=subprocess.run(["node","-e",script],input=json.dumps({"state":state,"query":query,"scope":scope}),text=True,capture_output=True,check=True,timeout=5,cwd=Path(__file__).parent)
  return json.loads(proc.stdout)
 def test_real_scoped_state_search_download_and_reopen_without_replay(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/"judge.sqlite";calls=[]
   def model(*_):calls.append("build");return canonical(PREPARED),"fixture-model",{"route":"openrouter/free","reported_cost_usd":"0"}
   def search(q):calls.append(q);return Report().evidence(q)
   d=Demo(path,search=search,model=model);h=LocalHttp(d)
   try:
    a,b=h.guest(),h.guest();tid=h.request("/api/threads",{},a)[3]["thread_id"]
    uid=h.request("/api/threads",{},a)[3]["thread_id"]
    self.assertEqual(h.request("/api/research",{"topic":"Coastal research","consent":True,"thread_id":tid},a)[0],202)
    self.assertEqual(h.request("/api/run",{"kind":"build","consent":True,"thread_id":uid},a)[0],202)
    sid=a.split("=")[1];pixels=io.BytesIO();Image.new("RGB",(8,8),"green").save(pixels,"PNG");raw,w,hgt=normalize(pixels.getvalue(),"image/png")
    image=save_image(d.db,sid,uid,"garden-layout.png","image/png",raw,w,hgt)
    deadline=time.monotonic()+12
    while time.monotonic()<deadline:
     own=h.request("/api/state",cookie=a)[3]
     if all(own["runs"].get(k,{}).get("state")=="complete" for k in ("research","build")):break
     time.sleep(.03)
    else:self.fail(own["runs"])
    scope=own["history_scope"];self.assertEqual(own["runs"]["research"]["thread_id"],tid);self.assertEqual(own["runs"]["build"]["thread_id"],uid)
    src=self.client(own,"10.1234/source1",scope)["matches"]
    source=next(x for x in src if x.get("reference")=="S1")
    self.assertEqual(source["sha256"],own["runs"]["research"]["result"]["sha256"])
    source_download=h.request("/api/research.md",cookie=a);self.assertEqual(source_download[0],200);self.assertEqual(hashlib.sha256(source_download[3]).hexdigest(),source["sha256"])
    file=next(x for x in self.client(own,"index.html",scope)["matches"] if x.get("file")=="index.html")
    zipdata=h.request("/api/build.zip",cookie=a)
    with zipfile.ZipFile(io.BytesIO(zipdata[3])) as z:self.assertEqual(hashlib.sha256(z.read("index.html")).hexdigest(),file["sha256"])
    found=self.client(own,"garden-layout",scope)["matches"][0];self.assertEqual(found["image"],image["id"])
    self.assertEqual(h.request("/api/images/"+image["id"],cookie=a)[0],200)
    other=h.request("/api/state",cookie=b)[3]
    self.assertEqual(self.client(other,"coastal",scope)["total"],0)
    self.assertEqual(self.client(other,"garden-layout",other["history_scope"])["total"],0)
    self.assertEqual(h.request("/api/research.md",cookie=b)[0],404)
    self.assertEqual(h.request("/api/images/"+image["id"],cookie=b)[0],404)
    self.assertEqual(h.request("/judge-work-search.js")[0],200)
    self.assertEqual(h.request("/api/search-work",{"query":"test"},a)[0],404)
    self.assertEqual(len(calls),2)
   finally:h.close()
   again=Demo(path,search=lambda *_:self.fail("No replay"),model=lambda *_:self.fail("No replay"));restored=again.state(sid)
   self.assertEqual(self.client(restored,"index.html",scope)["matches"][0]["sha256"],file["sha256"])
   self.assertEqual(len(calls),2)
