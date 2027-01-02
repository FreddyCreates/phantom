"""Real local WSS/TLS proxy → exact public-origin judge → synthetic provider.
No provider, public DNS, credentials, external network or deployment.
"""
import asyncio, base64, hashlib, http.client, io, json, socket, ssl, subprocess, tempfile, threading, time, unittest, zipfile
from pathlib import Path
from websockets.sync.client import connect
from websockets.sync.server import serve as ws_serve
from websockets.exceptions import InvalidStatus
from judge import Demo, server
from judge_realtime import FRAME_BYTES,provider_event
from judge_threads import create_thread
from judge_muse import validate_response
from test_judge_muse import raw
from test_judge_described_build import AST
from project_artifact import canonical
ORIGIN='https://voice.example.test'; HOST='voice.example.test'; BRIEF='Build a static website for a fictional garden studio with landscape concepts.'
class PublicRealtime(unittest.TestCase):
 def test_tls_proxy_replay_scope_and_reviewed_work(self):
  received=[];provider_open=threading.Event();provider_closed=threading.Event();provider_calls=[];build_started=threading.Event();build_release=threading.Event();work_context=[]
  def upstream(ws):
   try:
    received.append(json.loads(ws.recv(timeout=4)));provider_open.set();ws.send(provider_event('session.created'))
    frame=json.loads(ws.recv(timeout=4));self.assertEqual(len(base64.b64decode(frame['message']['audio'])),FRAME_BYTES)
    ws.send(provider_event('input_audio_buffer.speech_started'))
    ws.send(provider_event('conversation.item.input_audio_transcription.completed',transcript='Hello Phantom'))
    ws.send(provider_event('response.created'));ws.send(provider_event('response.output_audio.delta',delta=base64.b64encode(bytes(480)).decode()))
    ws.send(provider_event('response.output_audio_transcript.done',transcript='Hello!'));ws.send(provider_event('response.done',status='completed'))
    ws.send(provider_event('input_audio_buffer.speech_started'));ws.send(provider_event('response.output_audio.delta',delta=base64.b64encode(bytes(480)).decode()))
    ws.send(provider_event('conversation.item.input_audio_transcription.completed',transcript=BRIEF));ws.send(provider_event('conversation.delegation.created',delegation_id='fixture'))
    received.append(json.loads(ws.recv(timeout=4)));received.append(json.loads(ws.recv(timeout=4)))
    try:
     while True:
      incoming=json.loads(ws.recv(timeout=8));message=incoming['message']
      if incoming['type']=='conversation.item.create' and message['item']['role']=='developer':work_context.append(message['item']['content'][0]['text'])
      elif incoming['type']=='input_audio_buffer.append':
       ws.send(provider_event('input_audio_buffer.speech_started'));ws.send(provider_event('conversation.item.input_audio_transcription.completed',transcript='Can we keep talking?'))
       ws.send(provider_event('response.created'));ws.send(provider_event('response.output_audio.delta',delta=base64.b64encode(bytes(480)).decode()))
       ws.send(provider_event('response.output_audio_transcript.done',transcript='Yes, keep talking.'));ws.send(provider_event('response.done',status='completed'))
    except Exception:pass
   finally:provider_closed.set()
  with tempfile.TemporaryDirectory() as tmp,ws_serve(upstream,'127.0.0.1',0,ping_interval=None) as provider:
   threading.Thread(target=provider.serve_forever,daemon=True).start();pp=provider.socket.getsockname()[1]
   class Adapter:
    def connect(self,sid,history,timeout):
     from judge_realtime import handshake
     provider_calls.append(sid);ws=connect(f'ws://127.0.0.1:{pp}',proxy=None,open_timeout=2,ping_interval=None);ws.send(json.dumps(handshake('fixture-not-real',sid,history)));return ws
   root=Path(tmp);cert=root/'cert.pem';key=root/'key.pem'
   subprocess.run(['openssl','req','-x509','-nodes','-newkey','rsa:2048','-days','1','-subj','/CN='+HOST,'-addext','subjectAltName=DNS:'+HOST,'-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);client=ssl.create_default_context(cafile=str(cert))
   builds=[]
   def model(messages):
    builds.append(messages);build_started.set();build_release.wait(8);return validate_response(raw(canonical(AST)))
   demo=Demo(root/'judge.db',chat_model=model,realtime_adapter=Adapter(),fair_shares=4)
   self.assertEqual(demo.chat.chat_reserve,62210);a,b=demo.session(),demo.session()
   with demo.db() as d:tid=create_thread(d,a)
   # A public relay never comes on merely because an adapter has been configured.
   with self.assertRaises(ValueError):server(demo,0,secure=True,public_origin=ORIGIN)
   with self.assertRaises(ValueError):server(demo,0,secure=True,public_origin=ORIGIN,reviewed_realtime_origin='https://wrong.example.test')
   app=server(demo,0,secure=True,public_origin=ORIGIN,reviewed_realtime_origin=ORIGIN)
   threading.Thread(target=app.serve_forever,daemon=True).start()
   # Use asyncio TLS protocol rather than simultaneous SSLSocket read/write
   # threads; concurrent SSL calls can produce flaky premature EOFs.
   loop=asyncio.new_event_loop();proxy_ready=threading.Event();proxy_state={}
   async def relay(front_r,front_w):
    back_w=None
    try:
     back_r,back_w=await asyncio.open_connection('127.0.0.1',app.server_port)
     async def pump(src,dst):
      while True:
       chunk=await src.read(65536)
       if not chunk:return
       dst.write(chunk);await dst.drain()
     tasks=[asyncio.create_task(pump(front_r,back_w)),asyncio.create_task(pump(back_r,front_w))]
     await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
     for task in tasks:task.cancel()
     await asyncio.gather(*tasks,return_exceptions=True)
    finally:
     if back_w:back_w.close()
     front_w.close()
     for writer in (front_w,back_w):
      if writer:
       try:await asyncio.wait_for(writer.wait_closed(),1)
       except Exception:pass
   def proxy_main():
    asyncio.set_event_loop(loop)
    proxy=loop.run_until_complete(asyncio.start_server(relay,'127.0.0.1',0,ssl=tls,ssl_handshake_timeout=8,ssl_shutdown_timeout=2));proxy_state['server']=proxy;proxy_state['port']=proxy.sockets[0].getsockname()[1];proxy_ready.set();loop.run_forever()
    proxy.close();loop.run_until_complete(proxy.wait_closed());pending=asyncio.all_tasks(loop)
    for task in pending:task.cancel()
    loop.run_until_complete(asyncio.gather(*pending,return_exceptions=True));loop.close()
   proxy_thread=threading.Thread(target=proxy_main,daemon=True);proxy_thread.start();self.assertTrue(proxy_ready.wait(3));port=proxy_state['port']
   def request(path,body=None,sid=a,origin=ORIGIN):
    data=json.dumps(body).encode() if body is not None else b'';method='POST' if body is not None else 'GET';headers=[f'{method} {path} HTTP/1.1',f'Host: {HOST}',f'Origin: {origin}',f'Cookie: phantom_demo={sid}','Sec-Fetch-Site: same-origin','Connection: close']
    if body is not None:headers.extend(['Content-Type: application/json',f'Content-Length: {len(data)}'])
    with client.wrap_socket(socket.create_connection(('127.0.0.1',port),timeout=10),server_hostname=HOST) as sock:
     sock.sendall(('\r\n'.join(headers)+'\r\n\r\n').encode()+data);r=http.client.HTTPResponse(sock);r.begin();return r.status,dict(r.getheaders()),r.read()
   def ws(sid=a,origin=ORIGIN):return connect('wss://'+HOST+'/api/realtime',sock=socket.create_connection(('127.0.0.1',port),timeout=10),ssl=client,server_hostname=HOST,origin=origin,additional_headers={'Cookie':'phantom_demo='+sid},compression=None,proxy=None,ping_interval=None,close_timeout=2,open_timeout=8)
   consent={'consent':True,'thread_id':tid,'history':False,'history_scope':None}
   def start(conn,ticket,thread=tid):conn.send(json.dumps({'type':'start',**consent,'thread_id':thread,'ticket':ticket}))
   try:
    status,headers,_=request('/');self.assertEqual(status,200);self.assertIn('wss://'+HOST,headers['Content-Security-Policy'])
    self.assertEqual(request('/api/realtime-ticket',consent,origin='https://other.example.test')[0],403)
    self.assertEqual(request('/api/realtime-ticket',consent,sid=b)[0],404)
    self.assertFalse(provider_calls)
    status,_,old_body=request('/api/realtime-ticket',consent);self.assertEqual(status,200);old_ticket=json.loads(old_body)['ticket']
    # A fresh gesture replaces an unconsumed ticket; expired grants cannot admit.
    with demo.db() as d:d.execute('UPDATE judge_realtime_tickets SET expires=0 WHERE session=?',(a,))
    with ws(a) as expired:
     start(expired,old_ticket);self.assertEqual(json.loads(expired.recv(timeout=4))['type'],'error')
    self.assertFalse(provider_calls)
    status,_,body=request('/api/realtime-ticket',consent);self.assertEqual(status,200);ticket=json.loads(body)['ticket']
    # Ticket is one-use scoped to both guest and exact chat, and never persisted raw.
    with demo.db() as d:
     row=d.execute('SELECT digest FROM judge_realtime_tickets WHERE session=?',(a,)).fetchone();self.assertEqual(row[0],hashlib.sha256(ticket.encode()).hexdigest())
    with self.assertRaises(InvalidStatus) as bad:
     ws(origin='https://other.example.test')
    self.assertEqual(bad.exception.response.status_code,403)
    with ws(b) as other:
     start(other,ticket,'main');self.assertEqual(json.loads(other.recv(timeout=4))['type'],'error')
    with ws(a) as conn:
     start(conn,ticket,'main');self.assertEqual(json.loads(conn.recv(timeout=4))['type'],'error')
    self.assertFalse(provider_calls)
    with ws(a) as conn:
     start(conn,ticket);self.assertEqual(json.loads(conn.recv(timeout=4))['type'],'ready');self.assertTrue(provider_open.wait(2))
     # Simultaneous work or replay cannot open another paid workload.
     self.assertEqual(request('/api/build',{'description':BRIEF,'consent':True,'thread_id':tid})[0],409)
     self.assertEqual(request('/api/chat',{'request_id':'a'*32,'text':'A separate chat call','consent':True,'include_history':False,'thread_id':tid})[0],409)
     with ws(a) as replay:
      start(replay,ticket);self.assertEqual(json.loads(replay.recv(timeout=4))['type'],'error')
     self.assertEqual(len(provider_calls),1)
     conn.send(json.dumps({'type':'audio','pcm':base64.b64encode(bytes(FRAME_BYTES)).decode()}));events=[]
     while True:
      e=json.loads(conn.recv(timeout=4));events.append(e)
      if e['type']=='proposal':break
     self.assertEqual(events[-1]['text'],BRIEF);self.assertEqual(sum(e['type']=='audio' for e in events),1);self.assertTrue(any(e['type']=='interrupt' for e in events))
     self.assertEqual(demo.state(a)['runs'],{}) # speech never executes a tool
     review={'kind':'build','brief':BRIEF,'consent':True,'thread_id':tid}
     self.assertEqual(request('/api/voice-work',dict(review,thread_id='main'))[0],409)
     self.assertEqual(request('/api/voice-work',dict(review,consent=False))[0],400)
     self.assertEqual(request('/api/voice-work',review)[0],202);self.assertTrue(build_started.wait(4))
     self.assertEqual(request('/api/voice-work',review)[0],202) # exact replay, no duplicate
     self.assertEqual(request('/api/voice-work',dict(review,brief='A different project'))[0],409)
     self.assertEqual(request('/api/voice-work',dict(review,kind='research',brief='Urban trees'))[0],409)
     self.assertEqual(request('/api/research',{'topic':'Urban trees','consent':True,'thread_id':tid})[0],409)
     conn.send(json.dumps({'type':'audio','pcm':base64.b64encode(bytes(FRAME_BYTES)).decode()}));continued=[]
     while True:
      e=json.loads(conn.recv(timeout=5));continued.append(e)
      if e['type']=='saved':break
     self.assertTrue(any(e['type']=='assistant_final' and e['text']=='Yes, keep talking.' for e in continued));self.assertEqual(demo.state(a)['runs']['build']['state'],'running');self.assertFalse(provider_closed.is_set())
     while not any(e['type']=='work' and e['work']['state']=='running' for e in continued):continued.append(json.loads(conn.recv(timeout=5)))
     for _ in range(100):
      if any('running' in x for x in work_context):break
      time.sleep(.01)
     self.assertTrue(any('running' in x for x in work_context))
     build_release.set()
     while True:
      e=json.loads(conn.recv(timeout=5))
      if e['type']=='work' and e['work']['state']=='complete':break
     self.assertFalse(provider_closed.is_set());run=demo.state(a)['runs']['build'];self.assertEqual(run['state'],'complete');self.assertEqual(builds[0][1]['content'],BRIEF);self.assertEqual(len(builds),1)
     self.assertTrue(any('running' in x or 'queued' in x for x in work_context))
     conn.send(json.dumps({'type':'stop'}))
    self.assertTrue(provider_closed.wait(5))
    status,_,zipped=request('/api/build.zip');self.assertEqual(status,200)
    with zipfile.ZipFile(io.BytesIO(zipped)) as archive:self.assertIn('index.html',archive.namelist());self.assertIn(b'Garden Studio',archive.read('index.html'))
    status,_,_=request('/api/build.zip',sid=b);self.assertEqual(status,404)
    reopened=json.loads(request('/api/state')[2]);self.assertEqual(reopened['chat_turns'][0]['thread_id'],tid);self.assertEqual(reopened['chat_turns'][0]['answer'],'Hello!');self.assertEqual(reopened['runs']['build']['state'],'complete')
    with demo.db() as d:self.assertEqual(demo.chat.count(d),(2,20000+2521));self.assertEqual(d.execute('SELECT count(*) FROM judge_realtime_tickets').fetchone()[0],0);self.assertEqual(d.execute('SELECT count(*) FROM judge_realtime_work').fetchone()[0],1)
   finally:build_release.set();loop.call_soon_threadsafe(loop.stop);proxy_thread.join(4);app.shutdown();app.server_close()
if __name__=='__main__':unittest.main()
