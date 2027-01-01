"""Structured output design compilation and historical mode compatibility."""
import copy,json,tempfile,time,unittest,sqlite3,io,zipfile
from pathlib import Path
from judge import Demo
from judge_described_build import DESCRIBED_DEVELOPER,EMPTY_JS
from judge_design_ast import compile_design,DESIGN_DEVELOPER,response_format
from judge_muse import BUILD_ID,RESERVE,validate_response
from project_artifact import canonical,archive,InvalidProject
from test_judge_muse import raw
from test_judge_described_build import AST,PROJECT,BRIEF
class DesignAST(unittest.TestCase):
 def test_distinct_designs_and_provenance(self):
  a,pa=compile_design(canonical(AST))
  bspec=copy.deepcopy(AST);bspec.update(title="Bicycle Workshop",summary="Fictional repair service",hero_heading="Tune your bicycle",hero_body="Brake and gear adjustments.",theme="ocean",layout="grid")
  bspec["sections"]=[{"heading":"Opening hours","body":"Tuesday to Saturday","cards":[{"heading":"Repairs","body":"Wheel and brake service"}]}]
  b,pb=compile_design(canonical(bspec))
  self.assertNotEqual(a,b);self.assertNotEqual(pa["design_sha256"],pb["design_sha256"])
  self.assertIn("Garden Studio",a["files"]["index.html"]);self.assertIn("Tune your bicycle",b["files"]["index.html"]);self.assertIn("Opening hours",b["files"]["index.html"]);self.assertNotEqual(a["files"]["style.css"],b["files"]["style.css"])
  self.assertEqual(b["files"]["app.js"],EMPTY_JS)
  self.assertEqual(compile_design(canonical(bspec)),(b,pb))
  z=zipfile.ZipFile(io.BytesIO(archive(b,generation=pb)))
  self.assertEqual(json.loads(z.read("phantom-manifest.json"))["generation"],pb)
 def test_invalid_spec_and_escape(self):
  for field,val in (("theme","url(x)"),("layout","unknown"),("title","x"*101),("hero_body","https://example.org"),("sections",[]),("sections",[{"heading":"x","body":"x","cards":[],"script":"code"}]),("sections",[{**AST["sections"][0],"cards":[AST["sections"][0]["cards"][0]]*4}])):
   s=copy.deepcopy(AST);s[field]=val
   with self.assertRaises(InvalidProject):compile_design(canonical(s))
  with self.assertRaises(InvalidProject):compile_design(canonical({**AST,"files":{}}))
  with self.assertRaises(InvalidProject):compile_design('{"title":"a","title":"b"}')
  s=copy.deepcopy(AST);s["hero_body"]="<img onerror='x'> & text"
  p,_=compile_design(canonical(s));self.assertIn("&lt;img",p["files"]["index.html"]);self.assertNotIn("<img",p["files"]["index.html"])
 def test_strict_schema_and_version(self):
  fmt=response_format();self.assertEqual(fmt["type"],"json_schema");self.assertIs(fmt["json_schema"]["strict"],True)
  def check(o):
   if o.get("type")=="object":
    self.assertFalse(o["additionalProperties"]);self.assertEqual(set(o["required"]),set(o["properties"]))
    for v in o["properties"].values():check(v)
   if o.get("type")=="array":check(o["items"])
  check(fmt["json_schema"]["schema"])
  self.assertNotEqual(DESIGN_DEVELOPER,DESCRIBED_DEVELOPER)
 def test_legacy_rows_no_replay_and_duplicate(self):
  with tempfile.TemporaryDirectory() as t:
   path=Path(t)/"db";seen=[]
   def provider(m):seen.append(m);return validate_response(raw(canonical(PROJECT)),described=True)
   d=Demo(path,chat_model=provider);sid=d.session()
   # Emulate pre-upgrade exact legacy admitted row without changing its identity.
   with d.db() as c:
    c.execute("BEGIN IMMEDIATE");d.chat.reserve_build(c,sid,BRIEF,True)
    c.execute("UPDATE judge_chat_turns SET messages=? WHERE session=? AND request_id=?",(canonical([{"role":"developer","content":DESCRIBED_DEVELOPER},{"role":"user","content":BRIEF}]),sid,BUILD_ID))
    c.execute("INSERT INTO runs VALUES(?,?,?,NULL)",(sid,"build","pending"))
   d.run(sid,"build")
   r=d.state(sid);self.assertEqual(r["build_request"],{"description":BRIEF,"mode":"described"})
   self.assertEqual(r["runs"]["build"]["result"]["project"],PROJECT)
   self.assertNotIn("generation",r["runs"]["build"]["result"]["manifest"])
   reopened=Demo(path,chat_model=provider);reopened.submit(sid,"build",BRIEF);reopened.run(sid,"build")
   self.assertEqual(len(seen),1);self.assertEqual(reopened.state(sid)["runs"]["build"],r["runs"]["build"])
if __name__=="__main__":unittest.main()
