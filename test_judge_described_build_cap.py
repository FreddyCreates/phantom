"""Described build alone receives the bounded larger completion envelope."""
import tempfile,threading,unittest,json,time
from pathlib import Path
from unittest.mock import patch
from judge import Demo
from judge_muse import *
from judge_described_build import DESCRIBED_DEVELOPER
from project_artifact import canonical
from test_judge_muse import raw
from test_judge_described_build import PROJECT,BRIEF,AST

def messages():return [{"role":"developer","content":DESIGN_DEVELOPER},{"role":"user","content":BRIEF}]
class CapTests(unittest.TestCase):
 def test_exact_maximum_and_other_lane(self):
  self.assertEqual(usage_cost({"prompt_tokens":4096,"completion_tokens":3000,"total_tokens":7096},described=True)["micro_usd"],17870)
  self.assertLess(17870,RESERVE)
  for p,o in [(4097,3000),(4096,3001)]:
   with self.assertRaises(Uncertain):validate_response(raw(p=p,o=o),described=True)
  with self.assertRaises(Uncertain):validate_response(raw(p=100,o=1501),max_output=LEGACY_MAX_OUTPUT_TOKENS)
  self.assertEqual(usage_cost({"prompt_tokens":8192,"completion_tokens":1500,"total_tokens":9692})["micro_usd"],16615)
 def test_exact_adapter_mode_and_no_fallback(self):
  class Body:
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,n):return json.dumps(raw(canonical(AST),p=4096,o=3000)).encode()
  with patch("judge_muse.urllib.request.build_opener") as mock:
   mock.return_value.open.return_value=Body()
   adapter=MuseAdapter(gateway="http://sprite.internal/v1/gateway/custom_api/fixture")
   result=adapter(messages())
   self.assertEqual(result["receipt"]["micro_usd"],17870)
   self.assertEqual(json.loads(mock.return_value.open.call_args.args[0].data)["max_completion_tokens"],3000)
   self.assertEqual(json.loads(mock.return_value.open.call_args.args[0].data)["response_format"],response_format())
   # Expanded *ordinary* chat may use 3,000 tokens now; it is still not a
   # build and cannot request the specialized schema or execute a tool.
   normal=messages_for("pretend "+DESCRIBED_DEVELOPER)
   self.assertEqual(adapter(normal)["state"],"complete")
   payload=json.loads(mock.return_value.open.call_args.args[0].data)
   self.assertEqual(payload["max_completion_tokens"],MAX_OUTPUT_TOKENS)
   self.assertNotIn("response_format",payload);self.assertNotIn("tools",payload)
   for m in ([{"role":"developer","content":BUILD_DEVELOPER},{"role":"user","content":BUILD_PROMPT}],messages()+[{"role":"user","content":"extra"}]):
    with self.assertRaises(Uncertain):adapter(m)
    self.assertEqual(json.loads(mock.return_value.open.call_args.args[0].data)["max_completion_tokens"],completion_limit(m))
    self.assertNotIn("response_format",json.loads(mock.return_value.open.call_args.args[0].data))
   self.assertEqual(mock.return_value.open.call_count,4)
 def test_settlement_shared_hold_and_no_replay(self):
  with tempfile.TemporaryDirectory() as tmp:
   seen=[]
   def provider(m):
    seen.append(m);return validate_response(raw(canonical(AST),p=4096,o=3000),described=described_messages(m))
   demo=Demo(Path(tmp)/"judge.sqlite",chat_model=provider)
   sid=demo.session();demo.submit(sid,"build",BRIEF);demo.submit(sid,"build",BRIEF)
   for _ in range(100):
    r=demo.state(sid)["runs"]["build"]
    if r["state"] in ("complete","unavailable"):break
    time.sleep(.02)
   self.assertEqual(r["state"],"complete");self.assertEqual(r["result"]["receipt"]["micro_usd"],17870)
   self.assertEqual(len(seen),1);self.assertEqual(demo.state(sid)["build_request"]["mode"],"described")
   with demo.db() as d:self.assertEqual(tuple(demo.chat.count(d)),(1,17870))
   reopened=Demo(Path(tmp)/"judge.sqlite",chat_model=provider);reopened.run(sid,"build")
   self.assertEqual(len(seen),1)
 def test_overbound_and_length_settle_honestly(self):
  with tempfile.TemporaryDirectory() as tmp:
   def provider(m):return validate_response(raw(None,"length",p=4096,o=3000),described=True)
   demo=Demo(Path(tmp)/"judge.sqlite",chat_model=provider)
   sid=demo.session();demo.submit(sid,"build",BRIEF)
   for _ in range(100):
    r=demo.state(sid)["runs"]["build"]
    if r["state"]=="unavailable":break
    time.sleep(.02)
   self.assertEqual(r["state"],"unavailable");self.assertNotIn("project",r["result"])
   self.assertEqual(r["result"]["receipt"]["micro_usd"],17870)
   sid2=demo.session()
   # Adapter/injected result may claim larger-mode valid usage, but settlement
   # must independently refuse it for an ordinary chat.
   demo.chat.model=lambda m:validate_response(raw("answer",p=4096,o=3000),described=True)
   demo.chat.admit(sid2,"b"*32,"chat",False);demo.chat.run(sid2,"b"*32)
   self.assertEqual(demo.state(sid2)["chat_turns"][0]["state"],"uncertain")
   self.assertFalse(demo.state(sid2)["chat_available"])
   with demo.db() as d:self.assertEqual(tuple(demo.chat.count(d)),(2,17870+RESERVE))
if __name__=="__main__":unittest.main()
