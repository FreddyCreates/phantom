"""Strict deterministic site compiler and actual SQLite/HTTP artifact admission."""
import copy,hashlib,http.client,io,json,re,tempfile,threading,time,unittest,urllib.request,urllib.error,zipfile
from pathlib import Path
from html.parser import HTMLParser
from judge_site_ast import *
from judge_muse import validate_response,MODEL,DESCRIBED_MAX_OUTPUT_TOKENS,RESERVE,MuseAdapter,DESIGN_DEVELOPER,response_format
from unittest.mock import patch
from test_judge_muse import raw
from judge import Demo,server,Rejected
from project_artifact import canonical
SITE={"title":"Harbor Bicycle Studio","summary":"A fictional coastal repair studio.","theme":"ocean","layout":"editorial","pages":[
 {"slug":"home","label":"Home","heading":"Ride with confidence","body":"A fictional bicycle workshop by the coast.","sections":[{"heading":"Welcome","body":"We care for everyday rides.","cards":[{"heading":"Tune-ups","body":"A careful check of your bicycle."},{"heading":"Restoration","body":"Give a well-loved bike another season."}]}]},
 {"slug":"services","label":"Services","heading":"Care for every ride","body":"Explore our fictional workshop services.","sections":[{"heading":"Workshop care","body":"A selection of thoughtful options.","cards":[{"heading":"Brake adjustment","body":"Understand how a safe stop feels."}]}]},
 {"slug":"about","label":"About","heading":"A little coastal studio","body":"A fictional place for people who love bikes.","sections":[{"heading":"Our approach","body":"Patient care and clear communication.","cards":[]}]}]}
BRIEF="Build a full static website for a fictional bicycle repair studio with a home, services and about page."
class Links(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.src=[];self.scripts=0
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=="a":self.links.append(a.get("href"))
  if "src" in a:self.src.append(a["src"])
  if tag=="script":self.scripts+=1
class SiteTests(unittest.TestCase):
 def test_compiler_manifest_archive_exact_links(self):
  project,generation=compile_site(canonical(SITE));self.assertEqual(compile_site(canonical(SITE)),(project,generation))
  self.assertEqual(set(project["files"]),{"index.html","services.html","about.html","style.css","brand.svg"})
  m=site_manifest(project,generation);self.assertEqual(m["handoff"]["approval_required"],True);self.assertEqual(m["deployment"],"not deployed")
  for page in m["pages"]:
   parser=Links();parser.feed(project["files"][page["path"]]);self.assertEqual(set(parser.links),{"index.html","services.html","about.html"});self.assertEqual(set(parser.src),{"brand.svg"});self.assertEqual(parser.scripts,0)
  previews=site_previews(project,generation);self.assertEqual(set(previews),{"index.html","services.html","about.html"})
  for path,preview in previews.items():
   parser=Links();parser.feed(preview);self.assertEqual(parser.links,[]);self.assertEqual(parser.src,[]);self.assertEqual(parser.scripts,0);self.assertIn("default-src",preview)
  archive=site_archive(project,generation);self.assertEqual(archive,site_archive(project,generation))
  with zipfile.ZipFile(io.BytesIO(archive)) as z:
   for f in m["files"]:self.assertEqual(hashlib.sha256(z.read(f["name"])).hexdigest(),f["sha256"])
   self.assertEqual(json.loads(z.read("phantom-manifest.json")),m)
 def test_exact_transport_schema_and_unchanged_caps(self):
  class Response:
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,*args):return json.dumps(raw(canonical(SITE))).encode()
  class Opener:
   def __init__(self):self.requests=[]
   def open(self,request,timeout):self.requests.append(json.loads(request.data));return Response()
  opener=Opener();adapter=MuseAdapter(gateway="http://sprite.internal/v1/gateway/custom_api/fixture")
  with patch("judge_muse.urllib.request.build_opener",return_value=opener):
   adapter([{"role":"developer","content":SITE_DEVELOPER},{"role":"user","content":BRIEF}])
   adapter([{"role":"developer","content":DESIGN_DEVELOPER},{"role":"user","content":"Single static project."}])
  a,b=opener.requests;self.assertEqual(a["response_format"],site_response_format());self.assertEqual(b["response_format"],response_format())
  self.assertEqual(a["max_completion_tokens"],DESCRIBED_MAX_OUTPUT_TOKENS);self.assertEqual(a["max_completion_tokens"],b["max_completion_tokens"])
  self.assertEqual(a["model"],MODEL);self.assertFalse(a["stream"]);self.assertEqual(a["n"],1)
 def test_unsafe_paths_and_arbitrary_code_rejected(self):
  for slug in ("../evil","https://example.org","x/a","index","HOME","style","home","x--y","x"*33):
   q=copy.deepcopy(SITE);q["pages"][1]["slug"]=slug
   with self.assertRaises(InvalidProject,msg=slug):compile_site(canonical(q))
  q=copy.deepcopy(SITE);q["pages"][0]["body"]="Visit https://example.org"
  with self.assertRaises(InvalidProject):compile_site(canonical(q))
  q=copy.deepcopy(SITE);q["pages"][1]["label"]="Home"
  with self.assertRaises(InvalidProject):compile_site(canonical(q))
  q=copy.deepcopy(SITE);q["pages"][1]["heading"]="<script>test</script>"
  p,g=compile_site(canonical(q));self.assertIn("&lt;script&gt;",p["files"]["services.html"]);self.assertNotIn("<script>",p["files"]["services.html"])
  p["files"]["brand.svg"]='<svg onload="alert(1)"></svg>'
  with self.assertRaises(InvalidProject):site_archive(p,g)
 def test_persistent_site_same_guarded_ledger_and_http(self):
  with tempfile.TemporaryDirectory() as t:
   seen=[]
   def model(messages):seen.append(messages);return validate_response(raw(canonical(SITE)),described=True)
   path=Path(t)/"judge.sqlite";demo=Demo(path,chat_model=model);a=demo.session();b=demo.session()
   srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
   origin="http://127.0.0.1:"+str(srv.server_port)
   def req(endpoint,body=None,sid=a):
    headers={"Cookie":"phantom_demo="+sid}
    if body is not None:headers.update({"Content-Type":"application/json","Origin":origin})
    try:
     with urllib.request.urlopen(urllib.request.Request(origin+endpoint,data=None if body is None else json.dumps(body).encode(),headers=headers)) as r:return r.status,r.read()
    except urllib.error.HTTPError as e:return e.code,e.read()
   try:
    for body in ({"description":BRIEF,"mode":"multipage","consent":False},{"description":BRIEF,"mode":"arbitrary","consent":True},{"description":BRIEF,"mode":"multipage","consent":True,"target":"x"}):self.assertEqual(req("/api/build",body)[0],400)
    body={"description":BRIEF,"mode":"multipage","consent":True};self.assertEqual(req("/api/build",body)[0],202)
    for _ in range(100):
     r=demo.state(a)["runs"].get("build",{})
     if r.get("state") in ("complete","unavailable","interrupted"):break
     time.sleep(.02)
    self.assertEqual(r["state"],"complete",r);self.assertEqual(seen[0][0]["content"],SITE_DEVELOPER)
    self.assertEqual(demo.state(a)["build_request"],{"description":BRIEF,"mode":"multipage"})
    self.assertEqual(req("/api/build",body)[0],202);self.assertEqual(len(seen),1)
    self.assertEqual(req("/api/build",{"description":BRIEF,"consent":True})[0],409)
    self.assertEqual(req("/api/build.zip",sid=b)[0],404)
    for page_name in ("index.html","about.html","services.html","style.css","brand.svg"):
     code,contents=req("/api/site/"+page_name);self.assertEqual(code,200);self.assertEqual(contents,r["result"]["project"]["files"][page_name].encode())
     self.assertEqual(req("/api/site/"+page_name,sid=b)[0],404)
    for unsafe in ("/api/site/../judge.py","/api/site/%2e%2e/judge.py","/api/site/judge.py","/api/site/index.html?x=1","/api/site/unknown.html","/api/site/index.html%2f"):
     conn=http.client.HTTPConnection("127.0.0.1",srv.server_port);conn.request("GET",unsafe,headers={"Cookie":"phantom_demo="+a});response=conn.getresponse();self.assertEqual(response.status,404,unsafe);response.read();conn.close()
    conn=http.client.HTTPConnection("127.0.0.1",srv.server_port);conn.request("GET","/api/site/index.html");response=conn.getresponse();self.assertEqual(response.status,401);response.read();conn.close()
    status,blob=req("/api/build.zip");self.assertEqual(status,200)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:self.assertIn("about.html",z.namelist())
    with demo.db() as db:self.assertEqual(demo.chat.count(db)[0],1);self.assertLessEqual(demo.chat.count(db)[1],RESERVE)
    reopened=Demo(path,chat_model=model);self.assertEqual(reopened.state(a)["runs"]["build"],r)
   finally:srv.shutdown();srv.server_close()
 def test_invalid_output_only_receipt_no_fabrication(self):
  with tempfile.TemporaryDirectory() as t:
   q=copy.deepcopy(SITE);q["pages"][1]["slug"]="../escape"
   demo=Demo(Path(t)/"judge.sqlite",chat_model=lambda m:validate_response(raw(canonical(q)),described=True));sid=demo.session();demo.submit(sid,"build",BRIEF,multipage=True)
   for _ in range(100):
    r=demo.state(sid)["runs"].get("build",{})
    if r.get("state") in ("complete","unavailable","interrupted"):break
    time.sleep(.02)
   self.assertEqual(r["state"],"unavailable");self.assertNotIn("project",r["result"]);self.assertIn("receipt",r["result"])
if __name__=="__main__":unittest.main()
