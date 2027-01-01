"""Local source fixtures, scope/consent/quotas; no external network."""
import tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from judge import Demo,Rejected
from judge_public_web import source,make_receipt,WebUnavailable,public_address,catalog
from test_judge_admission import LocalHttp
HTML=b'<html><title>Sample source</title><h1>Public heading</h1><script>do_not_execute()</script><p>Bounded source excerpt.</p></html>'
def fixture(s):return make_receipt(s,{"status":200,"content_type":"text/html","raw":HTML},123)
class PublicWeb(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.calls=[]
  def get(s):self.calls.append(s);return fixture(s)
  self.d=Demo(Path(self.tmp.name)/"judge.sqlite",web_fetch=get);self.h=LocalHttp(self.d);self.addCleanup(self.h.close)
 def wait(self,cookie):
  for _ in range(100):
   r=self.h.request("/api/state",cookie=cookie)[3]["runs"].get("web",{})
   if r.get("state") in ("complete","unavailable","interrupted"):return r
   time.sleep(.03)
  self.fail("source pending")
 def test_exact_catalog_and_source_text(self):
  self.assertEqual(len(catalog()),4);r=fixture("senda")
  self.assertIn("Public heading",r["content"]);self.assertNotIn("do_not_execute",r["content"]);self.assertFalse(r["receipt"]["rendered"])
  self.assertEqual(r["receipt"]["source_url"],source("senda")["url"])
  with self.assertRaises(WebUnavailable):source("https://arbitrary.invalid/")
  for x in ("127.0.0.1","::1","192.168.1.2","not-ip"):self.assertFalse(public_address(x))
 def test_http_explicit_consent_owned_download_idempotency(self):
  a=self.h.guest();b=self.h.guest();payload={"source_id":"senda","consent":True}
  self.assertEqual(self.h.request("/api/web",payload)[0],401)
  self.assertEqual(self.h.request("/api/web",{**payload,"consent":False},a)[0],400)
  self.assertEqual(self.h.request("/api/web",{"source_id":"https://bad.invalid","consent":True},a)[0],400)
  self.assertEqual(self.h.request("/api/web",payload,a)[0],202)
  r=self.wait(a);self.assertEqual(r["state"],"complete")
  self.assertEqual(self.h.request("/api/web",payload,a)[0],202);self.assertEqual(self.calls,["senda"])
  self.assertEqual(self.h.request("/api/web",{"source_id":"crossref","consent":True},a)[0],409)
  self.assertEqual(self.h.request("/api/web.md",cookie=a)[3],r["result"]["content"].encode())
  self.assertEqual(self.h.request("/api/web.md",cookie=b)[0],404)
  self.assertEqual(self.h.request("/api/web.jpg",cookie=a)[0],404)
 def test_shared_existing_research_budget_and_blocked_evidence(self):
  a=self.h.guest();b=self.h.guest()
  def blocked(_):raise WebUnavailable("Public site refused HTTP 403. No redirect or challenge bypass attempted.")
  self.d.web_fetch=blocked
  with patch("judge.MAX_RESEARCH",1):
   self.assertEqual(self.h.request("/api/web",{"source_id":"senda","consent":True},a)[0],202)
   r=self.wait(a);self.assertEqual(r["state"],"unavailable");self.assertIn("403",r["result"]["message"]);self.assertNotIn("content",r["result"])
   self.assertEqual(self.h.request("/api/research",{"topic":"Public topic","consent":True},b)[0],429)
   state=self.h.request("/api/state",cookie=b)[3];self.assertFalse(state["lanes"]["web"]["available"]);self.assertFalse(state["lanes"]["research"]["available"])
 def test_disabled_no_auto_fetch(self):
  self.d.web_fetch=None;a=self.h.guest()
  self.assertFalse(self.h.request("/api/state",cookie=a)[3]["lanes"]["web"]["available"])
  self.assertEqual(self.h.request("/api/web",{"source_id":"senda","consent":True},a)[0],503);self.assertEqual(self.calls,[])
if __name__=="__main__":unittest.main()
