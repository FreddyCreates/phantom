"""Real scholarly parser + injected data, actual local session/HTTP/SQLite."""
import tempfile,threading,time,unittest,urllib.parse,urllib.request,urllib.error,json,hashlib
from pathlib import Path
from unittest.mock import patch
from judge import Demo,server,Rejected,QUERY
from phantom import scholarly
from judge_described_research import source_register,topic_text,InvalidTopic
TOPICS=("Urban tree canopy cooling","Marine microplastic filtration")
class Research(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"research.sqlite";self.calls=[]
  def fetch(url):
   u=urllib.parse.urlsplit(url);q=urllib.parse.parse_qs(u.query)
   if u.netloc=="api.crossref.org":
    topic=q["query.bibliographic"][0];self.calls.append((u.netloc,topic))
    return {"message":{"items":[{"DOI":"10.1234/"+str(TOPICS.index(topic)+1),"title":[topic+" primary fixture"],"author":[{"family":"Example"}],"published":{"date-parts":[[2026]]}}]}}
   if u.netloc=="www.ebi.ac.uk":
    topic=q["query"][0];self.calls.append((u.netloc,topic))
    return {"resultList":{"result":[{"id":str(100+TOPICS.index(topic)),"source":"MED","title":topic+" companion fixture","authorString":"Example","pubYear":"2026","abstractText":"Not in downloaded register"}]}}
   raise AssertionError("Unexpected endpoint")
  self.search=lambda q:scholarly(q,fetch=fetch)
  self.demo=Demo(self.path,search=self.search);self.a=self.demo.session();self.b=self.demo.session()
 def tearDown(self):self.tmp.cleanup()
 def wait(self,sid):
  for _ in range(100):
   r=self.demo.state(sid)["runs"].get("research",{})
   if r.get("state") in ("complete","unavailable","interrupted"):return r
   time.sleep(.02)
  self.fail("timeout")
 def test_two_topics_actual_parser_and_durable_scope(self):
  for sid,t in zip((self.a,self.b),TOPICS):
   self.demo.submit(sid,"research",t);self.demo.submit(sid,"research",t)
   r=self.wait(sid);self.assertEqual(r["state"],"complete")
   self.assertIn(t,r["result"]["content"]);self.assertNotIn("Not in downloaded register",r["result"]["content"])
   self.assertEqual(r["result"]["count"],2)
   self.assertEqual(r["result"]["sha256"],hashlib.sha256(r["result"]["content"].encode()).hexdigest())
   self.assertEqual(self.demo.state(sid)["research_request"],{"topic":t,"mode":"described"})
  self.assertEqual(self.calls,[("api.crossref.org",TOPICS[0]),("www.ebi.ac.uk",TOPICS[0]),("api.crossref.org",TOPICS[1]),("www.ebi.ac.uk",TOPICS[1])])
  self.assertNotIn(TOPICS[1],self.demo.state(self.a)["runs"]["research"]["result"]["content"])
  reopened=Demo(self.path,search=self.search)
  self.assertEqual(reopened.state(self.a)["research_request"]["topic"],TOPICS[0])
  with self.assertRaises(Rejected):reopened.submit(self.a,"research",TOPICS[1])
  with self.assertRaises(Rejected):reopened.submit(self.a,"research")
  self.assertEqual(len(self.calls),4)
 def test_http_consent_scope_download(self):
  srv=server(self.demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
  endpoint="http://127.0.0.1:"+str(srv.server_port)
  def req(path,body=None,cookie=None,origin=True):
   headers={}
   if cookie:headers["Cookie"]="phantom_demo="+cookie
   if body is not None:
    headers["Content-Type"]="application/json"
    if origin:headers["Origin"]=endpoint
   try:
    with urllib.request.urlopen(urllib.request.Request(endpoint+path,data=None if body is None else json.dumps(body).encode(),headers=headers)) as r:return r.status,r.read()
   except urllib.error.HTTPError as e:return e.code,e.read()
  try:
   for bad in ({"topic":TOPICS[0],"consent":False},{"topic":TOPICS[0],"consent":True,"url":"https://example.org"},{"topic":"https://example.org","consent":True}):
    self.assertEqual(req("/api/research",bad,self.a)[0],400)
   body={"topic":TOPICS[0],"consent":True}
   self.assertEqual(req("/api/research",body)[0],401)
   self.assertEqual(req("/api/research",body,self.a,False)[0],403)
   self.assertEqual(req("/api/research",body,self.a)[0],202)
   result=self.wait(self.a)["result"]
   self.assertEqual(req("/api/research.md",cookie=self.a),(200,result["content"].encode()))
   self.assertEqual(req("/api/research.md",cookie=self.b)[0],404)
   self.assertEqual(req("/api/research",{"topic":TOPICS[1],"consent":True},self.a)[0],409)
  finally:srv.shutdown();srv.server_close()
 def test_global_cap_and_input(self):
  for t in ("https://example.org","user@example.org","api key abc","a OR b","title:stuff","x"*401,""):
   with self.assertRaises(Rejected):self.demo.submit(self.a,"research",t)
  with patch("judge.MAX_RESEARCH",1):
   self.demo.submit(self.a,"research",TOPICS[0]);self.wait(self.a)
   with self.assertRaises(Rejected):self.demo.submit(self.b,"research",TOPICS[1])
 def test_invalid_or_empty_outcome_never_fabricated(self):
  self.demo.search=lambda q:{"query":q,"sources":[],"coverage":[],"observed":1}
  self.demo.submit(self.a,"research",TOPICS[0])
  r=self.wait(self.a);self.assertEqual(r["state"],"unavailable");self.assertNotIn("content",r["result"])
 def test_untrusted_source_links_and_metadata(self):
  e=self.search(TOPICS[0]);e["sources"][0]["title"]="[Click](javascript:evil) <script>"
  r=source_register(TOPICS[0],e);self.assertIn("\\[Click\\]",r["content"]);self.assertNotIn("<script>",r["content"])
  e["sources"][0]["url"]="https://example.org/leak"
  with self.assertRaises(InvalidTopic):source_register(TOPICS[0],e)
  with self.assertRaises(InvalidTopic):source_register(TOPICS[1],e)
if __name__=="__main__":unittest.main()
