"""Single admitted conversation produces inert validated task proposals, no provider."""
import json,tempfile,unittest,time
from pathlib import Path
from unittest.mock import patch
from judge import Demo
from judge_muse import *
from judge_threads import create_thread
from test_judge_muse import raw
from project_artifact import canonical
from test_judge_site_ast import SITE,BRIEF

def envelope(answer,kind,value="",mode="none"):return canonical({"answer":answer,"action":{"kind":kind,"value":value,"mode":mode}})
class TaskPlanTests(unittest.TestCase):
 def test_plain_and_strict_actions(self):
  self.assertEqual(task_envelope("A normal answer"),("A normal answer",None))
  for kind,val,mode in [('research','https://example.org','none'),('build','deploy a wallet signing application','single'),('view','../../secret','none'),('transfer','money','none'),('build','a'*1601,'single')]:
   self.assertIsNone(task_envelope(envelope("No work yet.",kind,val,mode))[1])
  self.assertIsNone(task_envelope(envelope("Answer","none"))[1])
  for bad in ('{"answer":"hi","answer":"bye","action":{}}','[1]','{"answer":"hi","action":{},"extra":true}'):
   with self.assertRaises(ValueError):task_envelope(bad)
  self.assertEqual(task_envelope(envelope("Research can start after review","research","Daylight and sleep","none"))[1]["value"],"Daylight and sleep")
 def test_exact_schema_and_one_call(self):
  class Response:
   def __enter__(self):return self
   def __exit__(self,*a):pass
   def read(self,*a):return json.dumps(raw(envelope("Ready to help","build",BRIEF,"multipage"))).encode()
  with patch("judge_muse.urllib.request.build_opener") as op:
   op.return_value.open.return_value=Response()
   a=MuseAdapter(gateway="http://sprite.internal/v1/gateway/custom_api/fixture")
   x=a(messages_for("Can you help make a site?",locale="es-ES",plan_enabled=True));req=op.return_value.open.call_args.args[0];body=json.loads(req.data)
   self.assertEqual(body["response_format"],task_response_format());self.assertEqual(body["max_completion_tokens"],MAX_OUTPUT_TOKENS);self.assertNotIn("tools",body);self.assertEqual(op.return_value.open.call_count,1);self.assertEqual(x["receipt"]["micro_usd"],2521)
 def test_durable_scope_admission_history_and_build(self):
  seen=[]
  def model(messages):
   seen.append(messages)
   if messages[0]["content"]==SITE_DEVELOPER:return validate_response(raw(canonical(SITE)),described=True)
   if messages[-1]["content"]=="What did I ask?":return validate_response(raw("You wanted a site."))
   return validate_response(raw(envelope("I can prepare this project.",'build',BRIEF,'multipage')))
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'db';d=Demo(path,chat_model=model,agent_plans=True);a,b=d.session(),d.session()
   with d.db() as conn:tid=create_thread(conn,a)
   prompt="Could you put together a website for my bicycle repair studio with several pages?"
   ident="a"*32;self.assertTrue(d.chat.admit(a,ident,prompt,False,thread_id=tid));d.chat.run(a,ident)
   s=d.state(a);turn=s["chat_turns"][0];self.assertEqual(turn["thread_id"],tid);self.assertEqual(turn["answer"],"I can prepare this project.");self.assertEqual(turn["task_plan"]["action"]["value"],BRIEF);self.assertEqual(s["runs"],{});self.assertEqual(len(seen),1)
   self.assertEqual(d.state(b)["chat_turns"],[])
   with d.db() as conn:self.assertEqual(d.chat.count(conn),(1,2521))
   d=Demo(path,chat_model=model,agent_plans=True);self.assertEqual(d.state(a)["chat_turns"][0]["task_plan"],turn["task_plan"])
   d.submit(a,"build",BRIEF,multipage=True,thread_id=tid)
   for _ in range(100):
    s=d.state(a);run=s["runs"]["build"]
    if run["state"]!="pending" and run["state"]!="running":break
    time.sleep(.02)
   self.assertEqual(run["state"],"complete");self.assertEqual(run["thread_id"],tid);self.assertEqual(len(seen),2)
   self.assertTrue(d.chat.admit(a,"b"*32,"What did I ask?",True,thread_id=tid));d.chat.run(a,"b"*32)
   assistant=[x["content"] for x in seen[-1] if x["role"]=="assistant"];self.assertEqual(assistant,["I can prepare this project."])
   with d.db() as conn:conn.execute("UPDATE judge_chat_turns SET task_plan=? WHERE session=? AND request_id=?",(canonical({"action":{"kind":"view","value":"workspace","mode":"none"},"sha256":"0"*64}),a,ident))
   self.assertNotIn("task_plan",d.state(a)["chat_turns"][0])
 def test_invalid_envelope_settled_without_replay(self):
  with tempfile.TemporaryDirectory() as tmp:
   d=Demo(Path(tmp)/'db',chat_model=lambda _:validate_response(raw('{"bad":true}')),agent_plans=True);sid=d.session();ident="c"*32;d.chat.admit(sid,ident,"Do a thing",False);d.chat.run(sid,ident)
   t=d.state(sid)["chat_turns"][0];self.assertEqual(t["state"],"unavailable");self.assertNotIn("task_plan",t)
   with d.db() as conn:self.assertEqual(d.chat.count(conn),(1,2521))
