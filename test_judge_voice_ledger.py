"""Shared cap, WAV admission and metadata-only transcription tests; no actual provider."""
import json,tempfile,threading,unittest,urllib.request,urllib.error,time
from pathlib import Path
from unittest.mock import patch
from judge import Demo,server
from judge_muse import ChatRejected,RESERVE,validate_response
from judge_muse_voice import validate_response as validate_voice,clip_frames,VOICE_RESERVE_MICRO_USD,VOICE_MAX_SESSION_ADMISSIONS,VoiceUncertain
from test_judge_muse import raw
from test_judge_muse_voice import wav,payload
class VoiceLedgerTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"judge.sqlite";self.calls=[]
  def voice(audio,*,reserved_micro_usd):
   self.calls.append((clip_frames(audio),reserved_micro_usd))
   frames=clip_frames(audio);return validate_voice(payload(transcript="Private fixture spoken text",audioDurationMs=(frames*1000+15999)//16000),frames)
  self.demo=Demo(self.path,chat_model=lambda m:validate_response(raw()),voice_model=voice);self.a=self.demo.session();self.b=self.demo.session()
 def tearDown(self):self.tmp.cleanup()
 def test_metadata_only_duplicate_hold_and_cap(self):
  result=self.demo.voice.transcribe(self.a,"a"*32,wav())
  self.assertEqual(result["transcript"],"Private fixture spoken text");self.assertFalse(result["receipt"]["provider_cost_reported"]);self.assertEqual(self.calls,[(16000,2000)])
  self.assertEqual(self.demo.state(self.a)["recorded_voice_remaining"],VOICE_MAX_SESSION_ADMISSIONS-1)
  with self.assertRaises(ChatRejected):self.demo.voice.transcribe(self.a,"a"*32,wav())
  with self.assertRaises(ChatRejected):self.demo.voice.transcribe(self.a,"a"*32,wav(10000))
  with self.demo.db() as d:
   self.assertEqual(tuple(self.demo.chat.count(d)),(1,2000))
   row=d.execute("SELECT * FROM judge_voice_admissions").fetchone()
   self.assertNotIn("transcript",row.keys());self.assertNotIn("audio",row.keys());self.assertNotIn("Private fixture spoken text",str(dict(row)))
  for i in range(VOICE_MAX_SESSION_ADMISSIONS-1):self.demo.voice.transcribe(self.a,str(i)*32,wav())
  with self.assertRaises(ChatRejected):self.demo.voice.transcribe(self.a,"f"*32,wav())
  self.assertEqual(len(self.calls),VOICE_MAX_SESSION_ADMISSIONS);self.assertEqual(self.demo.state(self.b)["recorded_voice_receipts"],[])
 def test_invalid_audio_no_reservation(self):
  for b in (b"x",wav(channels=2),wav(rate=24000)):
   with self.assertRaises(ChatRejected):self.demo.voice.transcribe(self.a,"a"*32,b)
  with self.demo.db() as d:self.assertEqual(tuple(self.demo.chat.count(d)),(0,0))
 def test_shared_budget_admission_concurrency(self):
  gate=threading.Barrier(2);results=[]
  def chat():
   gate.wait()
   try:self.demo.chat.admit(self.a,"a"*32,"chat",False);results.append("chat")
   except ChatRejected as e:results.append(e.status)
  def voice():
   gate.wait()
   try:self.demo.voice.transcribe(self.b,"b"*32,wav());results.append("voice")
   except ChatRejected as e:results.append(e.status)
  with patch("judge_muse.CAP",RESERVE):
   ts=[threading.Thread(target=chat),threading.Thread(target=voice)]
   for t in ts:t.start()
   for t in ts:t.join()
   self.assertEqual(len(results),2);self.assertIn(429,results)
   with self.demo.db() as d:self.assertEqual(self.demo.chat.count(d)[0],1);self.assertLessEqual(self.demo.chat.count(d)[1],RESERVE)
 def test_shared_build_and_voice_budget(self):
  self.demo.voice.transcribe(self.a,"a"*32,wav())
  with patch("judge_muse.CAP",RESERVE+1000):
   with self.assertRaises(ChatRejected):self.demo.submit(self.a,"build")
  with self.demo.db() as d:self.assertEqual(tuple(self.demo.chat.count(d)),(1,2000));self.assertFalse(d.execute("SELECT 1 FROM runs WHERE kind='build'").fetchone())
 def test_uncertain_and_restart_no_replay(self):
  self.demo.voice.adapter=lambda *a,**k:(_ for _ in ()).throw(TimeoutError("private"))
  with self.assertRaises(ChatRejected):self.demo.voice.transcribe(self.a,"a"*32,wav())
  self.assertEqual(self.demo.state(self.a)["recorded_voice_receipts"][0]["state"],"uncertain")
  with self.demo.db() as d:
   d.execute("INSERT INTO judge_voice_admissions(session,request_id,fingerprint,frames,state,reserve,created) VALUES(?,?,?,?,?,?,0)",(self.b,"b"*32,"hash",16000,"pending",2000))
  reopened=Demo(self.path,chat_model=self.demo.chat.model,voice_model=lambda *a,**k:None)
  self.assertEqual(reopened.state(self.b)["recorded_voice_receipts"][0]["state"],"uncertain")
  with reopened.db() as d:self.assertEqual(tuple(reopened.chat.count(d)),(2,4000))
 def test_safe_diagnostic_no_replay_or_private_leak(self):
  self.demo.voice.adapter=lambda *a,**k:(_ for _ in ()).throw(VoiceUncertain("private body/key/transcript","response-correlation"))
  with self.assertRaises(ChatRejected):self.demo.voice.transcribe(self.a,"a"*32,wav())
  row=self.demo.state(self.a)["recorded_voice_receipts"][0]
  self.assertEqual(row["diagnostic"],"response-correlation")
  self.assertNotIn("private body",json.dumps(row))
  with self.demo.db() as d:self.assertEqual(tuple(self.demo.chat.count(d)),(1,2000))
  with self.assertRaises(ChatRejected):self.demo.voice.transcribe(self.a,"a"*32,wav())
  self.assertEqual(self.demo.state(self.a)["recorded_voice_receipts"][0]["state"],"uncertain")
 def test_http_explicit_consent_and_private_scope(self):
  srv=server(self.demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base="http://127.0.0.1:"+str(srv.server_port)
  def req(path,body=None,consent=None,sid=None):
   headers={}
   if sid:headers["Cookie"]="phantom_demo="+sid
   if body is not None:headers.update({"Content-Type":"audio/wav","Origin":base,"X-Phantom-Voice-Request":"a"*32})
   if consent is not None:headers["X-Phantom-Voice-Consent"]=consent
   r=urllib.request.Request(base+path,headers=headers,data=body)
   try:
    with urllib.request.urlopen(r) as response:return response.status,json.loads(response.read())
   except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
  try:
   self.assertEqual(req("/api/voice",wav(),"yes")[0],401)
   self.assertEqual(req("/api/voice",wav(),"no",self.a)[0],400)
   self.assertEqual(self.calls,[])
   status,r=req("/api/voice",wav(),"yes",self.a);self.assertEqual(status,200);self.assertIn("Private fixture",r["transcript"])
   self.assertEqual(req("/api/voice",wav(),"yes",self.a)[0],409)
   self.assertEqual(len(self.calls),1)
   status,r=req("/api/state",sid=self.a);self.assertNotIn("Private fixture",json.dumps(r))
   self.assertEqual(req("/api/state",sid=self.b)[1]["recorded_voice_receipts"],[])
  finally:srv.shutdown();srv.server_close()
if __name__=="__main__":unittest.main()

class ExpandedVoiceTests(unittest.TestCase):
 def test_opt_in_does_not_change_global_cost_or_admissions(self):
  with tempfile.TemporaryDirectory() as tmp:
   def voice(audio,*,reserved_micro_usd):
    n=clip_frames(audio);return validate_voice(payload(transcript="Fixture",audioDurationMs=(n*1000+15999)//16000),n)
   path=Path(tmp)/'db';demo=Demo(path,chat_model=lambda m:validate_response(raw()),voice_model=voice,voice_session_cap=8);sid=demo.session()
   self.assertEqual(demo.state(sid)['recorded_voice_remaining'],8)
   for j in range(8):demo.voice.transcribe(sid,format(j,'032x'),wav())
   with self.assertRaises(ChatRejected):demo.voice.transcribe(sid,'f'*32,wav())
   with demo.db() as d:self.assertEqual(demo.chat.count(d),(8,16000))
   other=demo.session()
   with patch('judge_muse.MAX_ADMISSIONS',8):
    with self.assertRaises(ChatRejected):demo.voice.transcribe(other,'a'*32,wav())
   with patch('judge_muse.CAP',17999):
    with self.assertRaises(ChatRejected):demo.voice.transcribe(other,'b'*32,wav())
   restored=Demo(path,chat_model=lambda m:validate_response(raw()),voice_model=voice)
   self.assertEqual(restored.state(sid)['recorded_voice_remaining'],0)
   self.assertEqual(restored.state(other)['recorded_voice_remaining'],2)
