"""Optional same-origin realtime speech relay. Default off; no client key or tools."""
import base64, binascii, hashlib, json, logging, re, secrets, socket, threading, time
from judge_threads import require_thread, history_scope
MODEL="muse-realtime-voice-1.0"
URL="wss://api.meta.ai/v1/voice/realtime"
RATE=24000
FRAME_BYTES=1920
MAX_TEXT=5500
DEFAULT_SECONDS=45
MAX_POLICY_SECONDS=180
MIN_POLICY_SECONDS=30
TICKET_TTL=25
MAX_TURNS=240
def policy_reserve(seconds):
    if type(seconds) is not int or not MIN_POLICY_SECONDS<=seconds<=MAX_POLICY_SECONDS:raise ValueError("Review a voice session duration policy (30–180 seconds).")
    # $0.02/min billed by second; reserve an extra 15s transport-close margin.
    return ((seconds+15)*20000+59)//60
def install(d):
    d.executescript("""CREATE TABLE IF NOT EXISTS judge_realtime_admissions(
       session TEXT NOT NULL,id TEXT NOT NULL,thread_id TEXT NOT NULL,state TEXT NOT NULL,reserve INTEGER NOT NULL CHECK(reserve>0),seconds INTEGER NOT NULL,created INTEGER NOT NULL,
       PRIMARY KEY(session,id),FOREIGN KEY(session) REFERENCES sessions(id));
       CREATE TABLE IF NOT EXISTS judge_realtime_tickets(
       session TEXT PRIMARY KEY REFERENCES sessions(id),digest TEXT NOT NULL,thread_id TEXT NOT NULL,history INTEGER NOT NULL,history_scope TEXT,expires INTEGER NOT NULL);
       CREATE TABLE IF NOT EXISTS judge_realtime_work(
       session TEXT PRIMARY KEY REFERENCES sessions(id),admission_id TEXT NOT NULL,thread_id TEXT NOT NULL,kind TEXT NOT NULL CHECK(kind IN ('build','research')),fingerprint TEXT NOT NULL,cancel_requested INTEGER NOT NULL DEFAULT 0 CHECK(cancel_requested IN (0,1)),
       FOREIGN KEY(session,admission_id) REFERENCES judge_realtime_admissions(session,id));
       CREATE TABLE IF NOT EXISTS judge_realtime_turns(
       session TEXT NOT NULL,request_id TEXT NOT NULL,thread_id TEXT NOT NULL,admission_id TEXT NOT NULL,prompt TEXT NOT NULL,answer TEXT NOT NULL,
       PRIMARY KEY(session,request_id),FOREIGN KEY(session,admission_id) REFERENCES judge_realtime_admissions(session,id));
       """)
    d.execute("DELETE FROM judge_realtime_tickets")
    d.execute("UPDATE judge_realtime_admissions SET state='uncertain' WHERE state='running'")
def text(value,maximum=MAX_TEXT):
    return isinstance(value,str) and bool(value.strip()) and len(value.encode("utf-8"))<=maximum and not any(ord(c)<32 and c not in "\n\t" for c in value)
def exact_json(raw):
    if not isinstance(raw,str) or len(raw.encode("utf-8"))>100000:raise ValueError("Invalid frame.")
    def unique(items):
        result=dict(items)
        if len(result)!=len(items):raise ValueError("Duplicate frame field.")
        return result
    obj=json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Invalid number.")))
    if not isinstance(obj,dict):raise ValueError("Invalid event.")
    return obj
def provider_event(kind,**fields):
    return json.dumps({"event_id":"evt_"+secrets.token_hex(16),"type":kind,"message":{"type":kind,**fields}},separators=(",",":"))
def handshake(key,sid,history):
    return {"model":MODEL,"authorization":{"access_token":key},"session":{
        "instructions":"You are Phantom, a personal work assistant. Converse naturally in the user's language. Be accurate and direct. Do not claim to have searched, created files, paid, sent messages or performed external actions. For requests for current evidence or static projects, delegate to the reviewed work composer; approval and execution are separate. Do not invent current facts or sources.",
        "audio":{"input":{"format":{"type":"audio/pcm","rate":RATE},"turn_detection":{"create_response":True,"vad_settings":{"type":"native_vad","endpointing_delay_ms":800}}},"output":{"format":{"type":"audio/pcm","rate":RATE}}},
        "delegation":{"type":"CLIENT"},
        "delegation_instructions":"## Delegated Backend Capabilities\n\n- Reviewed public scholarly research topic.\n- Reviewed static project brief.\nOnly prepare a reviewable request; no tool runs until the user explicitly submits it. Never claim completed work.",
        "preseeded_history":history,"safety_identifier":hashlib.sha256(("phantom-guest:"+sid).encode()).hexdigest()}}
class RealtimeAdapter:
    def __init__(self,key):
        if not isinstance(key,str) or not key.strip() or any(c in key for c in "\r\n"):raise ValueError("Server realtime credential unavailable.")
        self._key=key
    def connect(self,sid,history,timeout):
        from websockets.sync.client import connect
        # Fixed hostname, no proxy, compression, or redirect configuration.
        logger=logging.getLogger("phantom.realtime.provider");logger.setLevel(logging.CRITICAL);logger.propagate=False
        ws=connect(URL,logger=logger,proxy=None,compression=None,open_timeout=min(5,timeout),close_timeout=1,max_size=100000,max_queue=8,ping_interval=None)
        try:ws.send(json.dumps(handshake(self._key,sid,history),separators=(",",":")));return ws
        except BaseException:ws.close();raise
def running_session(d,sid):
    return d.execute("SELECT id,thread_id FROM judge_realtime_admissions WHERE session=? AND state='running'",(sid,)).fetchone()
def work_record(d,sid):
    return d.execute("SELECT admission_id,thread_id,kind,fingerprint,cancel_requested FROM judge_realtime_work WHERE session=?",(sid,)).fetchone()
def work_fingerprint(kind,brief,multipage):
    return hashlib.sha256(json.dumps([kind,brief,multipage],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
def work_cancelled(d,sid,kind):
    row=work_record(d,sid)
    return bool(row and row["kind"]==kind and row["cancel_requested"])
def work_status(d,sid,admission=None):
    row=work_record(d,sid)
    if not row or admission is not None and row["admission_id"]!=admission:return None
    run=d.execute("SELECT state FROM runs WHERE session=? AND kind=?",(sid,row["kind"])).fetchone()
    if not run:return None
    return {"thread_id":row["thread_id"],"kind":row["kind"],"state":run["state"],"cancel_requested":bool(row["cancel_requested"])}
def cancel_work(d,sid,thread,kind):
    from judge_muse import ChatRejected
    require_thread(d,sid,thread)
    row=work_record(d,sid)
    if not row or row["thread_id"]!=thread or row["kind"]!=kind:raise ChatRejected("Reviewed voice work unavailable.",404)
    status=work_status(d,sid)
    if status["state"] not in ("pending","running"):return status
    d.execute("UPDATE judge_realtime_work SET cancel_requested=1 WHERE session=?",(sid,))
    # A queued job can be fenced before provider dispatch. A running request
    # retains its active ledger slot/reserve until actual completion or failure.
    changed=d.execute("UPDATE runs SET state='interrupted',result=? WHERE session=? AND kind=? AND state='pending'",(json.dumps({"message":"Work stopped before dispatch. No replay."}),sid,kind)).rowcount
    if changed and kind=="build":d.execute("UPDATE judge_chat_turns SET state='uncertain',error='Work stopped before dispatch; not replayed.' WHERE session=? AND kind='build' AND state='pending'",(sid,))
    return work_status(d,sid)
def work_notice(status):
    name="Static project" if status["kind"]=="build" else "Scholarly research"
    state=status["state"]
    if state in ("pending","running") and status["cancel_requested"]:return name+" stop requested. An already dispatched service may still finish; no new artifact will be published."
    if state=="complete":return name+" completed; the actual saved artifact is available in this conversation's Workspace."
    if state in ("interrupted","unavailable"):return name+" did not complete; no new artifact is available."
    return name+" is "+("queued" if state=="pending" else "running")+" in the existing Workspace."
class Ledger:
    def __init__(self,demo,adapter=None,seconds=DEFAULT_SECONDS):
        self.demo=demo;self.adapter=adapter;self.seconds=seconds;self.reserve=policy_reserve(seconds)
    def availability(self,d,sid=None):
        available=bool(self.adapter) and (not sid or not d.execute("SELECT 1 FROM judge_realtime_admissions WHERE session=?",(sid,)).fetchone()) and not d.execute("SELECT 1 FROM judge_realtime_admissions WHERE state='running'").fetchone() and self.demo.chat.model_available(d,sid,self.reserve)
        return {"realtime_enabled":bool(self.adapter),"realtime_available":bool(available),"realtime_policy_seconds":self.seconds}
    def issue_ticket(self,sid,body):
        from judge_muse import ChatRejected
        if not self.adapter:raise ChatRejected("Live voice is not configured.",503)
        if not isinstance(body,dict) or set(body)!={"consent","thread_id","history","history_scope"} or body["consent"] is not True or type(body["history"]) is not bool:raise ChatRejected("Explicit live microphone consent required.",400)
        thread,history,marker=body["thread_id"],body["history"],body["history_scope"]
        with self.demo.db() as d:
            d.execute("BEGIN IMMEDIATE");require_thread(d,sid,thread)
            if (history and marker!=history_scope(sid,thread)) or (not history and marker is not None):raise ChatRejected("Review history for this conversation.",403)
            if not self.availability(d,sid)["realtime_available"]:raise ChatRejected("Live voice capacity unavailable.",429)
            token=secrets.token_hex(32);digest=hashlib.sha256(token.encode()).hexdigest()
            d.execute("INSERT OR REPLACE INTO judge_realtime_tickets VALUES(?,?,?,?,?,?)",(sid,digest,thread,int(history),marker,int(time.time())+TICKET_TTL))
        return {"ticket":token,"expires_in":TICKET_TTL}
    def consume_ticket(self,sid,thread,history,marker,token):
        from judge_muse import ChatRejected
        if not isinstance(token,str) or not re.fullmatch(r"[a-f0-9]{64}",token):raise ChatRejected("Live voice ticket unavailable.",403)
        digest=hashlib.sha256(token.encode()).hexdigest()
        with self.demo.db() as d:
            d.execute("BEGIN IMMEDIATE");require_thread(d,sid,thread)
            used=d.execute("DELETE FROM judge_realtime_tickets WHERE session=? AND digest=? AND thread_id=? AND history=? AND history_scope IS ? AND expires>?",(sid,digest,thread,int(history),marker,int(time.time())))
            if used.rowcount!=1:raise ChatRejected("Live voice ticket expired or already used.",403)
    def admit(self,sid,thread,history,marker):
        from judge_muse import ChatRejected
        if not self.adapter:raise ChatRejected("Live voice is not configured.",503)
        with self.demo.db() as d:
            d.execute("BEGIN IMMEDIATE");require_thread(d,sid,thread)
            if history and marker!=history_scope(sid,thread):raise ChatRejected("Review history for this conversation.",403)
            if d.execute("SELECT 1 FROM judge_realtime_admissions WHERE session=?",(sid,)).fetchone():raise ChatRejected("Live voice review allowance reached.",429)
            if d.execute("SELECT 1 FROM judge_realtime_admissions WHERE state='running'").fetchone():raise ChatRejected("Live voice busy.",429)
            if d.execute("SELECT 1 FROM runs WHERE session=? AND state IN ('pending','running')",(sid,)).fetchone():raise ChatRejected("Existing work is already running. Start voice after completion.",409)
            self.demo.chat.require_admission(d,sid,self.reserve)
            ident=secrets.token_hex(16)
            d.execute("INSERT INTO judge_realtime_admissions VALUES(?,?,?,'running',?,?,?)",(sid,ident,thread,self.reserve,self.seconds,int(time.time())))
            history_data=[]
            if history:
                pairs=self.demo.chat.retained_history(d,sid,thread)
                remaining=2400
                for prompt,answer in reversed(pairs):
                    n=len(prompt.encode())+len(answer.encode())
                    if n>remaining:continue
                    history_data[0:0]=[{"role":"user","text":prompt},{"role":"assistant","text":answer}];remaining-=n
            return ident,history_data
    def save(self,sid,thread,ident,prompt,answer):
        if not text(prompt) or not text(answer):return None
        with self.demo.db() as d:
            d.execute("BEGIN IMMEDIATE")
            row=d.execute("SELECT state,thread_id FROM judge_realtime_admissions WHERE session=? AND id=?",(sid,ident)).fetchone()
            if not row or row["state"]!="running" or row["thread_id"]!=thread:return None
            if d.execute("SELECT count(*) FROM judge_realtime_turns WHERE session=? AND admission_id=?",(sid,ident)).fetchone()[0]>=MAX_TURNS:return None
            request_id=secrets.token_hex(16)
            d.execute("INSERT INTO judge_realtime_turns VALUES(?,?,?,?,?,?)",(sid,request_id,thread,ident,prompt,answer))
            d.execute("INSERT INTO judge_timeline(session,kind,item) VALUES(?,'chat',?)",(sid,request_id))
            return request_id
    def finish(self,sid,ident,ok):
        # The provider bills connected wall time incl. silence; no actual cost
        # receipt is available yet. Keep entire conservative reserve in $5 cap.
        with self.demo.db() as d:d.execute("UPDATE judge_realtime_admissions SET state=? WHERE session=? AND id=? AND state='running'",("closed" if ok else "uncertain",sid,ident))
def state_turns(d,sid):
    return [{"request_id":r["request_id"],"thread_id":r["thread_id"],"prompt":r["prompt"],"answer":r["answer"],"state":"complete","error":None,"receipt":{"provider":"Meta Model API","model":MODEL,"realtime":True,"cost_reported":False}} for r in d.execute("SELECT request_id,thread_id,prompt,answer FROM judge_realtime_turns WHERE session=? ORDER BY rowid",(sid,))]
def audio_frame(value):
    if not isinstance(value,str) or len(value)>2660:raise ValueError("Invalid audio frame.")
    data=base64.b64decode(value,validate=True)
    if len(data)!=FRAME_BYTES:raise ValueError("Expected one 40ms PCM16 audio frame.")
    return data
def stop_socket(ws):
    if ws:
        try:ws.socket.shutdown(socket.SHUT_RDWR)
        except (AttributeError,OSError):pass
def serve(handler,ledger,sid,require_ticket=False):
    """Use installed websockets protocol/connection framing, not hand-written RFC6455."""
    from websockets.server import ServerProtocol
    from websockets.http11 import Request
    from websockets.datastructures import Headers
    from websockets.sync.connection import Connection
    from websockets.exceptions import ConnectionClosed
    from judge_muse import ChatRejected
    protocol=ServerProtocol(origins=[handler.expected_origin()[0]],max_size=100000)
    request=Request(handler.path,Headers(list(handler.headers.raw_items())))
    protocol.receive_data(request.serialize())
    request=protocol.events_received()[0]
    response=protocol.accept(request);protocol.send_response(response)
    # The HTTP handler already parsed headers. No frame is accepted before 101.
    handler.close_connection=True
    for data in protocol.data_to_send():
        if data:handler.connection.sendall(data)
    if response.status_code!=101:return
    handler.connection.settimeout(None)
    with Connection(handler.connection,protocol,ping_interval=None,close_timeout=1,max_queue=8) as device:
        upstream=None;ident=None;timer=None;closed=False
        try:
            start=exact_json(device.recv(timeout=5))
            fields={"type","consent","thread_id","history","history_scope"}|({"ticket"} if require_ticket else set())
            if set(start)!=fields or start["type"]!="start" or start["consent"] is not True or type(start["history"]) is not bool:raise ValueError("Explicit voice consent required.")
            thread=start["thread_id"]
            if require_ticket:ledger.consume_ticket(sid,thread,start["history"],start["history_scope"],start["ticket"])
            ident,history=ledger.admit(sid,thread,start["history"],start["history_scope"])
            began=time.monotonic();deadline=began+ledger.seconds
            # Forced socket shutdown protects against stalled send, not just recv timeouts.
            expired=threading.Event()
            def watchdog():
                expired.set();stop_socket(upstream);stop_socket(device)
            timer=threading.Timer(ledger.seconds,watchdog);timer.daemon=True;timer.start()
            upstream=ledger.adapter.connect(sid,history,max(1,deadline-time.monotonic()))
            first=exact_json(upstream.recv(timeout=min(5,max(.1,deadline-time.monotonic()))))
            if first.get("type")!="session.created" or first.get("message",{}).get("type")!="session.created":raise ValueError("Realtime provider did not admit the session.")
            device.send(json.dumps({"type":"ready","seconds":ledger.seconds}))
            last_work=None;next_work_poll=0
            frames=0;user_partial="";prompt="";answer="";interrupted=True;delegated=set();pending_delegation=None;turns=0;answer_final=False;answer_complete=False
            def send_event(kind,**data):device.send(json.dumps({"type":kind,**data},ensure_ascii=False))
            def propose():
                nonlocal pending_delegation
                if pending_delegation is None or not text(prompt):return
                did=pending_delegation;pending_delegation=None
                send_event("proposal",text=prompt)
                # No backend action. The user can stop voice and submit the exact
                # transcript through the existing composer; speak only this fact.
                upstream.send(provider_event("conversation.item.create",item={"type":"commentary","role":"delegation_output","delegation_id":did,"content":[{"type":"input_text","text":"The spoken request is available as a draft in Phantom. No work has started. Review and submit the draft to use the existing workspace tools. You can keep talking while reviewed work runs."}]}))
                upstream.send(provider_event("response.create"))
            def save_ready():
                nonlocal prompt,answer,turns,answer_final,answer_complete
                if not interrupted and answer_final and answer_complete and text(prompt) and text(answer):
                    rid=ledger.save(sid,thread,ident,prompt,answer)
                    if rid:send_event("saved",request_id=rid);turns+=1
                    prompt="";answer="";answer_final=False;answer_complete=False
            while time.monotonic()<deadline and not expired.is_set():
                if time.monotonic()>=next_work_poll:
                    next_work_poll=time.monotonic()+.5
                    with ledger.demo.db() as d:status=work_status(d,sid,ident)
                    if status and status!=last_work:
                        last_work=status
                        send_event("work",work=status)
                        # Fixed infrastructure status only, never retrieved content or
                        # user text as a developer instruction. No response.create:
                        # conversation and interruption continue on their own terms.
                        upstream.send(provider_event("conversation.item.create",item={"type":"instruction","role":"developer","content":[{"type":"input_text","text":work_notice(status)}]}))
                try:raw=device.recv(timeout=.015)
                except TimeoutError:raw=None
                if raw is not None:
                    e=exact_json(raw);kind=e.get("type")
                    if kind=="stop" and set(e)=={"type"}:closed=True;break
                    if kind=="cancel" and set(e)=={"type"}:
                        interrupted=True;send_event("interrupt");upstream.send(provider_event("response.cancel"))
                    elif kind=="audio" and set(e)=={"type","pcm"}:
                        audio_frame(e["pcm"]);frames+=1
                        if frames>int((time.monotonic()-began+.5)*25) or frames>ledger.seconds*25:raise ValueError("Audio exceeded realtime pace.")
                        upstream.send(provider_event("input_audio_buffer.append",audio=e["pcm"]))
                    else:raise ValueError("Unsupported device event.")
                try:raw=upstream.recv(timeout=.015)
                except TimeoutError:continue
                event=exact_json(raw);kind=event.get("type");msg=event.get("message")
                if not isinstance(msg,dict) or msg.get("type")!=kind:raise ValueError("Invalid provider event.")
                if kind=="input_audio_buffer.speech_started":
                    interrupted=True;user_partial="";prompt="";answer="";pending_delegation=None;answer_final=False;answer_complete=False;send_event("interrupt")
                elif kind=="conversation.item.input_audio_transcription.delta":
                    delta=msg.get("delta")
                    if not isinstance(delta,str) or len((user_partial+delta).encode())>MAX_TEXT:raise ValueError("Transcript bound reached.")
                    user_partial+=delta;send_event("user_partial",text=user_partial)
                elif kind=="conversation.item.input_audio_transcription.completed":
                    if not text(msg.get("transcript")):continue
                    prompt=msg["transcript"];send_event("user_final",text=prompt);propose();save_ready()
                elif kind=="conversation.delegation.created":
                    did=msg.get("delegation_id")
                    if not text(did,128) or did in delegated or len(delegated)>=MAX_TURNS:raise ValueError("Delegation correlation invalid.")
                    delegated.add(did);pending_delegation=did;propose()
                elif kind=="response.created":
                    interrupted=False;answer="";answer_final=False;answer_complete=False;send_event("response")
                elif kind=="response.output_audio.delta" and not interrupted:
                    delta=msg.get("delta")
                    if not isinstance(delta,str) or len(delta)>64000:raise ValueError("Invalid audio response.")
                    pcm=base64.b64decode(delta,validate=True)
                    if not pcm or len(pcm)%2 or len(pcm)>48000:raise ValueError("Invalid PCM response.")
                    send_event("audio",pcm=delta)
                elif kind=="response.output_audio_transcript.delta" and not interrupted:
                    delta=msg.get("delta")
                    if not isinstance(delta,str) or len((answer+delta).encode())>MAX_TEXT:raise ValueError("Response bound reached.")
                    answer+=delta;send_event("assistant_partial",text=answer)
                elif kind=="response.output_audio_transcript.done" and not interrupted:
                    if text(msg.get("transcript")):answer=msg["transcript"];answer_final=True;send_event("assistant_final",text=answer);save_ready()
                elif kind=="response.done" and not interrupted and msg.get("status")=="completed":
                    answer_complete=True;save_ready()
                    if turns>=MAX_TURNS:closed=True;break
                elif kind in ("error","safety_violation"):raise ValueError("Realtime provider event unavailable.")
            if not expired.is_set():closed=True
        except ConnectionClosed:pass
        except Exception:
            try:device.send(json.dumps({"type":"error","message":"Live voice did not complete reliably. No work was replayed."}))
            except Exception:pass
        finally:
            # Never let an upstream session survive device disconnect.
            stop_socket(upstream)
            if upstream:
                try:upstream.close()
                except Exception:pass
            if timer:timer.cancel()
            if ident:ledger.finish(sid,ident,closed)
