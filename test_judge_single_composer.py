"""Real loopback HTTP asset and exact composer structure checks."""
import tempfile,unittest
from pathlib import Path
from html.parser import HTMLParser
from judge import Demo
from test_judge_admission import LocalHttp
class Elements(HTMLParser):
 def __init__(self):
  super().__init__();self.stack=[];self.ids={};self.primary=[];self.main=[];self.scripts=[]
 def handle_starttag(self,tag,attrs):
  attrs=dict(attrs);ident=attrs.get("id")
  parents=[a for _,a in self.stack]
  if ident:
   if ident in self.ids:raise ValueError("duplicate id")
   self.ids[ident]=attrs
  if tag=="button" and any("primary-tools" in a.get("class","").split() for a in parents):self.primary.append(ident or attrs.get("data-tool-target"))
  if tag in ("button","textarea") and any("composer-main" in a.get("class","").split() for a in parents):self.main.append(ident)
  if tag=="script":self.scripts.append(attrs.get("src"))
  if tag not in ("meta","link","img","input","br","hr","source","wbr","area","base","embed","param","track","col"):self.stack.append((tag,attrs))
 def handle_endtag(self,tag):
  for i in range(len(self.stack)-1,-1,-1):
   if self.stack[i][0]==tag:self.stack=self.stack[:i];return
class ComposerAssetTests(unittest.TestCase):
 def test_anonymous_get_has_compact_entrypoint_and_no_admission(self):
  with tempfile.TemporaryDirectory() as tmp:
   d=Demo(Path(tmp)/"db",search=lambda *_:self.fail("no external work"))
   h=LocalHttp(d);self.addCleanup(h.close)
   status,_,_,raw=h.request("/");self.assertEqual(status,200)
   page=Elements();page.feed(raw.decode())
   self.assertEqual(page.main,["composer-plus","voice-draft","realtime-toggle","run"])
   self.assertIn("hidden",page.ids["handsfree-toggle"]);self.assertIn("disabled",page.ids["realtime-toggle"])
   self.assertEqual(page.primary,["attach-image","research","build"])
   self.assertNotIn("open",page.ids["tools-more"]);self.assertNotIn("open",page.ids["voice-options"])
   self.assertIn("hidden",page.ids["composer-tools"])
   self.assertLess(page.scripts.index("/judge-composer-menu.js"),page.scripts.index("/judge.js"))
   asset=h.request("/judge-composer-menu.js");self.assertEqual(asset[0],200);self.assertIn(b"PhantomComposerMenu",asset[3])
   self.assertEqual(h.request("/api/computer/create",{"destination":"example","consent":True})[0],404)
   with d.db() as c:self.assertEqual(c.execute("SELECT count(*) FROM sessions").fetchone()[0],0)
