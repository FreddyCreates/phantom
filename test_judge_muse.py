"""Synthetic contract, quota, idempotence and HTTP tests. No provider calls."""
import json,tempfile,threading,unittest,urllib.request,urllib.error,time
from pathlib import Path
from unittest.mock import patch
from judge import Demo,server
from judge_muse import *
def raw(text="Here is a useful answer.",finish="stop",p=177,o=541,reasoning=448):
 return {"id":"chatcmpl-fixture","model":MODEL,"choices":[{"finish_reason":finish,"message":{"role":"assistant","content":text}}],"usage":{"prompt_tokens":p,"completion_tokens":o,"total_tokens":p+o,"prompt_tokens_details":{"cached_tokens":0},"completion_tokens_details":{"reasoning_tokens":reasoning}}}
class ProviderTests(unittest.TestCase):
 def test_exact_provider_and_cost(self):
  result=validate_response(raw());self.assertEqual(result["receipt"]["micro_usd"],2521);self.assertEqual(result["receipt"]["reasoning_tokens"],448)
  r=raw();r["usage"]["prompt_tokens_details"]["cached_tokens"]=100;self.assertEqual(validate_response(r)["receipt"]["micro_usd"],2521)
  maximum=usage_cost({"prompt_tokens":8192,"completion_tokens":1500,"total_tokens":9692})
  self.assertLessEqual(maximum["micro_usd"],RESERVE)
  for bad in (raw(p=MAX_PROMPT_TOKENS+1),raw(o=MAX_OUTPUT_TOKENS+1),raw(reasoning=542),{**raw(),"model":"other"},raw(p=-1)):
   with self.assertRaises(Uncertain):validate_response(bad)
 def test_null_length_and_tool_result(self):
  r=validate_response(raw(None,"length"));self.assertEqual(r["state"],"unavailable");self.assertEqual(r["receipt"]["finish_reason"],"length");self.assertEqual(r["receipt"]["micro_usd"],2521)
  r=validate_response(raw("Partial answer","length"));self.assertEqual(r["state"],"unavailable");self.assertIsNone(r["answer"]);self.assertEqual(r["receipt"]["finish_reason"],"length");self.assertEqual(r["receipt"]["micro_usd"],2521)
  r=raw("ignored","tool_calls");r["choices"][0]["message"]["tool_calls"]=[{}];self.assertIsNone(validate_response(r)["answer"])
 def test_exact_endpoint_payload_no_auto_retry(self):
  class Body:
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,n):return json.dumps(raw()).encode()
  with patch("judge_muse.urllib.request.build_opener") as opener:
   opener.return_value.open.return_value=Body()
   a=MuseAdapter("synthetic-test-key");r=a(messages_for("Explain tasks"))
   req=opener.return_value.open.call_args.args[0];body=json.loads(req.data)
   self.assertEqual(req.full_url,URL);self.assertEqual(req.get_method(),"POST");self.assertEqual(body["model"],MODEL);self.assertEqual(body["max_completion_tokens"],MAX_OUTPUT_TOKENS);self.assertEqual(body["reasoning_effort"],"low");self.assertEqual(body["n"],1);self.assertFalse(body["stream"]);self.assertNotIn("tools",body);self.assertEqual(opener.return_value.open.call_count,1);self.assertNotIn("synthetic-test-key",json.dumps(r))
 def test_exact_custom_gateway_without_authorization(self):
  class Body:
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,n):return json.dumps(raw()).encode()
  base="http://sprite.internal/v1/gateway/custom_api/fixture"
  with patch("judge_muse.urllib.request.build_opener") as opener:
   opener.return_value.open.return_value=Body();result=MuseAdapter(gateway=base)(messages_for("test"))
   req=opener.return_value.open.call_args.args[0]
   self.assertEqual(req.full_url,base+"/v1/chat/completions")
   self.assertNotIn("Authorization",dict(req.header_items()));self.assertEqual(result["receipt"]["transport"],"fly-custom-api")
  for bad in ("https://sprite.internal/v1/gateway/custom_api/fixture","http://sprite.internal/v1/gateway/custom_api/../other","http://sprite.internal/v1/gateway/openrouter/fixture","http://example.invalid"):
   with self.assertRaises(ValueError):MuseAdapter(gateway=bad)
 def test_bounded_history(self):
  full=messages_for("x"*4096,[("previous","answer")]);self.assertEqual(len(full),4);self.assertEqual(full[-1]["content"],"x"*4096)
  result=messages_for("next",[("prior","answer")]);self.assertEqual(result[-3]["content"],"prior")
  with self.assertRaises(ChatRejected):messages_for("é"*(MAX_CURRENT_BYTES//2+1))
  with self.assertRaises(ChatRejected):messages_for("bad\0")
class LedgerTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"judge.sqlite";self.calls=[]
  def model(messages):self.calls.append(messages);return validate_response(raw())
  self.d=Demo(self.path,search=lambda q:None,chat_model=model);self.a=self.d.session();self.b=self.d.session()
 def tearDown(self):self.tmp.cleanup()
 def test_own_history_receipt_reopen_idempotent(self):
  rid="a"*32;self.assertTrue(self.d.chat.admit(self.a,rid,"First",False));self.assertFalse(self.d.chat.admit(self.a,rid,"First",False))
  with self.assertRaises(ChatRejected):self.d.chat.admit(self.a,rid,"Changed",False)
  with self.assertRaises(ChatRejected):self.d.chat.admit(self.a,"b"*32,"Concurrent",False)
  self.d.chat.run(self.a,rid);self.d.chat.run(self.a,rid);self.assertEqual(len(self.calls),1)
  self.assertTrue(self.d.chat.admit(self.b,"b"*32,"Other session",True));self.d.chat.run(self.b,"b"*32);self.assertEqual(len(self.calls[-1]),2)
  self.d.chat.admit(self.a,"c"*32,"Follow up",True);self.d.chat.run(self.a,"c"*32)
  self.assertEqual([m["content"] for m in self.calls[-1]][1:],["First","Here is a useful answer.","Follow up"])
  self.d.chat.admit(self.a,"d"*32,"No history",False);self.d.chat.run(self.a,"d"*32);self.assertEqual(len(self.calls[-1]),2)
  reopened=Demo(self.path,chat_model=self.d.chat.model);self.assertEqual(len(reopened.state(self.a)["chat_turns"]),3);self.assertEqual(len(reopened.state(self.b)["chat_turns"]),1)
  with reopened.db() as d:self.assertEqual(reopened.chat.count(d)[1],2521*4)
 def test_cap_transactions_and_uncertain_reservation(self):
  # Force exactly one reservation to fit, with simultaneous separate sessions.
  gate=threading.Barrier(2);results=[]
  def attempt(sid,rid):
   gate.wait()
   try:results.append((sid,self.d.chat.admit(sid,rid,"prompt",False)))
   except ChatRejected as e:results.append((sid,e.status))
  with patch("judge_muse.CAP",RESERVE):
   threads=[threading.Thread(target=attempt,args=(sid,rid)) for sid,rid in [(self.a,"a"*32),(self.b,"b"*32)]]
   for t in threads:t.start()
   for t in threads:t.join()
   self.assertEqual(sorted(str(r[1]) for r in results),["429","True"])
   sid=next(s for s,v in results if v is True);rid="a"*32 if sid==self.a else "b"*32
   self.d.chat.model=lambda m:(_ for _ in ()).throw(TimeoutError())
   self.d.chat.run(sid,rid)
   self.assertEqual(self.d.state(sid)["chat_turns"][0]["state"],"uncertain")
   with self.d.db() as d:self.assertEqual(self.d.chat.count(d)[1],RESERVE)
   reopened=Demo(self.path,chat_model=lambda m:None)
   with self.assertRaises(ChatRejected):reopened.chat.admit(self.a,"c"*32,"prompt",False)
 def test_restart_pending_and_bounded_turns(self):
  self.d.chat.admit(self.a,"a"*32,"pending",False);r=Demo(self.path,chat_model=self.d.chat.model)
  self.assertEqual(r.state(self.a)["chat_turns"][0]["state"],"uncertain")
  for i in range(4):
   rid=str(i)*32;r.chat.admit(self.a,rid,"turn",False);r.chat.run(self.a,rid)
  with self.assertRaises(ChatRejected):r.chat.admit(self.a,"f"*32,"limit",False)
  with r.db() as d:self.assertEqual(r.chat.count(d)[1],RESERVE+4*2521)
 def test_provenance_freezes_and_null_settles(self):
  self.d.chat.model=lambda m:validate_response(raw(None,"length"));self.d.chat.admit(self.a,"a"*32,"null",False);self.d.chat.run(self.a,"a"*32)
  self.assertEqual(self.d.state(self.a)["chat_turns"][0]["receipt"]["finish_reason"],"length")
  self.d.chat.model=lambda m:validate_response({**raw(),"model":"wrong"});self.d.chat.admit(self.a,"b"*32,"bad",False);self.d.chat.run(self.a,"b"*32)
  self.assertFalse(self.d.state(self.a)["chat_available"])
  with self.d.db() as d:self.assertEqual(self.d.chat.count(d)[1],2521+RESERVE)
 def test_global_admissions(self):
  with patch("judge_muse.MAX_ADMISSIONS",1):
   self.d.chat.admit(self.a,"a"*32,"one",False);self.d.chat.run(self.a,"a"*32)
   with self.assertRaises(ChatRejected):self.d.chat.admit(self.b,"b"*32,"two",False)
 def test_http_consent_and_isolation(self):
  srv=server(self.d,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base="http://127.0.0.1:"+str(srv.server_port)
  def req(path,body=None,sid=None):
   headers={}
   if sid:headers["Cookie"]="phantom_demo="+sid
   if body is not None:headers.update({"Origin":base,"Content-Type":"application/json"})
   request=urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
   try:
    with urllib.request.urlopen(request) as response:return response.status,json.loads(response.read())
   except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
  try:
   body={"request_id":"a"*32,"text":"Hello","include_history":False,"consent":True}
   self.assertEqual(req("/api/chat",body)[0],401)
   self.assertEqual(req("/api/chat",{**body,"consent":False},self.a)[0],400)
   self.assertEqual(req("/api/chat",{**body,"wallet":"no"},self.a)[0],400)
   self.assertEqual(req("/api/chat",body,self.a)[0],202)
   for _ in range(50):
    turns=req("/api/state",sid=self.a)[1]["chat_turns"]
    if turns and turns[0]["state"]=="complete":break
    time.sleep(.02)
   self.assertEqual(turns[0]["state"],"complete");self.assertEqual(req("/api/state",sid=self.b)[1]["chat_turns"],[])
   marker=req("/api/state",sid=self.a)[1]["history_scope"];other=req("/api/state",sid=self.b)[1]["history_scope"]
   follow={**body,"request_id":"b"*32,"text":"follow","include_history":True}
   self.assertEqual(req("/api/chat",follow,self.a)[0],403)
   self.assertEqual(req("/api/chat",{**follow,"history_scope":other},self.a)[0],403)
   self.assertEqual(req("/api/chat",{**follow,"history_scope":marker},self.a)[0],202)
   for _ in range(50):
    t=req("/api/state",sid=self.a)[1]["chat_turns"]
    if len(t)==2 and t[1]["state"]=="complete":break
    time.sleep(.02)
   self.assertEqual(len(self.calls[-1]),4)
  finally:srv.shutdown();srv.server_close()
if __name__=="__main__":unittest.main()
