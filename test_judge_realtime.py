"""Actual loopback WebSocket through existing HTTP server and a synthetic upstream."""
import base64,json,tempfile,threading,time,unittest
from pathlib import Path
from websockets.sync.client import connect
from websockets.sync.server import serve as ws_serve
from judge import Demo,server
from judge_muse import ChatRejected
from judge_realtime import *
from judge_threads import create_thread,history_scope
class RealtimeTests(unittest.TestCase):
 def test_policy_and_fixed_handshake(self):
  self.assertEqual(policy_reserve(45),20000);self.assertEqual(policy_reserve(120),45000)
  h=handshake("fixture-key","guest",[]);self.assertEqual(h["model"],MODEL);self.assertEqual(h["session"]["audio"]["input"]["format"]["rate"],24000)
  self.assertEqual(h["session"]["delegation"],{"type":"CLIENT"});self.assertNotIn("tools",str(h))
  with self.assertRaises(ValueError):policy_reserve(181)
 def test_actual_stream_interrupt_and_saved_thread(self):
  received=[];upstream_closed=threading.Event()
  def event(ws,kind,**fields):ws.send(provider_event(kind,**fields))
  def upstream(ws):
   try:
    h=json.loads(ws.recv(timeout=4));self.assertEqual(h["model"],MODEL)
    event(ws,"session.created")
    a=json.loads(ws.recv(timeout=4));received.append(a)
    self.assertEqual(len(base64.b64decode(a["message"]["audio"])),FRAME_BYTES)
    event(ws,"input_audio_buffer.speech_started");event(ws,"conversation.item.input_audio_transcription.delta",delta="Research ")
    event(ws,"conversation.item.input_audio_transcription.completed",transcript="Research trees")
    event(ws,"response.created");event(ws,"response.output_audio.delta",delta=base64.b64encode(bytes(480)).decode())
    event(ws,"response.output_audio_transcript.done",transcript="I can help with that.")
    event(ws,"response.done",status="completed")
    event(ws,"input_audio_buffer.speech_started");event(ws,"response.output_audio.delta",delta=base64.b64encode(bytes(480)).decode()) # must drop
    event(ws,"conversation.item.input_audio_transcription.completed",transcript="Make a static website for a bookstore")
    event(ws,"conversation.delegation.created",delegation_id="dlg-fixture")
    received.append(json.loads(ws.recv(timeout=4)));received.append(json.loads(ws.recv(timeout=4)))
    try:ws.recv(timeout=3)
    except Exception:pass
   finally:upstream_closed.set()
  with ws_serve(upstream,"127.0.0.1",0,ping_interval=None) as u:
   thread=threading.Thread(target=u.serve_forever,daemon=True);thread.start()
   port=u.socket.getsockname()[1]
   class Adapter:
    def connect(self,sid,history,timeout):
     ws=connect("ws://127.0.0.1:"+str(port),proxy=None,open_timeout=2,ping_interval=None)
     ws.send(json.dumps(handshake("fixture-key",sid,history)));return ws
   with tempfile.TemporaryDirectory() as tmp:
    d=Demo(Path(tmp)/"db",realtime_adapter=Adapter());sid=d.session();other=d.session()
    with d.db() as db:tid=create_thread(db,sid)
    srv=server(d,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
    origin="http://127.0.0.1:"+str(srv.server_port);url=origin.replace("http:","ws:")+"/api/realtime"
    try:
     with connect(url,origin=origin,additional_headers={"Cookie":"phantom_demo="+sid},proxy=None,ping_interval=None) as ws:
      ws.send(json.dumps({"type":"start","consent":True,"thread_id":tid,"history":False,"history_scope":None}))
      self.assertEqual(json.loads(ws.recv(timeout=5))["type"],"ready")
      ws.send(json.dumps({"type":"audio","pcm":base64.b64encode(bytes(FRAME_BYTES)).decode()}))
      events=[]
      while True:
       e=json.loads(ws.recv(timeout=5));events.append(e)
       if e["type"]=="proposal":break
      self.assertTrue(any(e["type"]=="user_partial" for e in events));self.assertEqual(sum(e["type"]=="audio" for e in events),1)
      self.assertEqual(events[-1]["text"],"Make a static website for a bookstore")
      ws.send(json.dumps({"type":"stop"}))
     self.assertTrue(upstream_closed.wait(5))
     state=d.state(sid);self.assertEqual(state["runs"],{});self.assertEqual(state["chat_turns"][0]["thread_id"],tid);self.assertEqual(state["chat_turns"][0]["answer"],"I can help with that.")
     self.assertEqual(d.state(other)["chat_turns"],[])
     with d.db() as db:
      self.assertEqual(d.chat.count(db),(1,20000));self.assertEqual(d.chat.retained_history(db,sid,tid),[("Research trees","I can help with that.")]);self.assertEqual(d.chat.retained_history(db,other,"main"),[])
     self.assertEqual(received[1]["message"]["item"]["role"],"delegation_output");self.assertEqual(received[2]["type"],"response.create")
     with self.assertRaises(ChatRejected):d.realtime.admit(sid,tid,False,None)
    finally:srv.shutdown();srv.server_close()
if __name__=="__main__":unittest.main()
