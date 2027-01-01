"""A fixture must obey the described research contract before passing a browser flow."""
import tempfile,time,unittest,hashlib
from pathlib import Path
from judge import Demo
from test_judge_admission import LocalHttp
import test_phantom as legacy
import test_judge_research_report as reports
class BrowserFixtureContract(unittest.TestCase):
 def test_described_research_valid_sources_vs_unsupported_legacy_fixture(self):
  with tempfile.TemporaryDirectory() as tmp:
   d=Demo(Path(tmp)/"db",search=lambda q:legacy.evidence(q) if q=="Legacy fixture" else reports.Report().evidence(q))
   h=LocalHttp(d)
   try:
    for topic,valid in [("Legacy fixture",False),("Urban shade materials",True),("Coral reef thermal resilience",True)]:
     cookie=h.guest();self.assertEqual(h.request("/api/research",{"topic":topic,"consent":True},cookie)[0],202)
     deadline=time.monotonic()+8
     while time.monotonic()<deadline:
      r=h.request("/api/state",cookie=cookie)[3]["runs"]["research"]
      if r["state"] in ("complete","unavailable"):break
      time.sleep(.03)
     else:self.fail("Fixture run did not finish")
     if not valid:
      self.assertEqual(r["state"],"unavailable")
      self.assertEqual(h.request("/api/research.md",cookie=cookie)[0],404)
      continue
     self.assertEqual(r["state"],"complete");self.assertEqual(r["result"]["count"],3)
     self.assertEqual({c["provider"] for c in r["result"]["coverage"]},{"Crossref","Europe PMC"})
     self.assertEqual([e["state"] for e in r["events"]],["pending","running","complete"])
     code,_,_,raw=h.request("/api/research.md",cookie=cookie)
     self.assertEqual(code,200);self.assertEqual(hashlib.sha256(raw).hexdigest(),r["result"]["sha256"])
   finally:h.close()
